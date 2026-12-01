"""Synthetic per-store estimation of fixed 90-day delivered revenue in BDT.

The target is neither profit nor lifetime value. It uses the SML-14 censored,
point-in-time label and never reads SellerOS customer records.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Iterable
from uuid import UUID

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml_research.customer_snapshots import CustomerSnapshot, CustomerSnapshotDataset, PurgedCustomerSplit


FEATURE_SCHEMA_VERSION = "customer-fixed-value-v1"
FEATURE_NAMES = ("prior_purchase_count", "prior_delivered_revenue_bdt", "recency_days")
TARGET_NAME = "fixed_horizon_delivered_revenue_90_days_bdt"
HORIZON_DAYS = 90


class CustomerValueTrainingError(ValueError):
    """Raised when fixed-horizon research violates its data contract."""


@dataclass(frozen=True)
class CustomerValueTrainingConfig:
    ridge_alphas: tuple[float, ...] = (0.25, 1.0)
    tree_max_leaf_nodes: tuple[int, ...] = (3, 7)
    random_seed: int = 20261129
    minimum_training_rows: int = 12

    def validate(self) -> None:
        if not self.ridge_alphas or any(not math.isfinite(item) or item <= 0 for item in self.ridge_alphas):
            raise CustomerValueTrainingError("Ridge alphas must be positive finite values.")
        if not self.tree_max_leaf_nodes or any(not isinstance(item, int) or not 2 <= item <= 16 for item in self.tree_max_leaf_nodes):
            raise CustomerValueTrainingError("Tree leaf limits are invalid.")
        if not isinstance(self.random_seed, int) or not 0 <= self.random_seed <= 2**63 - 1:
            raise CustomerValueTrainingError("Random seed is invalid.")
        if not isinstance(self.minimum_training_rows, int) or not 4 <= self.minimum_training_rows <= 10_000:
            raise CustomerValueTrainingError("Minimum training rows are invalid.")


@dataclass(frozen=True)
class ValueMetrics:
    observation_count: int
    zero_target_count: int
    mae_bdt: float
    rmse_bdt: float
    bias_bdt: float


@dataclass(frozen=True)
class ValueCandidate:
    strategy_key: str
    model_family: str
    configuration: tuple[tuple[str, float | int], ...]
    validation_metrics: ValueMetrics


@dataclass(frozen=True)
class ValueCohortError:
    cohort: str
    observation_count: int
    metrics: ValueMetrics | None


@dataclass(frozen=True)
class StoreCustomerValueResult:
    store_id: UUID
    training_row_count: int
    validation_row_count: int
    test_row_count: int
    baselines_validation: tuple[tuple[str, ValueMetrics], ...]
    baselines_holdout: tuple[tuple[str, ValueMetrics], ...]
    candidates: tuple[ValueCandidate, ...]
    selected_strategy: str | None
    final_holdout_metrics: ValueMetrics | None
    final_errors_by_cohort: tuple[ValueCohortError, ...]
    failure_reasons: tuple[str, ...]


@dataclass(frozen=True)
class CustomerValueTrainingReport:
    dataset_fingerprint: str
    feature_schema_version: str
    target_name: str
    horizon_days: int
    currency_code: str
    stores: tuple[StoreCustomerValueResult, ...]
    limitations: tuple[str, ...]


def run_fixed_horizon_value_research(*, snapshot_dataset: CustomerSnapshotDataset, temporal_split: PurgedCustomerSplit, code_revision: str, config: CustomerValueTrainingConfig = CustomerValueTrainingConfig()) -> CustomerValueTrainingReport:
    """Compare fixed-value baselines and regressors without lifetime-value claims."""

    config.validate()
    if not isinstance(code_revision, str) or not code_revision.strip():
        raise CustomerValueTrainingError("Code revision is required.")
    _validate(snapshot_dataset, temporal_split)
    fingerprint = _fingerprint(snapshot_dataset.snapshots)
    store_ids = tuple(sorted({item.store_id for item in snapshot_dataset.snapshots}, key=str))
    return CustomerValueTrainingReport(
        dataset_fingerprint=fingerprint,
        feature_schema_version=FEATURE_SCHEMA_VERSION,
        target_name=TARGET_NAME,
        horizon_days=HORIZON_DAYS,
        currency_code="BDT",
        stores=tuple(_run_store(store_id, tuple(item for item in snapshot_dataset.snapshots if item.store_id == store_id), temporal_split, config) for store_id in store_ids),
        limitations=(
            "synthetic_research_only",
            "fixed_90_day_delivered_revenue_not_lifetime_value_or_profit",
            "noneligible_and_censored_outcomes_excluded_by_sml14",
            "per_store_models_not_pooled",
            "no_artifact_api_or_customer_action",
        ),
    )


def fit_fixed_horizon_value_candidate(*, snapshots: Iterable[CustomerSnapshot], strategy_key: str, config: CustomerValueTrainingConfig = CustomerValueTrainingConfig()):
    """Fit one allowlisted same-store regression for in-memory research inference."""

    config.validate()
    records = tuple(snapshots)
    if not records or len({item.store_id for item in records}) != 1:
        raise CustomerValueTrainingError("A candidate fit requires one non-empty store cohort.")
    features, targets = _matrix(records)
    specifications = {key: (family, values) for key, family, values in _specifications(config)}
    if strategy_key not in specifications:
        raise CustomerValueTrainingError("Candidate strategy is not allowlisted.")
    family, configuration = specifications[strategy_key]
    estimator = _new_estimator(family, configuration, config.random_seed)
    estimator.fit(features, targets)
    return estimator


def predict_fixed_horizon_value_bdt(*, estimator, snapshot: CustomerSnapshot) -> Decimal:
    """Return one nonnegative finite BDT estimate from the approved feature schema."""

    features, _ = _matrix((snapshot,))
    return Decimal(str(round(float(_predict(estimator, features)[0]), 2))).quantize(Decimal("0.01"))


def _run_store(store_id, snapshots, split, config):
    train, validation, test = _split(snapshots, split)
    if len(train) < config.minimum_training_rows or not validation or not test:
        reasons = tuple(name for condition, name in ((len(train) < config.minimum_training_rows, "insufficient_training_rows"), (not validation, "empty_validation_cohort"), (not test, "empty_final_holdout_cohort")) if condition)
        return StoreCustomerValueResult(store_id, len(train), len(validation), len(test), (), (), (), None, None, (), reasons)
    x_train, y_train = _matrix(train)
    x_validation, y_validation = _matrix(validation)
    baseline_predictions = {
        "cohort_mean": np.full(len(y_validation), float(np.mean(y_train))),
        "cohort_median": np.full(len(y_validation), float(np.median(y_train))),
        "historical_spend_rate": _spend_rate(x_validation[:, 1]),
    }
    baseline_validation = tuple((name, _metrics(y_validation, scores)) for name, scores in baseline_predictions.items())
    candidates = []
    for key, family, configuration in _specifications(config):
        model = _new_estimator(family, configuration, config.random_seed)
        model.fit(x_train, y_train)
        candidates.append(ValueCandidate(key, family, configuration, _metrics(y_validation, _predict(model, x_validation))))
    selected_name, selected_candidate = _select(candidates, baseline_validation)
    x_pretest, y_pretest = _matrix(train + validation)
    x_test, y_test = _matrix(test)
    holdout_baselines = (
        ("cohort_mean", _metrics(y_test, np.full(len(y_test), float(np.mean(y_pretest))))),
        ("cohort_median", _metrics(y_test, np.full(len(y_test), float(np.median(y_pretest))))),
        ("historical_spend_rate", _metrics(y_test, _spend_rate(x_test[:, 1]))),
    )
    if selected_candidate is None:
        final_scores = dict((name, metrics) for name, metrics in holdout_baselines)[selected_name]
        final_metrics = final_scores
        predictions = _baseline_values(selected_name, x_test, y_pretest)
    else:
        model = _new_estimator(selected_candidate.model_family, selected_candidate.configuration, config.random_seed)
        model.fit(x_pretest, y_pretest)
        predictions = _predict(model, x_test)
        final_metrics = _metrics(y_test, predictions)
    threshold = float(np.quantile(y_pretest, .75))
    return StoreCustomerValueResult(
        store_id, len(train), len(validation), len(test), baseline_validation, holdout_baselines, tuple(candidates), selected_name,
        final_metrics, _cohorts(test, y_test, predictions, threshold), (),
    )


def _specifications(config):
    return tuple((f"ridge_alpha_{alpha:g}", "ridge", (("alpha", alpha),)) for alpha in config.ridge_alphas) + tuple((f"hist_gradient_boosting_leaves_{leaves}", "hist_gradient_boosting", (("max_leaf_nodes", leaves),)) for leaves in config.tree_max_leaf_nodes)


def _new_estimator(family, configuration, seed):
    values = dict(configuration)
    if family == "ridge":
        return Pipeline((("scale", StandardScaler()), ("model", Ridge(alpha=values["alpha"]))))
    if family == "hist_gradient_boosting":
        return HistGradientBoostingRegressor(max_leaf_nodes=values["max_leaf_nodes"], max_iter=80, learning_rate=.08, random_state=seed)
    raise CustomerValueTrainingError("Candidate family is not allowlisted.")


def _select(candidates, baselines):
    best_candidate = min(candidates, key=lambda item: (item.validation_metrics.rmse_bdt, item.strategy_key))
    best_baseline_name, best_baseline = min(baselines, key=lambda item: (item[1].rmse_bdt, item[0]))
    return (best_candidate.strategy_key, best_candidate) if best_candidate.validation_metrics.rmse_bdt < best_baseline.rmse_bdt else (f"{best_baseline_name}_baseline_retained", None)


def _matrix(snapshots):
    features = np.asarray([[float(item.prior_purchase_count), float(item.prior_delivered_revenue_bdt), float(item.recency_days)] for item in snapshots], dtype=float)
    targets = np.asarray([float(item.fixed_horizon_delivered_revenue_90_days_bdt) for item in snapshots], dtype=float)
    if features.shape != (len(snapshots), len(FEATURE_NAMES)) or not np.all(np.isfinite(features)) or not np.all(np.isfinite(targets)) or np.any(targets < 0):
        raise CustomerValueTrainingError("Features and BDT fixed-horizon targets must be finite and nonnegative.")
    return features, targets


def _predict(model, features):
    scores = np.asarray(model.predict(features), dtype=float)
    if not np.all(np.isfinite(scores)):
        raise CustomerValueTrainingError("Candidate produced nonfinite predictions.")
    return np.maximum(scores, 0.0)


def _spend_rate(prior_revenue):
    return np.maximum(np.asarray(prior_revenue, dtype=float) * (HORIZON_DAYS / 365), 0.0)


def _baseline_values(selected_name, features, y_pretest):
    if selected_name == "cohort_mean_baseline": return np.full(len(features), float(np.mean(y_pretest)))
    if selected_name == "cohort_median_baseline": return np.full(len(features), float(np.median(y_pretest)))
    return _spend_rate(features[:, 1])


def _metrics(actual, predicted):
    errors = predicted - actual
    return ValueMetrics(len(actual), int(np.sum(actual == 0)), float(np.mean(np.abs(errors))), float(np.sqrt(np.mean(errors ** 2))), float(np.mean(errors)))


def _cohorts(snapshots, actual, predicted, high_value_threshold):
    all_metrics = _metrics(actual, predicted)
    high = np.asarray([index for index, value in enumerate(actual) if value >= high_value_threshold])
    high_metrics = _metrics(actual[high], predicted[high]) if len(high) else None
    return (ValueCohortError("all_eligible_snapshots", len(actual), all_metrics), ValueCohortError("high_value_target_cohort", len(high), high_metrics))


def _split(snapshots, split):
    return tuple(tuple(item for item in snapshots if item.cutoff_date in set(dates)) for dates in (split.train_cutoffs, split.validation_cutoffs, split.test_cutoffs))


def _validate(dataset, split):
    if "synthetic_research_only" not in dataset.limitations:
        raise CustomerValueTrainingError("Value research accepts synthetic snapshots only.")
    dates = split.train_cutoffs + split.validation_cutoffs + split.test_cutoffs + split.purged_cutoffs
    if not dataset.snapshots or len(dates) != len(set(dates)) or not split.train_cutoffs or not split.validation_cutoffs or not split.test_cutoffs:
        raise CustomerValueTrainingError("Temporal split is incomplete or overlapping.")
    if max(split.train_cutoffs) > min(split.validation_cutoffs) - timedelta(days=90) or max(split.validation_cutoffs) > min(split.test_cutoffs) - timedelta(days=90):
        raise CustomerValueTrainingError("Temporal split must purge overlapping 90-day target windows.")


def _fingerprint(snapshots: Iterable[CustomerSnapshot]):
    payload = [(str(item.store_id), str(item.customer_id), item.cutoff_date.isoformat(), item.prior_purchase_count, str(item.prior_delivered_revenue_bdt), item.recency_days, str(item.fixed_horizon_delivered_revenue_90_days_bdt)) for item in sorted(snapshots, key=lambda value: (str(value.store_id), str(value.customer_id), value.cutoff_date))]
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode("utf-8")).hexdigest()
