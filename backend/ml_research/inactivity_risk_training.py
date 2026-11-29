"""Synthetic-only research models for the approved 90-day inactivity-risk label.

An inactivity-risk score estimates no eligible purchase in the next 90 days.
It is not permanent churn, current rule-based segmentation, or an action rule.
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
from sklearn.metrics import confusion_matrix
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from ml_research.customer_snapshots import CustomerSnapshot, CustomerSnapshotDataset, PurgedCustomerSplit
from ml_research.repeat_purchase_training import BinaryClassificationMetrics, ScoreDistribution, evaluate_binary_probabilities


FEATURE_SCHEMA_VERSION = "customer-inactivity-risk-v1"
FEATURE_NAMES = ("prior_purchase_count", "prior_delivered_revenue_bdt", "recency_days")
MODEL_ID = "selleros.customer-inactivity-risk"
MODEL_VERSION = "research-v1"


class InactivityRiskTrainingError(ValueError):
    """Raised when synthetic research would violate an evaluation boundary."""


@dataclass(frozen=True)
class InactivityRiskTrainingConfig:
    logistic_c_values: tuple[float, ...] = (0.25, 1.0)
    tree_max_depths: tuple[int, ...] = (2, 3)
    random_seed: int = 20261129
    minimum_training_rows: int = 12
    calibration_bin_count: int = 5

    def validate(self) -> None:
        if not self.logistic_c_values or any(not math.isfinite(value) or value <= 0 for value in self.logistic_c_values):
            raise InactivityRiskTrainingError("Logistic C values must be finite and positive.")
        if not self.tree_max_depths or any(not isinstance(value, int) or not 1 <= value <= 8 for value in self.tree_max_depths):
            raise InactivityRiskTrainingError("Tree depths must be bounded positive integers.")
        if not isinstance(self.random_seed, int) or not 0 <= self.random_seed <= 2**63 - 1:
            raise InactivityRiskTrainingError("Random seed is invalid.")
        if not isinstance(self.minimum_training_rows, int) or not 4 <= self.minimum_training_rows <= 10_000:
            raise InactivityRiskTrainingError("Minimum training rows are invalid.")
        if not isinstance(self.calibration_bin_count, int) or not 2 <= self.calibration_bin_count <= 20:
            raise InactivityRiskTrainingError("Calibration bin count is invalid.")


@dataclass(frozen=True)
class ConfusionEvidence:
    true_negative: int
    false_positive: int
    false_negative: int
    true_positive: int


@dataclass(frozen=True)
class PeriodDriftEvidence:
    cutoff_date: date
    observation_count: int
    positive_rate: float
    mean_predicted_risk: float
    brier_score: float


@dataclass(frozen=True)
class FeatureAssociation:
    feature_name: str
    positive_mean: float | None
    negative_mean: float | None
    difference: float | None


@dataclass(frozen=True)
class InactivityCandidateEvaluation:
    strategy_key: str
    model_family: str
    configuration: tuple[tuple[str, float | int], ...]
    validation_metrics: BinaryClassificationMetrics
    validation_score_distribution: ScoreDistribution


@dataclass(frozen=True)
class InactivityResearchManifest:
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
class StoreInactivityRiskResult:
    store_id: UUID
    training_row_count: int
    validation_row_count: int
    test_row_count: int
    training_positive_rate: float | None
    inactivity_rate_baseline_validation: BinaryClassificationMetrics | None
    recency_baseline_validation: BinaryClassificationMetrics | None
    inactivity_rate_baseline_holdout: BinaryClassificationMetrics | None
    recency_baseline_holdout: BinaryClassificationMetrics | None
    candidates: tuple[InactivityCandidateEvaluation, ...]
    selected_strategy: str | None
    final_holdout_metrics: BinaryClassificationMetrics | None
    final_confusion_evidence: ConfusionEvidence | None
    final_score_distribution: ScoreDistribution | None
    period_drift: tuple[PeriodDriftEvidence, ...]
    feature_associations: tuple[FeatureAssociation, ...]
    research_manifest: InactivityResearchManifest | None
    failure_reasons: tuple[str, ...]


@dataclass(frozen=True)
class InactivityRiskTrainingReport:
    dataset_fingerprint: str
    feature_schema_version: str
    feature_names: tuple[str, ...]
    stores: tuple[StoreInactivityRiskResult, ...]
    limitations: tuple[str, ...]


def run_inactivity_risk_research(
    *,
    snapshot_dataset: CustomerSnapshotDataset,
    temporal_split: PurgedCustomerSplit,
    code_revision: str,
    config: InactivityRiskTrainingConfig = InactivityRiskTrainingConfig(),
) -> InactivityRiskTrainingReport:
    """Train and evaluate separate synthetic-store inactivity-risk candidates."""

    config.validate()
    if not isinstance(code_revision, str) or not code_revision.strip():
        raise InactivityRiskTrainingError("Code revision is required.")
    _validate_snapshot_dataset(snapshot_dataset, temporal_split)
    fingerprint = _snapshot_fingerprint(snapshot_dataset.snapshots)
    store_ids = tuple(sorted({snapshot.store_id for snapshot in snapshot_dataset.snapshots}, key=str))
    return InactivityRiskTrainingReport(
        dataset_fingerprint=fingerprint,
        feature_schema_version=FEATURE_SCHEMA_VERSION,
        feature_names=FEATURE_NAMES,
        stores=tuple(
            _run_store(
                store_id=store_id,
                snapshots=tuple(item for item in snapshot_dataset.snapshots if item.store_id == store_id),
                temporal_split=temporal_split,
                config=config,
                fingerprint=fingerprint,
                code_revision=code_revision.strip(),
            )
            for store_id in store_ids
        ),
        limitations=(
            "synthetic_research_only",
            "inactivity_risk_is_not_permanent_churn",
            "per_store_models_not_pooled",
            "no_operational_threshold_or_customer_action",
            "rule_based_segmentation_remains_unchanged",
            "no_artifact_persisted_or_api_exposed",
        ),
    )


def fit_inactivity_risk_candidate(*, snapshots: Iterable[CustomerSnapshot], strategy_key: str, config: InactivityRiskTrainingConfig = InactivityRiskTrainingConfig()):
    """Fit one allowlisted same-store candidate for in-memory research inference."""

    config.validate()
    records = tuple(snapshots)
    if not records or len({item.store_id for item in records}) != 1:
        raise InactivityRiskTrainingError("A candidate fit requires one non-empty store cohort.")
    values, labels = _feature_matrix(records)
    if len(set(labels)) != 2:
        raise InactivityRiskTrainingError("A candidate fit requires both label classes.")
    specifications = {key: (family, options) for key, family, options in _candidate_specifications(config)}
    if strategy_key not in specifications:
        raise InactivityRiskTrainingError("Candidate strategy is not allowlisted.")
    family, configuration = specifications[strategy_key]
    estimator = _new_estimator(family, configuration, config.random_seed)
    estimator.fit(values, labels)
    return estimator


def predict_inactivity_risk_probability(*, estimator, snapshot: CustomerSnapshot) -> float:
    """Return one finite [0, 1] research probability from approved features."""

    values, _ = _feature_matrix((snapshot,))
    return float(_predict(estimator, values)[0])


def _run_store(*, store_id, snapshots, temporal_split, config, fingerprint, code_revision):
    train, validation, test = _split_snapshots(snapshots, temporal_split)
    failures = _failure_reasons(train, validation, test, config.minimum_training_rows)
    if failures:
        return StoreInactivityRiskResult(
            store_id=store_id,
            training_row_count=len(train),
            validation_row_count=len(validation),
            test_row_count=len(test),
            training_positive_rate=_positive_rate(train),
            inactivity_rate_baseline_validation=None,
            recency_baseline_validation=None,
            inactivity_rate_baseline_holdout=None,
            recency_baseline_holdout=None,
            candidates=(),
            selected_strategy=None,
            final_holdout_metrics=None,
            final_confusion_evidence=None,
            final_score_distribution=None,
            period_drift=(),
            feature_associations=(),
            research_manifest=None,
            failure_reasons=failures,
        )

    x_train, y_train = _feature_matrix(train)
    x_validation, y_validation = _feature_matrix(validation)
    rate = float(np.mean(y_train))
    recency_bounds = (float(np.min(x_train[:, 2])), float(np.max(x_train[:, 2])))
    rate_validation = _evaluate(y_validation, np.full(len(y_validation), rate), None, config)
    recency_validation_scores = _recency_baseline(x_validation[:, 2], recency_bounds)
    recency_validation = _evaluate(y_validation, recency_validation_scores, _diagnostic_threshold(y_validation, recency_validation_scores), config)
    candidates = []
    for key, family, configuration in _candidate_specifications(config):
        model = _new_estimator(family, configuration, config.random_seed)
        model.fit(x_train, y_train)
        scores = _predict(model, x_validation)
        threshold = _diagnostic_threshold(y_validation, scores)
        candidates.append(InactivityCandidateEvaluation(
            strategy_key=key,
            model_family=family,
            configuration=configuration,
            validation_metrics=_evaluate(y_validation, scores, threshold, config),
            validation_score_distribution=_score_distribution(scores),
        ))
    x_pretest, y_pretest = _feature_matrix(train + validation)
    x_test, y_test = _feature_matrix(test)
    rate_holdout = _evaluate(y_test, np.full(len(y_test), float(np.mean(y_pretest))), None, config)
    recency_holdout_scores = _recency_baseline(x_test[:, 2], (float(np.min(x_pretest[:, 2])), float(np.max(x_pretest[:, 2]))))
    recency_holdout = _evaluate(y_test, recency_holdout_scores, recency_validation.diagnostic_threshold, config)
    selected = _select_candidate(candidates)
    if _candidate_beats_recency_baseline(selected.validation_metrics, recency_validation):
        selected_model = _new_estimator(selected.model_family, selected.configuration, config.random_seed)
        selected_model.fit(x_pretest, y_pretest)
        scores = _predict(selected_model, x_test)
        holdout = _evaluate(y_test, scores, selected.validation_metrics.diagnostic_threshold, config)
        selected_strategy = selected.strategy_key
        manifest = InactivityResearchManifest(
            model_id=MODEL_ID,
            model_version=MODEL_VERSION,
            store_id=store_id,
            feature_schema_version=FEATURE_SCHEMA_VERSION,
            feature_names=FEATURE_NAMES,
            training_cutoff=max(item.cutoff_date for item in train + validation),
            dataset_fingerprint=fingerprint,
            code_revision=code_revision,
            selected_strategy=selected_strategy,
            provenance="synthetic_research",
            promotion_state="research_only_not_persisted",
        )
    else:
        # The candidate is retained as validation evidence only; a stronger
        # simple baseline remains the research recommendation.
        scores = recency_holdout_scores
        holdout = recency_holdout
        selected_strategy = "recency_baseline_retained"
        manifest = None
    return StoreInactivityRiskResult(
        store_id=store_id,
        training_row_count=len(train),
        validation_row_count=len(validation),
        test_row_count=len(test),
        training_positive_rate=_positive_rate(train),
        inactivity_rate_baseline_validation=rate_validation,
        recency_baseline_validation=recency_validation,
        inactivity_rate_baseline_holdout=rate_holdout,
        recency_baseline_holdout=recency_holdout,
        candidates=tuple(candidates),
        selected_strategy=selected_strategy,
        final_holdout_metrics=holdout,
        final_confusion_evidence=_confusion(y_test, scores, holdout.diagnostic_threshold),
        final_score_distribution=_score_distribution(scores),
        period_drift=_period_drift(test, y_test, scores),
        feature_associations=_feature_associations(train + validation),
        research_manifest=manifest,
        failure_reasons=(),
    )


def _evaluate(labels, probabilities, threshold, config):
    return evaluate_binary_probabilities(
        labels=labels,
        probabilities=probabilities,
        diagnostic_threshold=threshold,
        calibration_bin_count=config.calibration_bin_count,
    )


def _candidate_specifications(config):
    return tuple((f"logistic_regression_c_{value:g}", "logistic_regression", (("C", value),)) for value in config.logistic_c_values) + tuple(
        (f"decision_tree_depth_{value}", "decision_tree", (("max_depth", value),)) for value in config.tree_max_depths
    )


def _new_estimator(family, configuration, seed):
    options = dict(configuration)
    if family == "logistic_regression":
        return Pipeline((("scale", StandardScaler()), ("model", LogisticRegression(C=options["C"], class_weight="balanced", max_iter=500, random_state=seed))))
    if family == "decision_tree":
        return DecisionTreeClassifier(max_depth=options["max_depth"], class_weight="balanced", random_state=seed)
    raise InactivityRiskTrainingError("Candidate model family is not allowlisted.")


def _select_candidate(candidates):
    valid = [item for item in candidates if item.validation_metrics.pr_auc is not None]
    if not valid:
        raise InactivityRiskTrainingError("No candidate has evaluable validation labels.")
    return max(valid, key=lambda item: (item.validation_metrics.pr_auc, item.validation_metrics.roc_auc or -1.0, -(item.validation_metrics.brier_score or float("inf")), item.strategy_key))


def _candidate_beats_recency_baseline(candidate, baseline):
    """Require a strict validation improvement before replacing the baseline."""

    if candidate.pr_auc is None or baseline.pr_auc is None:
        return False
    if candidate.pr_auc != baseline.pr_auc:
        return candidate.pr_auc > baseline.pr_auc
    if candidate.roc_auc != baseline.roc_auc:
        return (candidate.roc_auc or -1.0) > (baseline.roc_auc or -1.0)
    candidate_brier = candidate.brier_score if candidate.brier_score is not None else float("inf")
    baseline_brier = baseline.brier_score if baseline.brier_score is not None else float("inf")
    return candidate_brier < baseline_brier


def _feature_matrix(snapshots):
    matrix = np.asarray([[float(item.prior_purchase_count), float(item.prior_delivered_revenue_bdt), float(item.recency_days)] for item in snapshots], dtype=float)
    labels = np.asarray([int(item.inactivity_risk_within_90_days) for item in snapshots], dtype=int)
    if matrix.shape != (len(snapshots), len(FEATURE_NAMES)) or not np.all(np.isfinite(matrix)):
        raise InactivityRiskTrainingError("Snapshot feature matrix is invalid.")
    return matrix, labels


def _predict(model, values):
    scores = np.asarray(model.predict_proba(values)[:, 1], dtype=float)
    if not np.all(np.isfinite(scores)) or np.any((scores < 0) | (scores > 1)):
        raise InactivityRiskTrainingError("Candidate emitted invalid probabilities.")
    return scores


def _recency_baseline(recency_days, bounds):
    lower, upper = bounds
    if upper <= lower:
        return np.full(len(recency_days), 0.5)
    return np.clip((np.asarray(recency_days, dtype=float) - lower) / (upper - lower), 0.0, 1.0)


def _diagnostic_threshold(labels, scores):
    unique_scores = tuple(sorted(set(float(value) for value in scores)))
    candidates = tuple(
        (unique_scores[index] + unique_scores[index + 1]) / 2
        for index in range(len(unique_scores) - 1)
    )
    if not candidates:
        return None
    results = []
    for threshold in candidates:
        metrics = evaluate_binary_probabilities(labels=labels, probabilities=scores, diagnostic_threshold=threshold, calibration_bin_count=5)
        results.append((metrics.f1 or 0.0, metrics.recall or 0.0, -threshold, threshold))
    return max(results)[-1]


def _score_distribution(scores):
    return ScoreDistribution(float(np.min(scores)), float(np.max(scores)), float(np.mean(scores)), float(np.quantile(scores, .1)), float(np.quantile(scores, .5)), float(np.quantile(scores, .9)))


def _confusion(labels, scores, threshold):
    if threshold is None:
        return None
    values = confusion_matrix(labels, (scores >= threshold).astype(int), labels=(0, 1)).ravel()
    return ConfusionEvidence(*(int(value) for value in values))


def _period_drift(snapshots, labels, scores):
    result = []
    for cutoff in sorted({item.cutoff_date for item in snapshots}):
        indices = [index for index, item in enumerate(snapshots) if item.cutoff_date == cutoff]
        period_labels, period_scores = labels[indices], scores[indices]
        result.append(PeriodDriftEvidence(cutoff, len(indices), float(np.mean(period_labels)), float(np.mean(period_scores)), float(np.mean((period_labels - period_scores) ** 2))))
    return tuple(result)


def _feature_associations(snapshots):
    matrix, labels = _feature_matrix(snapshots)
    result = []
    for index, name in enumerate(FEATURE_NAMES):
        positive, negative = matrix[labels == 1, index], matrix[labels == 0, index]
        positive_mean = float(np.mean(positive)) if len(positive) else None
        negative_mean = float(np.mean(negative)) if len(negative) else None
        difference = positive_mean - negative_mean if positive_mean is not None and negative_mean is not None else None
        result.append(FeatureAssociation(name, positive_mean, negative_mean, difference))
    return tuple(result)


def _split_snapshots(snapshots, split):
    return tuple(tuple(item for item in snapshots if item.cutoff_date in set(dates)) for dates in (split.train_cutoffs, split.validation_cutoffs, split.test_cutoffs))


def _failure_reasons(train, validation, test, minimum_training_rows):
    reasons = []
    if len(train) < minimum_training_rows:
        reasons.append("insufficient_training_rows")
    if not validation:
        reasons.append("empty_validation_cohort")
    if not test:
        reasons.append("empty_final_holdout_cohort")
    for cohort, name in ((train, "training"), (validation, "validation"), (test, "final_holdout")):
        if cohort and len({item.inactivity_risk_within_90_days for item in cohort}) < 2:
            reasons.append(f"{name}_labels_one_class")
    return tuple(reasons)


def _positive_rate(snapshots):
    return float(np.mean([item.inactivity_risk_within_90_days for item in snapshots])) if snapshots else None


def _validate_snapshot_dataset(dataset, split):
    if "synthetic_research_only" not in dataset.limitations:
        raise InactivityRiskTrainingError("Inactivity-risk research accepts synthetic snapshots only.")
    all_dates = split.train_cutoffs + split.validation_cutoffs + split.test_cutoffs + split.purged_cutoffs
    if not dataset.snapshots or len(all_dates) != len(set(all_dates)) or not split.train_cutoffs or not split.validation_cutoffs or not split.test_cutoffs:
        raise InactivityRiskTrainingError("Temporal split is incomplete or overlapping.")
    if max(split.train_cutoffs) > min(split.validation_cutoffs) - timedelta(days=90) or max(split.validation_cutoffs) > min(split.test_cutoffs) - timedelta(days=90):
        raise InactivityRiskTrainingError("Temporal split must purge overlapping 90-day label windows.")


def _snapshot_fingerprint(snapshots: Iterable[CustomerSnapshot]):
    payload = [(str(item.store_id), str(item.customer_id), item.cutoff_date.isoformat(), item.prior_purchase_count, str(item.prior_delivered_revenue_bdt), item.recency_days, item.inactivity_risk_within_90_days) for item in sorted(snapshots, key=lambda value: (str(value.store_id), str(value.customer_id), value.cutoff_date))]
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode("utf-8")).hexdigest()
