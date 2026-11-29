"""Synthetic-only, store-isolated repeat-purchase classification research.

This module deliberately has no Django dependency, no API surface, and no
artifact persistence.  It evaluates modelling methods offline; SellerOS does
not use these scores for customer targeting or automated action.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable
from uuid import UUID

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, precision_recall_fscore_support, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from ml_research.customer_snapshots import CustomerSnapshot, CustomerSnapshotDataset, PurgedCustomerSplit


FEATURE_SCHEMA_VERSION = "customer-repeat-purchase-v1"
FEATURE_NAMES = ("prior_purchase_count", "prior_delivered_revenue_bdt", "recency_days")
MODEL_ID = "selleros.customer-repeat-purchase"
MODEL_VERSION = "research-v1"


class RepeatPurchaseTrainingError(ValueError):
    """Raised when a research run would break its data or temporal boundary."""


@dataclass(frozen=True)
class RepeatPurchaseTrainingConfig:
    logistic_c_values: tuple[float, ...] = (0.25, 1.0)
    tree_max_depths: tuple[int, ...] = (2, 3)
    random_seed: int = 20261129
    minimum_training_rows: int = 12
    calibration_bin_count: int = 5

    def validate(self) -> None:
        if not self.logistic_c_values or any(not math.isfinite(value) or value <= 0 for value in self.logistic_c_values):
            raise RepeatPurchaseTrainingError("Logistic C values must be finite and positive.")
        if not self.tree_max_depths or any(not isinstance(value, int) or value < 1 or value > 8 for value in self.tree_max_depths):
            raise RepeatPurchaseTrainingError("Tree depths must be bounded positive integers.")
        if not isinstance(self.random_seed, int) or not 0 <= self.random_seed <= 2**63 - 1:
            raise RepeatPurchaseTrainingError("Random seed is invalid.")
        if not isinstance(self.minimum_training_rows, int) or not 4 <= self.minimum_training_rows <= 10_000:
            raise RepeatPurchaseTrainingError("Minimum training rows are invalid.")
        if not isinstance(self.calibration_bin_count, int) or not 2 <= self.calibration_bin_count <= 20:
            raise RepeatPurchaseTrainingError("Calibration bin count is invalid.")


@dataclass(frozen=True)
class BinaryClassificationMetrics:
    observation_count: int
    positive_count: int
    roc_auc: float | None
    pr_auc: float | None
    precision: float | None
    recall: float | None
    f1: float | None
    brier_score: float | None
    expected_calibration_error: float | None
    diagnostic_threshold: float | None
    convention_codes: tuple[str, ...]


@dataclass(frozen=True)
class ScoreDistribution:
    minimum: float
    maximum: float
    mean: float
    p10: float
    p50: float
    p90: float


@dataclass(frozen=True)
class HistoryErrorSummary:
    history_band: str
    observation_count: int
    positive_count: int
    brier_score: float | None


@dataclass(frozen=True)
class CandidateEvaluation:
    strategy_key: str
    model_family: str
    configuration: tuple[tuple[str, float | int], ...]
    validation_metrics: BinaryClassificationMetrics
    validation_score_distribution: ScoreDistribution


@dataclass(frozen=True)
class RepeatPurchaseResearchManifest:
    """Non-persisted evidence shaped by SML-11's research-only governance."""

    model_id: str
    model_version: str
    store_id: UUID
    feature_schema_version: str
    feature_names: tuple[str, ...]
    training_cutoff: date
    dataset_fingerprint: str
    code_revision: str
    selected_strategy: str
    provenance: str
    promotion_state: str


@dataclass(frozen=True)
class StoreRepeatPurchaseResult:
    store_id: UUID
    training_row_count: int
    validation_row_count: int
    test_row_count: int
    class_balance: float | None
    baseline_validation_metrics: BinaryClassificationMetrics | None
    baseline_final_holdout_metrics: BinaryClassificationMetrics | None
    candidates: tuple[CandidateEvaluation, ...]
    selected_strategy: str | None
    final_holdout_metrics: BinaryClassificationMetrics | None
    final_score_distribution: ScoreDistribution | None
    final_errors_by_history: tuple[HistoryErrorSummary, ...]
    research_manifest: RepeatPurchaseResearchManifest | None
    failure_reasons: tuple[str, ...]


@dataclass(frozen=True)
class RepeatPurchaseTrainingReport:
    dataset_fingerprint: str
    feature_schema_version: str
    feature_names: tuple[str, ...]
    stores: tuple[StoreRepeatPurchaseResult, ...]
    limitations: tuple[str, ...]


def run_repeat_purchase_research(
    *,
    snapshot_dataset: CustomerSnapshotDataset,
    temporal_split: PurgedCustomerSplit,
    code_revision: str,
    config: RepeatPurchaseTrainingConfig = RepeatPurchaseTrainingConfig(),
) -> RepeatPurchaseTrainingReport:
    """Compare a rate baseline, logistic regression, and a bounded tree per store.

    All fit/selection work uses the train and validation cohorts only.  The
    returned test metrics are a one-time final evaluation of the selected
    strategy.  No model binary is written or activated.
    """

    config.validate()
    if not isinstance(code_revision, str) or not code_revision.strip():
        raise RepeatPurchaseTrainingError("Code revision is required.")
    _validate_snapshot_dataset(snapshot_dataset, temporal_split)
    fingerprint = _snapshot_fingerprint(snapshot_dataset.snapshots)
    stores = tuple(sorted({snapshot.store_id for snapshot in snapshot_dataset.snapshots}, key=str))
    results = tuple(
        _run_store_research(
            store_id=store_id,
            snapshots=tuple(snapshot for snapshot in snapshot_dataset.snapshots if snapshot.store_id == store_id),
            temporal_split=temporal_split,
            config=config,
            fingerprint=fingerprint,
            code_revision=code_revision.strip(),
        )
        for store_id in stores
    )
    return RepeatPurchaseTrainingReport(
        dataset_fingerprint=fingerprint,
        feature_schema_version=FEATURE_SCHEMA_VERSION,
        feature_names=FEATURE_NAMES,
        stores=results,
        limitations=(
            "synthetic_research_only",
            "per_store_models_not_pooled",
            "no_operational_customer_targeting_threshold",
            "no_artifact_persisted_or_api_exposed",
            "rule_based_segmentation_remains_unchanged",
        ),
    )


def fit_repeat_purchase_candidate(*, snapshots: Iterable[CustomerSnapshot], strategy_key: str, config: RepeatPurchaseTrainingConfig = RepeatPurchaseTrainingConfig()):
    """Fit one allowlisted, same-store research candidate for in-memory inference.

    This helper never serializes a model and refuses raw feature vectors, so
    callers retain feature-schema parity with the approved snapshot contract.
    """

    config.validate()
    records = tuple(snapshots)
    if not records or len({item.store_id for item in records}) != 1:
        raise RepeatPurchaseTrainingError("A candidate fit requires one non-empty store cohort.")
    x_values, labels = _feature_matrix(records)
    if len(set(labels)) != 2:
        raise RepeatPurchaseTrainingError("A candidate fit requires both label classes.")
    specifications = {key: (family, options) for key, family, options in _candidate_specifications(config)}
    if strategy_key not in specifications:
        raise RepeatPurchaseTrainingError("Candidate strategy is not allowlisted.")
    family, configuration = specifications[strategy_key]
    estimator = _new_estimator(family=family, configuration=configuration, random_seed=config.random_seed)
    estimator.fit(x_values, labels)
    return estimator


def predict_repeat_purchase_probability(*, estimator, snapshot: CustomerSnapshot) -> float:
    """Return one finite [0, 1] research probability from approved features."""

    values, _ = _feature_matrix((snapshot,))
    return float(_predict_probabilities(estimator, values)[0])


def _run_store_research(*, store_id, snapshots, temporal_split, config, fingerprint, code_revision):
    cohorts = _split_snapshots(snapshots, temporal_split)
    train, validation, test = cohorts
    failures = _cohort_failure_reasons(train=train, validation=validation, test=test, minimum_training_rows=config.minimum_training_rows)
    if failures:
        return StoreRepeatPurchaseResult(
            store_id, len(train), len(validation), len(test), _positive_rate(train), None, None, (), None, None, None, (), None, failures
        )

    x_train, y_train = _feature_matrix(train)
    x_validation, y_validation = _feature_matrix(validation)
    baseline_probability = float(np.mean(y_train))
    baseline_metrics = evaluate_binary_probabilities(
        labels=y_validation,
        probabilities=np.full(len(y_validation), baseline_probability),
        diagnostic_threshold=None,
        calibration_bin_count=config.calibration_bin_count,
    )
    candidates: list[CandidateEvaluation] = []
    for key, family, configuration in _candidate_specifications(config):
        estimator = _new_estimator(family=family, configuration=configuration, random_seed=config.random_seed)
        estimator.fit(x_train, y_train)
        probabilities = _predict_probabilities(estimator, x_validation)
        threshold = _diagnostic_threshold(y_validation, probabilities)
        candidates.append(CandidateEvaluation(
            strategy_key=key,
            model_family=family,
            configuration=configuration,
            validation_metrics=evaluate_binary_probabilities(
                labels=y_validation,
                probabilities=probabilities,
                diagnostic_threshold=threshold,
                calibration_bin_count=config.calibration_bin_count,
            ),
            validation_score_distribution=_score_distribution(probabilities),
        ))
    selected = _select_candidate(candidates)
    selected_candidate = next(candidate for candidate in candidates if candidate.strategy_key == selected.strategy_key)
    diagnostic_threshold = selected_candidate.validation_metrics.diagnostic_threshold

    # The final test cohort remains unseen until the validation selection above is frozen.
    x_pretest, y_pretest = _feature_matrix(train + validation)
    x_test, y_test = _feature_matrix(test)
    final_estimator = _new_estimator(
        family=selected_candidate.model_family,
        configuration=selected_candidate.configuration,
        random_seed=config.random_seed,
    )
    final_estimator.fit(x_pretest, y_pretest)
    final_probabilities = _predict_probabilities(final_estimator, x_test)
    final_metrics = evaluate_binary_probabilities(
        labels=y_test,
        probabilities=final_probabilities,
        diagnostic_threshold=diagnostic_threshold,
        calibration_bin_count=config.calibration_bin_count,
    )
    baseline_final_metrics = evaluate_binary_probabilities(
        labels=y_test,
        probabilities=np.full(len(y_test), float(np.mean(y_pretest))),
        diagnostic_threshold=None,
        calibration_bin_count=config.calibration_bin_count,
    )
    manifest = RepeatPurchaseResearchManifest(
        model_id=MODEL_ID,
        model_version=MODEL_VERSION,
        store_id=store_id,
        feature_schema_version=FEATURE_SCHEMA_VERSION,
        feature_names=FEATURE_NAMES,
        training_cutoff=max(snapshot.cutoff_date for snapshot in train + validation),
        dataset_fingerprint=fingerprint,
        code_revision=code_revision,
        selected_strategy=selected_candidate.strategy_key,
        provenance="synthetic_research",
        promotion_state="research_only_not_persisted",
    )
    return StoreRepeatPurchaseResult(
        store_id=store_id,
        training_row_count=len(train),
        validation_row_count=len(validation),
        test_row_count=len(test),
        class_balance=_positive_rate(train),
        baseline_validation_metrics=baseline_metrics,
        baseline_final_holdout_metrics=baseline_final_metrics,
        candidates=tuple(candidates),
        selected_strategy=selected_candidate.strategy_key,
        final_holdout_metrics=final_metrics,
        final_score_distribution=_score_distribution(final_probabilities),
        final_errors_by_history=_errors_by_history(test, y_test, final_probabilities),
        research_manifest=manifest,
        failure_reasons=(),
    )


def evaluate_binary_probabilities(*, labels: Iterable[int], probabilities: Iterable[float], diagnostic_threshold: float | None, calibration_bin_count: int) -> BinaryClassificationMetrics:
    """Calculate explicit, zero-safe offline classification evidence."""

    y = np.asarray(tuple(labels), dtype=int)
    scores = np.asarray(tuple(probabilities), dtype=float)
    if y.ndim != 1 or scores.ndim != 1 or len(y) == 0 or len(y) != len(scores):
        raise RepeatPurchaseTrainingError("Classification labels and probabilities must be equal non-empty vectors.")
    if not set(np.unique(y)).issubset({0, 1}) or not np.all(np.isfinite(scores)) or np.any((scores < 0) | (scores > 1)):
        raise RepeatPurchaseTrainingError("Classification inputs are invalid.")
    if diagnostic_threshold is not None and (not math.isfinite(diagnostic_threshold) or not 0 < diagnostic_threshold < 1):
        raise RepeatPurchaseTrainingError("Diagnostic threshold must be within (0, 1).")
    positive_count = int(y.sum())
    conventions: list[str] = []
    if positive_count in {0, len(y)}:
        roc_auc = None
        pr_auc = None
        conventions.append("ranking_metrics_undefined_one_class_labels")
    else:
        roc_auc = float(roc_auc_score(y, scores))
        pr_auc = float(average_precision_score(y, scores))
    if diagnostic_threshold is None:
        precision = recall = f1 = None
        conventions.append("threshold_metrics_not_reported_without_diagnostic_cutoff")
    else:
        predicted = (scores >= diagnostic_threshold).astype(int)
        precision_value, recall_value, f1_value, _ = precision_recall_fscore_support(y, predicted, average="binary", zero_division=0)
        precision, recall, f1 = float(precision_value), float(recall_value), float(f1_value)
    return BinaryClassificationMetrics(
        observation_count=len(y),
        positive_count=positive_count,
        roc_auc=roc_auc,
        pr_auc=pr_auc,
        precision=precision,
        recall=recall,
        f1=f1,
        brier_score=float(brier_score_loss(y, scores)),
        expected_calibration_error=_expected_calibration_error(y, scores, calibration_bin_count),
        diagnostic_threshold=diagnostic_threshold,
        convention_codes=tuple(conventions),
    )


def _candidate_specifications(config):
    return tuple((f"logistic_regression_c_{value:g}", "logistic_regression", (("C", value),)) for value in config.logistic_c_values) + tuple(
        (f"decision_tree_depth_{value}", "decision_tree", (("max_depth", value),)) for value in config.tree_max_depths
    )


def _new_estimator(*, family, configuration, random_seed):
    options = dict(configuration)
    if family == "logistic_regression":
        return Pipeline((
            ("scale", StandardScaler()),
            ("model", LogisticRegression(C=options["C"], class_weight="balanced", max_iter=500, random_state=random_seed)),
        ))
    if family == "decision_tree":
        return DecisionTreeClassifier(max_depth=options["max_depth"], class_weight="balanced", random_state=random_seed)
    raise RepeatPurchaseTrainingError("Candidate model family is not allowlisted.")


def _select_candidate(candidates):
    # Validation ranking is threshold-free: PR-AUC, then ROC-AUC, then lower Brier score.
    valid = [candidate for candidate in candidates if candidate.validation_metrics.pr_auc is not None]
    if not valid:
        raise RepeatPurchaseTrainingError("No candidate has evaluable validation labels.")
    return max(valid, key=lambda candidate: (
        candidate.validation_metrics.pr_auc,
        candidate.validation_metrics.roc_auc or -1.0,
        -(candidate.validation_metrics.brier_score or float("inf")),
        candidate.strategy_key,
    ))


def _split_snapshots(snapshots, split):
    return tuple(
        tuple(snapshot for snapshot in snapshots if snapshot.cutoff_date in set(dates))
        for dates in (split.train_cutoffs, split.validation_cutoffs, split.test_cutoffs)
    )


def _cohort_failure_reasons(*, train, validation, test, minimum_training_rows):
    reasons = []
    if len(train) < minimum_training_rows:
        reasons.append("insufficient_training_rows")
    if not validation:
        reasons.append("empty_validation_cohort")
    if not test:
        reasons.append("empty_final_holdout_cohort")
    if len({snapshot.repeat_purchase_within_30_days for snapshot in train}) < 2:
        reasons.append("training_labels_one_class")
    if validation and len({snapshot.repeat_purchase_within_30_days for snapshot in validation}) < 2:
        reasons.append("validation_labels_one_class")
    if test and len({snapshot.repeat_purchase_within_30_days for snapshot in test}) < 2:
        reasons.append("final_holdout_labels_one_class")
    return tuple(reasons)


def _feature_matrix(snapshots):
    x = np.asarray([[float(snapshot.prior_purchase_count), float(snapshot.prior_delivered_revenue_bdt), float(snapshot.recency_days)] for snapshot in snapshots], dtype=float)
    y = np.asarray([int(snapshot.repeat_purchase_within_30_days) for snapshot in snapshots], dtype=int)
    if x.shape != (len(snapshots), len(FEATURE_NAMES)) or not np.all(np.isfinite(x)):
        raise RepeatPurchaseTrainingError("Snapshot feature matrix is invalid.")
    return x, y


def _predict_probabilities(estimator, values):
    probabilities = np.asarray(estimator.predict_proba(values)[:, 1], dtype=float)
    if not np.all(np.isfinite(probabilities)) or np.any((probabilities < 0) | (probabilities > 1)):
        raise RepeatPurchaseTrainingError("Candidate emitted invalid probabilities.")
    return probabilities


def _diagnostic_threshold(labels, probabilities):
    # Evaluation-only; it is not a seller action policy or a persisted score threshold.
    thresholds = tuple(sorted(set(float(value) for value in probabilities if 0 < value < 1)))
    if not thresholds:
        return None
    options = []
    for threshold in thresholds:
        metric = evaluate_binary_probabilities(labels=labels, probabilities=probabilities, diagnostic_threshold=threshold, calibration_bin_count=5)
        options.append((metric.f1 or 0.0, metric.recall or 0.0, -threshold, threshold))
    return max(options)[-1]


def _expected_calibration_error(labels, scores, bin_count):
    boundaries = np.linspace(0.0, 1.0, bin_count + 1)
    error = 0.0
    for index in range(bin_count):
        mask = (scores >= boundaries[index]) & (scores < boundaries[index + 1] if index < bin_count - 1 else scores <= boundaries[index + 1])
        if np.any(mask):
            error += float(np.mean(mask)) * abs(float(np.mean(scores[mask])) - float(np.mean(labels[mask])))
    return error if len(labels) else None


def _score_distribution(scores):
    return ScoreDistribution(
        minimum=float(np.min(scores)), maximum=float(np.max(scores)), mean=float(np.mean(scores)),
        p10=float(np.quantile(scores, 0.10)), p50=float(np.quantile(scores, 0.50)), p90=float(np.quantile(scores, 0.90)),
    )


def _errors_by_history(snapshots, labels, probabilities):
    result = []
    for name, condition in (("one_prior_purchase", lambda item: item.prior_purchase_count == 1), ("two_to_three_prior_purchases", lambda item: 2 <= item.prior_purchase_count <= 3), ("four_or_more_prior_purchases", lambda item: item.prior_purchase_count >= 4)):
        indices = [index for index, snapshot in enumerate(snapshots) if condition(snapshot)]
        if indices:
            selected_labels, selected_scores = labels[indices], probabilities[indices]
            result.append(HistoryErrorSummary(name, len(indices), int(selected_labels.sum()), float(brier_score_loss(selected_labels, selected_scores))))
    return tuple(result)


def _positive_rate(snapshots):
    return float(np.mean([snapshot.repeat_purchase_within_30_days for snapshot in snapshots])) if snapshots else None


def _validate_snapshot_dataset(dataset, split):
    if "synthetic_research_only" not in dataset.limitations:
        raise RepeatPurchaseTrainingError("Repeat-purchase research accepts synthetic snapshots only.")
    all_dates = split.train_cutoffs + split.validation_cutoffs + split.test_cutoffs + split.purged_cutoffs
    if not dataset.snapshots or len(all_dates) != len(set(all_dates)) or not split.train_cutoffs or not split.validation_cutoffs or not split.test_cutoffs:
        raise RepeatPurchaseTrainingError("Temporal split is incomplete or overlapping.")
    if max(split.train_cutoffs) >= min(split.validation_cutoffs) or max(split.validation_cutoffs) >= min(split.test_cutoffs):
        raise RepeatPurchaseTrainingError("Temporal split must be strictly chronological.")
    if max(split.train_cutoffs) > min(split.validation_cutoffs) - timedelta(days=90) or max(split.validation_cutoffs) > min(split.test_cutoffs) - timedelta(days=90):
        raise RepeatPurchaseTrainingError("Temporal split must purge overlapping 90-day label windows.")


def _snapshot_fingerprint(snapshots):
    payload = [
        (str(item.store_id), str(item.customer_id), item.cutoff_date.isoformat(), item.prior_purchase_count, str(item.prior_delivered_revenue_bdt), item.recency_days, item.repeat_purchase_within_30_days)
        for item in sorted(snapshots, key=lambda value: (str(value.store_id), str(value.customer_id), value.cutoff_date))
    ]
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode("utf-8")).hexdigest()
