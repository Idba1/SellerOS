"""Bounded, synthetic-only training experiments for SellerOS product-demand research."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from time import perf_counter
from typing import Iterable
from uuid import UUID

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from apps.forecast.core import HORIZON_DAYS
from ml_research.dataset_adapters import NormalizedSyntheticDataset
from ml_research.forecast_baselines import adapt_normalized_synthetic_dataset
from ml_research.forecast_features import (
    ProductDemandFeatureConfig,
    ProductDemandFeatureDataset,
    ProductDemandFeatureRow,
    build_synthetic_feature_dataset,
)
from ml_research.temporal_evaluation import (
    RegressionMetrics,
    TemporalEvaluationConfig,
    build_rolling_origin_manifests,
    evaluate_regression_metrics,
)


class ForecastTrainingError(ValueError):
    """Raised when a bounded synthetic model experiment is invalid or unsafe."""


@dataclass(frozen=True)
class ProductDemandTrainingConfig:
    temporal_config: TemporalEvaluationConfig = TemporalEvaluationConfig(
        minimum_train_days=56,
        validation_window_days=HORIZON_DAYS,
        final_holdout_days=HORIZON_DAYS,
        label_horizon_days=0,
        rolling_origin_count=3,
        rolling_step_days=HORIZON_DAYS,
    )
    ridge_alphas: tuple[float, ...] = (0.1, 1.0)
    tree_max_leaf_nodes: tuple[int, ...] = (7, 15)
    tree_learning_rate: float = 0.08
    tree_max_iterations: int = 80
    random_seed: int = 20261129
    max_fit_runs_per_series: int = 12

    def validate(self) -> None:
        self.temporal_config.validate()
        if (
            self.temporal_config.validation_window_days != HORIZON_DAYS
            or self.temporal_config.final_holdout_days != HORIZON_DAYS
            or self.temporal_config.label_horizon_days != 0
        ):
            raise ForecastTrainingError("Training must use the approved seven-day temporal windows.")
        if not self.ridge_alphas or any(not math.isfinite(value) or value <= 0 for value in self.ridge_alphas):
            raise ForecastTrainingError("Ridge alphas must be positive finite values.")
        if not self.tree_max_leaf_nodes or any(value < 2 for value in self.tree_max_leaf_nodes):
            raise ForecastTrainingError("Tree leaf limits must be integers of at least two.")
        if not math.isfinite(self.tree_learning_rate) or not 0 < self.tree_learning_rate <= 1:
            raise ForecastTrainingError("Tree learning rate must be within (0, 1].")
        if not 1 <= self.tree_max_iterations <= 500:
            raise ForecastTrainingError("Tree iterations must be bounded from 1 to 500.")
        if not 0 <= self.random_seed <= 2**63 - 1:
            raise ForecastTrainingError("Training seed is invalid.")
        if not 1 <= self.max_fit_runs_per_series <= 48:
            raise ForecastTrainingError("Fit-run budget must be bounded from 1 to 48.")


@dataclass(frozen=True)
class FoldModelEvaluation:
    fold_index: int
    train_row_count: int
    validation_row_count: int
    prediction_minimum: float
    prediction_maximum: float
    metrics: RegressionMetrics


@dataclass(frozen=True)
class CandidateModelEvaluation:
    model_key: str
    model_family: str
    configuration: tuple[tuple[str, float | int], ...]
    folds: tuple[FoldModelEvaluation, ...]
    validation_metrics: RegressionMetrics


@dataclass(frozen=True)
class SimpleBaselineEvaluation:
    method: str
    validation_metrics: RegressionMetrics


@dataclass(frozen=True)
class SeriesTrainingResult:
    store_id: UUID
    product_id: UUID
    feature_row_count: int
    candidates: tuple[CandidateModelEvaluation, ...]
    baselines: tuple[SimpleBaselineEvaluation, ...]
    selected_strategy: str | None
    failure_reasons: tuple[str, ...]


@dataclass(frozen=True)
class ProductDemandTrainingReport:
    source_fingerprint: str
    feature_schema_version: str
    feature_names: tuple[str, ...]
    training_config: ProductDemandTrainingConfig
    runtime_seconds: float
    series: tuple[SeriesTrainingResult, ...]
    limitations: tuple[str, ...]


def run_synthetic_product_demand_training(
    *,
    dataset: NormalizedSyntheticDataset,
    code_revision: str,
    feature_config: ProductDemandFeatureConfig = ProductDemandFeatureConfig(),
    training_config: ProductDemandTrainingConfig = ProductDemandTrainingConfig(),
) -> ProductDemandTrainingReport:
    """Train/evaluate separate research models per fictional store/product; retain no artifact."""

    feature_config.validate()
    training_config.validate()
    _require_code_revision(code_revision)
    started_at = perf_counter()
    features = build_synthetic_feature_dataset(dataset=dataset, config=feature_config)
    rows_by_series: dict[tuple[UUID, UUID], list[ProductDemandFeatureRow]] = defaultdict(list)
    for row in features.rows:
        rows_by_series[(row.store_id, row.product_id)].append(row)
    units_by_series = {
        (item.demand_series.store_id, item.demand_series.product_id): {
            point.period_date: point.units for point in item.demand_series.points
        }
        for item in adapt_normalized_synthetic_dataset(dataset)
    }
    results = tuple(
        _train_series(
            rows=tuple(rows),
            units_by_date=units_by_series[key],
            dataset_fingerprint=dataset.source_fingerprint,
            code_revision=code_revision,
            feature_schema_version=features.schema_version,
            training_config=training_config,
        )
        for key, rows in sorted(rows_by_series.items(), key=lambda item: (str(item[0][0]), str(item[0][1])))
    )
    return ProductDemandTrainingReport(
        source_fingerprint=dataset.source_fingerprint,
        feature_schema_version=features.schema_version,
        feature_names=features.feature_names,
        training_config=training_config,
        runtime_seconds=perf_counter() - started_at,
        series=results,
        limitations=(
            "synthetic_research_only",
            "per_store_product_models_not_live_tenant_artifacts",
            "final_holdout_reserved_for_sml_10",
            "unseen_series_unavailable",
            "predictions_are_continuous_nonnegative_estimates_not_transactions",
        ),
    )


def _train_series(
    *,
    rows: tuple[ProductDemandFeatureRow, ...],
    units_by_date: dict[date, int],
    dataset_fingerprint: str,
    code_revision: str,
    feature_schema_version: str,
    training_config: ProductDemandTrainingConfig,
) -> SeriesTrainingResult:
    first = rows[0]
    ordered_rows = tuple(sorted(rows, key=lambda row: (row.target_date, row.origin_date, row.horizon_day)))
    available_dates = tuple(sorted({date.fromisoformat(row.target_date) for row in ordered_rows}))
    try:
        folds = build_rolling_origin_manifests(
            available_dates=available_dates,
            dataset_fingerprint=dataset_fingerprint,
            code_revision=code_revision,
            feature_schema_version=feature_schema_version,
            config=training_config.temporal_config,
        )
    except ValueError as error:
        return SeriesTrainingResult(
            store_id=first.store_id,
            product_id=first.product_id,
            feature_row_count=len(rows),
            candidates=(),
            baselines=(),
            selected_strategy=None,
            failure_reasons=("insufficient_temporal_training_rows",),
        )
    specifications = _candidate_specifications(training_config)
    if len(specifications) * len(folds) > training_config.max_fit_runs_per_series:
        raise ForecastTrainingError("Candidate grid exceeds the configured fit-run budget.")
    candidates = tuple(
        _evaluate_candidate(
            specification=specification,
            rows=ordered_rows,
            folds=folds,
            random_seed=training_config.random_seed,
        )
        for specification in specifications
    )
    baselines = _evaluate_simple_baselines(
        rows=ordered_rows,
        folds=folds,
        units_by_date=units_by_date,
    )
    selected_strategy = _select_validation_strategy(candidates=candidates, baselines=baselines)
    return SeriesTrainingResult(
        store_id=first.store_id,
        product_id=first.product_id,
        feature_row_count=len(rows),
        candidates=candidates,
        baselines=baselines,
        selected_strategy=selected_strategy,
        failure_reasons=(),
    )


def _candidate_specifications(config: ProductDemandTrainingConfig) -> tuple[tuple[str, str, tuple[tuple[str, float | int], ...]], ...]:
    ridge = tuple(
        (f"ridge_alpha_{alpha:g}", "ridge", (("alpha", alpha),)) for alpha in config.ridge_alphas
    )
    tree = tuple(
        (
            f"hist_gradient_boosting_leaves_{leaves}",
            "hist_gradient_boosting",
            (
                ("learning_rate", config.tree_learning_rate),
                ("max_iter", config.tree_max_iterations),
                ("max_leaf_nodes", leaves),
            ),
        )
        for leaves in config.tree_max_leaf_nodes
    )
    return ridge + tree


def _evaluate_candidate(*, specification, rows, folds, random_seed: int) -> CandidateModelEvaluation:
    model_key, model_family, configuration = specification
    actual_values: list[float] = []
    predicted_values: list[float] = []
    fold_results: list[FoldModelEvaluation] = []
    for fold_index, fold in enumerate(folds):
        train_rows = _rows_for_dates(rows, fold.train_dates)
        validation_rows = _rows_for_dates(rows, fold.validation_dates)
        if not train_rows or not validation_rows:
            raise ForecastTrainingError("Temporal fold does not contain feature rows.")
        estimator = new_candidate_estimator(
            model_family=model_family,
            configuration=configuration,
            random_seed=random_seed + fold_index,
        )
        x_train, y_train = _as_arrays(train_rows)
        x_validation, y_validation = _as_arrays(validation_rows)
        estimator.fit(x_train, y_train)
        predictions = np.maximum(np.asarray(estimator.predict(x_validation), dtype=float), 0.0)
        if predictions.shape != y_validation.shape or not np.all(np.isfinite(predictions)):
            raise ForecastTrainingError("Candidate produced invalid predictions.")
        metrics = evaluate_regression_metrics(y_validation.tolist(), predictions.tolist())
        actual_values.extend(y_validation.tolist())
        predicted_values.extend(predictions.tolist())
        fold_results.append(
            FoldModelEvaluation(
                fold_index=fold_index,
                train_row_count=len(train_rows),
                validation_row_count=len(validation_rows),
                prediction_minimum=float(predictions.min()),
                prediction_maximum=float(predictions.max()),
                metrics=metrics,
            )
        )
    return CandidateModelEvaluation(
        model_key=model_key,
        model_family=model_family,
        configuration=configuration,
        folds=tuple(fold_results),
        validation_metrics=evaluate_regression_metrics(actual_values, predicted_values),
    )


def _evaluate_simple_baselines(*, rows, folds, units_by_date) -> tuple[SimpleBaselineEvaluation, ...]:
    actual_values: list[float] = []
    seasonal_predictions: list[float] = []
    trailing_predictions: list[float] = []
    for fold in folds:
        for row in _rows_for_dates(rows, fold.validation_dates):
            target_date = date.fromisoformat(row.target_date)
            origin_date = date.fromisoformat(row.origin_date)
            try:
                seasonal_predictions.append(float(units_by_date[target_date - timedelta(days=HORIZON_DAYS)]))
                trailing_predictions.append(
                    sum(units_by_date[origin_date - timedelta(days=offset)] for offset in range(1, 8))
                    / HORIZON_DAYS
                )
            except KeyError as error:
                raise ForecastTrainingError("Baseline history is incomplete at a validation origin.") from error
            actual_values.append(float(row.target_units))
    return (
        SimpleBaselineEvaluation(
            method="trailing_7_day_mean",
            validation_metrics=evaluate_regression_metrics(actual_values, trailing_predictions),
        ),
        SimpleBaselineEvaluation(
            method="seasonal_naive_7_day",
            validation_metrics=evaluate_regression_metrics(actual_values, seasonal_predictions),
        ),
    )


def _select_validation_strategy(*, candidates, baselines) -> str:
    eligible = tuple(item for item in candidates if item.validation_metrics.mae is not None)
    simple = tuple(item for item in baselines if item.validation_metrics.mae is not None)
    if not eligible or not simple:
        raise ForecastTrainingError("Validation selection requires candidate and baseline metrics.")
    best_candidate = min(eligible, key=lambda item: (item.validation_metrics.mae, item.model_key))
    best_baseline = min(simple, key=lambda item: (item.validation_metrics.mae, item.method))
    if best_candidate.validation_metrics.mae < best_baseline.validation_metrics.mae:
        return best_candidate.model_key
    return f"baseline:{best_baseline.method}"


def new_candidate_estimator(*, model_family, configuration, random_seed: int):
    parameters = dict(configuration)
    if model_family == "ridge":
        return Pipeline(
            (
                ("standardize", StandardScaler()),
                ("ridge", Ridge(alpha=float(parameters["alpha"]))),
            )
        )
    if model_family == "hist_gradient_boosting":
        return HistGradientBoostingRegressor(
            learning_rate=float(parameters["learning_rate"]),
            max_iter=int(parameters["max_iter"]),
            max_leaf_nodes=int(parameters["max_leaf_nodes"]),
            l2_regularization=0.1,
            random_state=random_seed,
        )
    raise ForecastTrainingError("Unknown candidate model family.")


def _rows_for_dates(rows, dates: Iterable[date]) -> tuple[ProductDemandFeatureRow, ...]:
    accepted = {value.isoformat() for value in dates}
    return tuple(row for row in rows if row.target_date in accepted)


def _as_arrays(rows: tuple[ProductDemandFeatureRow, ...]) -> tuple[np.ndarray, np.ndarray]:
    features = np.asarray([row.feature_values for row in rows], dtype=float)
    target = np.asarray([row.target_units for row in rows], dtype=float)
    if features.ndim != 2 or target.ndim != 1 or not np.all(np.isfinite(features)):
        raise ForecastTrainingError("Feature matrix is invalid.")
    return features, target


def _require_code_revision(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ForecastTrainingError("Code revision must be recorded for research training.")
