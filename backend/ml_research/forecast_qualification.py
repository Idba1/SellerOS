"""One-time untouched-holdout qualification for synthetic SellerOS demand experiments."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean
from typing import Iterable
from uuid import UUID

import numpy as np

from apps.forecast.core import HORIZON_DAYS
from ml_research.dataset_adapters import NormalizedSyntheticDataset
from ml_research.forecast_baselines import adapt_normalized_synthetic_dataset
from ml_research.forecast_features import ProductDemandFeatureConfig, ProductDemandFeatureRow, build_synthetic_feature_dataset
from ml_research.forecast_training import (
    ProductDemandTrainingConfig,
    SeriesTrainingResult,
    new_candidate_estimator,
    run_synthetic_product_demand_training,
)
from ml_research.temporal_evaluation import RegressionMetrics, build_final_holdout_manifest, evaluate_regression_metrics


class ForecastQualificationError(ValueError):
    """Raised when final-holdout qualification would violate a frozen experiment contract."""


@dataclass(frozen=True)
class QualificationMetrics:
    regression: RegressionMetrics
    signed_bias: float | None
    wape_percent: float | None
    mase: float | None
    convention_codes: tuple[str, ...]


@dataclass(frozen=True)
class HorizonErrorSummary:
    horizon_day: int
    observation_count: int
    metrics: QualificationMetrics


@dataclass(frozen=True)
class BaselineDelta:
    baseline_method: str
    mae_delta: float | None


@dataclass(frozen=True)
class HoldoutSeriesQualification:
    store_id: UUID
    product_id: UUID
    selected_strategy: str
    holdout_row_count: int
    holdout_actual_volume: float
    selected_metrics: QualificationMetrics
    baseline_metrics: tuple[tuple[str, QualificationMetrics], ...]
    baseline_deltas: tuple[BaselineDelta, ...]
    errors_by_horizon: tuple[HorizonErrorSummary, ...]


@dataclass(frozen=True)
class QualificationExclusion:
    store_id: UUID
    product_id: UUID
    reason_codes: tuple[str, ...]


@dataclass(frozen=True)
class DemandForecastQualificationReport:
    source_fingerprint: str
    code_revision: str
    feature_schema_version: str
    training_config: ProductDemandTrainingConfig
    qualified_series: tuple[HoldoutSeriesQualification, ...]
    excluded_series: tuple[QualificationExclusion, ...]
    promotion_recommendation: str
    limitations: tuple[str, ...]

    def aggregate_summary(self) -> dict[str, object]:
        """Return safe aggregate evidence without raw feature rows or predictions."""

        selected_counts: dict[str, int] = {}
        for series in self.qualified_series:
            selected_counts[series.selected_strategy] = selected_counts.get(series.selected_strategy, 0) + 1
        return {
            "source_fingerprint": self.source_fingerprint,
            "code_revision": self.code_revision,
            "feature_schema_version": self.feature_schema_version,
            "qualified_series_count": len(self.qualified_series),
            "excluded_series_count": len(self.excluded_series),
            "selected_strategy_counts": dict(sorted(selected_counts.items())),
            "promotion_recommendation": self.promotion_recommendation,
        }


def qualify_synthetic_product_demand_models(
    *,
    dataset: NormalizedSyntheticDataset,
    code_revision: str,
    feature_config: ProductDemandFeatureConfig = ProductDemandFeatureConfig(),
    training_config: ProductDemandTrainingConfig = ProductDemandTrainingConfig(),
) -> DemandForecastQualificationReport:
    """Freeze validation selection and score each synthetic series' final holdout once."""

    training = run_synthetic_product_demand_training(
        dataset=dataset,
        code_revision=code_revision,
        feature_config=feature_config,
        training_config=training_config,
    )
    features = build_synthetic_feature_dataset(dataset=dataset, config=feature_config)
    rows_by_series: dict[tuple[UUID, UUID], list[ProductDemandFeatureRow]] = {}
    for row in features.rows:
        rows_by_series.setdefault((row.store_id, row.product_id), []).append(row)
    units_by_series = {
        (item.demand_series.store_id, item.demand_series.product_id): {
            point.period_date: point.units for point in item.demand_series.points
        }
        for item in adapt_normalized_synthetic_dataset(dataset)
    }
    qualified: list[HoldoutSeriesQualification] = []
    excluded: list[QualificationExclusion] = [
        QualificationExclusion(item.store_id, item.product_id, item.reason_codes)
        for item in features.skipped_series
    ]
    for trained in training.series:
        key = (trained.store_id, trained.product_id)
        if not trained.selected_strategy:
            excluded.append(QualificationExclusion(*key, trained.failure_reasons))
            continue
        qualified.append(
            _qualify_series(
                trained=trained,
                rows=tuple(rows_by_series[key]),
                units_by_date=units_by_series[key],
                dataset_fingerprint=dataset.source_fingerprint,
                code_revision=code_revision,
                feature_schema_version=features.schema_version,
                training_config=training_config,
            )
        )
    return DemandForecastQualificationReport(
        source_fingerprint=dataset.source_fingerprint,
        code_revision=code_revision,
        feature_schema_version=features.schema_version,
        training_config=training_config,
        qualified_series=tuple(qualified),
        excluded_series=tuple(excluded),
        promotion_recommendation="research_only_threshold_not_approved",
        limitations=(
            "synthetic_holdout_only_not_real_seller_accuracy",
            "no_public_benchmark_without_approval",
            "no_confidence_intervals_calibrated",
            "no_artifact_or_live_inference",
            "acceptance_threshold_ml_dr_07_unresolved",
        ),
    )


def _qualify_series(*, trained: SeriesTrainingResult, rows, units_by_date, dataset_fingerprint, code_revision, feature_schema_version, training_config):
    ordered = tuple(sorted(rows, key=lambda row: (row.target_date, row.origin_date, row.horizon_day)))
    available_dates = _complete_target_dates(ordered)
    manifest = build_final_holdout_manifest(
        available_dates=available_dates,
        dataset_fingerprint=dataset_fingerprint,
        code_revision=code_revision,
        feature_schema_version=feature_schema_version,
        config=training_config.temporal_config,
    )
    holdout_rows = _rows_for_dates(ordered, manifest.final_holdout_dates)
    pre_holdout_rows = tuple(
        row
        for row in ordered
        if date.fromisoformat(row.target_date) in available_dates
        and date.fromisoformat(row.target_date) < manifest.final_holdout_dates[0]
    )
    if not holdout_rows or not pre_holdout_rows:
        raise ForecastQualificationError("Final holdout comparison cohort is incomplete.")
    actual = np.asarray([row.target_units for row in holdout_rows], dtype=float)
    selected_prediction = _selected_predictions(
        trained=trained,
        pre_holdout_rows=pre_holdout_rows,
        holdout_rows=holdout_rows,
        units_by_date=units_by_date,
        random_seed=training_config.random_seed,
    )
    baselines = _baseline_predictions(holdout_rows, units_by_date)
    scale = _mase_scale(units_by_date, manifest.final_holdout_dates[0])
    selected_metrics = calculate_qualification_metrics(actual, selected_prediction, scale)
    baseline_metrics = tuple(
        (method, calculate_qualification_metrics(actual, prediction, scale))
        for method, prediction in baselines
    )
    return HoldoutSeriesQualification(
        store_id=trained.store_id,
        product_id=trained.product_id,
        selected_strategy=trained.selected_strategy,
        holdout_row_count=len(holdout_rows),
        holdout_actual_volume=float(actual.sum()),
        selected_metrics=selected_metrics,
        baseline_metrics=baseline_metrics,
        baseline_deltas=tuple(
            BaselineDelta(
                baseline_method=method,
                mae_delta=_mae_delta(selected_metrics, metrics),
            )
            for method, metrics in baseline_metrics
        ),
        errors_by_horizon=tuple(
            _horizon_metrics(holdout_rows, actual, selected_prediction, scale, horizon)
            for horizon in range(1, HORIZON_DAYS + 1)
        ),
    )


def calculate_qualification_metrics(actual_values: Iterable[float], predicted_values: Iterable[float], mase_scale: float | None) -> QualificationMetrics:
    actual = tuple(float(value) for value in actual_values)
    predicted = tuple(float(value) for value in predicted_values)
    regression = evaluate_regression_metrics(actual, predicted)
    if not actual:
        return QualificationMetrics(regression, None, None, None, regression.convention_codes)
    absolute_errors = tuple(abs(observed - estimate) for observed, estimate in zip(actual, predicted))
    codes = list(regression.convention_codes)
    actual_total = sum(abs(value) for value in actual)
    if actual_total == 0:
        wape = None
        codes.append("wape_undefined_zero_actual_total")
    else:
        wape = 100 * sum(absolute_errors) / actual_total
    if mase_scale is None or mase_scale <= 0:
        mase = None
        codes.append("mase_undefined_zero_or_missing_training_scale")
    else:
        mase = fmean(absolute_errors) / mase_scale
    return QualificationMetrics(
        regression=regression,
        signed_bias=fmean(estimate - observed for observed, estimate in zip(actual, predicted)),
        wape_percent=wape,
        mase=mase,
        convention_codes=tuple(sorted(set(codes))),
    )


def _selected_predictions(*, trained, pre_holdout_rows, holdout_rows, units_by_date, random_seed):
    if trained.selected_strategy.startswith("baseline:"):
        method = trained.selected_strategy.removeprefix("baseline:")
        return dict(_baseline_predictions(holdout_rows, units_by_date))[method]
    candidate = next((item for item in trained.candidates if item.model_key == trained.selected_strategy), None)
    if candidate is None:
        raise ForecastQualificationError("Frozen validation selection is not in the candidate manifest.")
    estimator = new_candidate_estimator(
        model_family=candidate.model_family,
        configuration=candidate.configuration,
        random_seed=random_seed,
    )
    x_train, y_train = _as_arrays(pre_holdout_rows)
    x_holdout, _ = _as_arrays(holdout_rows)
    estimator.fit(x_train, y_train)
    predicted = np.maximum(np.asarray(estimator.predict(x_holdout), dtype=float), 0.0)
    if predicted.shape != (len(holdout_rows),) or not np.all(np.isfinite(predicted)):
        raise ForecastQualificationError("Frozen candidate produced invalid holdout predictions.")
    return predicted


def _baseline_predictions(rows, units_by_date):
    seasonal: list[float] = []
    trailing: list[float] = []
    for row in rows:
        target_date = date.fromisoformat(row.target_date)
        origin_date = date.fromisoformat(row.origin_date)
        try:
            seasonal.append(float(units_by_date[target_date - timedelta(days=HORIZON_DAYS)]))
            trailing.append(
                sum(units_by_date[origin_date - timedelta(days=offset)] for offset in range(1, 8))
                / HORIZON_DAYS
            )
        except KeyError as error:
            raise ForecastQualificationError("Baseline history is incomplete at holdout origin.") from error
    return (("trailing_7_day_mean", np.asarray(trailing)), ("seasonal_naive_7_day", np.asarray(seasonal)))


def _horizon_metrics(rows, actual, predicted, scale, horizon):
    indices = [index for index, row in enumerate(rows) if row.horizon_day == horizon]
    return HorizonErrorSummary(
        horizon_day=horizon,
        observation_count=len(indices),
        metrics=calculate_qualification_metrics(actual[indices], predicted[indices], scale),
    )


def _mase_scale(units_by_date, holdout_start):
    history_dates = tuple(sorted(value for value in units_by_date if value < holdout_start))
    differences = [
        abs(units_by_date[value] - units_by_date[value - timedelta(days=HORIZON_DAYS)])
        for value in history_dates
        if value - timedelta(days=HORIZON_DAYS) in units_by_date
    ]
    if not differences:
        return None
    scale = fmean(differences)
    return scale if scale > 0 else None


def _mae_delta(selected, baseline):
    if selected.regression.mae is None or baseline.regression.mae is None:
        return None
    return selected.regression.mae - baseline.regression.mae


def _rows_for_dates(rows, dates):
    included = {value.isoformat() for value in dates}
    return tuple(row for row in rows if row.target_date in included)


def _complete_target_dates(rows) -> tuple[date, ...]:
    horizons_by_target: dict[str, set[int]] = {}
    for row in rows:
        horizons_by_target.setdefault(row.target_date, set()).add(row.horizon_day)
    required = set(range(1, HORIZON_DAYS + 1))
    complete = tuple(
        date.fromisoformat(target_date)
        for target_date, horizons in horizons_by_target.items()
        if horizons == required
    )
    if not complete:
        raise ForecastQualificationError("No complete direct-horizon target cohort is available.")
    return tuple(sorted(complete))


def _as_arrays(rows):
    features = np.asarray([row.feature_values for row in rows], dtype=float)
    target = np.asarray([row.target_units for row in rows], dtype=float)
    if features.ndim != 2 or target.ndim != 1 or not np.all(np.isfinite(features)):
        raise ForecastQualificationError("Feature matrix is invalid.")
    return features, target
