"""Synthetic-only validation of SellerOS's approved seven-day forecast baselines."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from statistics import fmean
from typing import Iterable
from uuid import UUID

from apps.forecast.core import (
    HORIZON_DAYS,
    DailyDemandPoint,
    DailyDemandSeries,
    ForecastEligibility,
    assess_eligibility,
    seasonal_naive_seven_day_forecast,
    trailing_seven_day_mean_forecast,
)
from ml_research.dataset_adapters import NormalizedSyntheticDataset, SeriesQuality
from ml_research.temporal_evaluation import (
    RegressionMetrics,
    TemporalEvaluationConfig,
    TemporalEvaluationError,
    build_rolling_origin_manifests,
    evaluate_regression_metrics,
)


TRAILING_MEAN_METHOD = "trailing_7_day_mean"
SEASONAL_NAIVE_METHOD = "seasonal_naive_7_day"
SPARSE_NONZERO_RATIO = 0.2


class ForecastBaselineError(ValueError):
    """Raised when synthetic forecast-baseline research violates the v1 contract."""


@dataclass(frozen=True)
class AdaptedDemandSeries:
    demand_series: DailyDemandSeries
    demand_stratum: str
    quality_issue_codes: tuple[str, ...]


@dataclass(frozen=True)
class BaselineMetrics:
    regression: RegressionMetrics
    bias: float | None
    mase: float | None
    wape_percent: float | None
    convention_codes: tuple[str, ...]


@dataclass(frozen=True)
class MethodBaselineEvaluation:
    method: str
    fold_count: int
    metrics: BaselineMetrics | None


@dataclass(frozen=True)
class SeriesBaselineEvaluation:
    store_id: UUID
    product_id: UUID
    demand_stratum: str
    eligibility: ForecastEligibility
    trailing_mean: MethodBaselineEvaluation | None
    seasonal_naive: MethodBaselineEvaluation | None
    selected_method: str | None


@dataclass(frozen=True)
class StratumBaselineSummary:
    demand_stratum: str
    series_count: int
    eligible_series_count: int
    evaluated_series_count: int
    trailing_mean: MethodBaselineEvaluation | None
    seasonal_naive: MethodBaselineEvaluation | None


@dataclass(frozen=True)
class DatasetBaselineEvaluation:
    dataset_fingerprint: str
    horizon_days: int
    evaluation_config_fingerprint: str
    series: tuple[SeriesBaselineEvaluation, ...]
    strata: tuple[StratumBaselineSummary, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class _ForecastRun:
    actual: tuple[float, ...]
    predicted: tuple[float, ...]
    mase_scales: tuple[float | None, ...]


@dataclass(frozen=True)
class _SeriesRun:
    report: SeriesBaselineEvaluation
    trailing_run: _ForecastRun | None
    seasonal_run: _ForecastRun | None


def default_baseline_evaluation_config() -> TemporalEvaluationConfig:
    """Return bounded validation-only settings for the approved seven-day horizon."""

    return TemporalEvaluationConfig(
        minimum_train_days=56,
        validation_window_days=HORIZON_DAYS,
        final_holdout_days=HORIZON_DAYS,
        label_horizon_days=0,
        rolling_origin_count=3,
        rolling_step_days=HORIZON_DAYS,
    )


def adapt_normalized_synthetic_dataset(
    dataset: NormalizedSyntheticDataset,
) -> tuple[AdaptedDemandSeries, ...]:
    """Adapt only SML-02/05 fictional data to the existing daily-demand contract."""

    by_series: dict[tuple[UUID, UUID], list[DailyDemandPoint]] = {}
    for observation in dataset.observations:
        by_series.setdefault((observation.store_id, observation.product_id), []).append(
            DailyDemandPoint(observation.period_date, observation.delivered_units)
        )
    adapted: list[AdaptedDemandSeries] = []
    for quality in dataset.report.series:
        key = (quality.store_id, quality.product_id)
        points = tuple(sorted(by_series.get(key, ()), key=lambda point: point.period_date))
        start_date, end_date = _series_date_bounds(points)
        adapted.append(
            AdaptedDemandSeries(
                demand_series=DailyDemandSeries(
                    store_id=quality.store_id,
                    product_id=quality.product_id,
                    start_date=start_date,
                    end_date=end_date,
                    points=points,
                    coverage_complete=quality.coverage_complete,
                    duplicate_delivery_order_count=0,
                    return_affected_order_count=0,
                ),
                demand_stratum=_demand_stratum(quality),
                quality_issue_codes=quality.issue_codes,
            )
        )
    if not adapted:
        raise ForecastBaselineError("Synthetic dataset must contain at least one series.")
    return tuple(adapted)


def evaluate_synthetic_baselines(
    *,
    dataset: NormalizedSyntheticDataset,
    code_revision: str,
    feature_schema_version: str = "daily-delivered-units-v1",
    config: TemporalEvaluationConfig | None = None,
) -> DatasetBaselineEvaluation:
    """Evaluate both v1 methods on validation folds, excluding the final holdout."""

    evaluation_config = config or default_baseline_evaluation_config()
    _validate_baseline_config(evaluation_config)
    evaluated_runs = tuple(
        _evaluate_series(
            adapted=adapted,
            dataset_fingerprint=dataset.source_fingerprint,
            code_revision=code_revision,
            feature_schema_version=feature_schema_version,
            config=evaluation_config,
        )
        for adapted in adapt_normalized_synthetic_dataset(dataset)
    )
    series_results = tuple(run.report for run in evaluated_runs)
    return DatasetBaselineEvaluation(
        dataset_fingerprint=dataset.source_fingerprint,
        horizon_days=HORIZON_DAYS,
        evaluation_config_fingerprint=evaluation_config.fingerprint,
        series=series_results,
        strata=tuple(_summarize_stratum(evaluated_runs, value) for value in ("sparse", "dense")),
        limitations=(
            "synthetic_pipeline_proof_only",
            "final_holdout_reserved_for_later_qualification",
            "no_m5_benchmark_without_approved_source",
            "observed_delivered_units_are_sales_proxy_not_true_demand",
        ),
    )


def calculate_baseline_metrics(
    *,
    actual_values: Iterable[float],
    predicted_values: Iterable[float],
    mase_scales: Iterable[float | None],
) -> BaselineMetrics:
    """Calculate documented forecast metrics from validation-only errors."""

    actual = tuple(float(value) for value in actual_values)
    predicted = tuple(float(value) for value in predicted_values)
    scales = tuple(mase_scales)
    regression = evaluate_regression_metrics(actual, predicted)
    if not actual:
        return BaselineMetrics(regression, None, None, None, regression.convention_codes)
    absolute_errors = tuple(abs(observed - estimate) for observed, estimate in zip(actual, predicted))
    codes = list(regression.convention_codes)
    actual_total = sum(abs(value) for value in actual)
    if actual_total == 0:
        wape = None
        codes.append("wape_undefined_zero_actual_total")
    else:
        wape = 100 * sum(absolute_errors) / actual_total
    fold_error_count = len(actual) // HORIZON_DAYS
    if len(actual) % HORIZON_DAYS or len(scales) != fold_error_count:
        raise ForecastBaselineError("MASE scales must match complete forecast folds.")
    if any(scale is None or scale <= 0 for scale in scales):
        mase = None
        codes.append("mase_undefined_zero_or_missing_training_scale")
    else:
        fold_maes = [
            fmean(absolute_errors[index : index + HORIZON_DAYS])
            for index in range(0, len(actual), HORIZON_DAYS)
        ]
        mase = fmean(error / scale for error, scale in zip(fold_maes, scales))
    return BaselineMetrics(
        regression=regression,
        bias=fmean(estimate - observed for observed, estimate in zip(actual, predicted)),
        mase=mase,
        wape_percent=wape,
        convention_codes=tuple(sorted(set(codes))),
    )


def _evaluate_series(
    *,
    adapted: AdaptedDemandSeries,
    dataset_fingerprint: str,
    code_revision: str,
    feature_schema_version: str,
    config: TemporalEvaluationConfig,
) -> _SeriesRun:
    demand_series = adapted.demand_series
    eligibility = assess_eligibility(demand_series)
    if not eligibility.eligible:
        return _SeriesRun(
            report=SeriesBaselineEvaluation(
                store_id=demand_series.store_id,
                product_id=demand_series.product_id,
                demand_stratum=adapted.demand_stratum,
                eligibility=eligibility,
                trailing_mean=None,
                seasonal_naive=None,
                selected_method=None,
            ),
            trailing_run=None,
            seasonal_run=None,
        )
    units_by_date = {point.period_date: point.units for point in demand_series.points}
    try:
        folds = build_rolling_origin_manifests(
            available_dates=units_by_date,
            dataset_fingerprint=dataset_fingerprint,
            code_revision=code_revision,
            feature_schema_version=feature_schema_version,
            config=config,
        )
    except TemporalEvaluationError as error:
        raise ForecastBaselineError("Could not create the approved chronological validation folds.") from error
    trailing_run = _evaluate_method_runs(folds, units_by_date, TRAILING_MEAN_METHOD)
    seasonal_run = _evaluate_method_runs(folds, units_by_date, SEASONAL_NAIVE_METHOD)
    trailing = MethodBaselineEvaluation(
        method=TRAILING_MEAN_METHOD,
        fold_count=len(folds),
        metrics=calculate_baseline_metrics(
            actual_values=trailing_run.actual,
            predicted_values=trailing_run.predicted,
            mase_scales=trailing_run.mase_scales,
        ),
    )
    seasonal = MethodBaselineEvaluation(
        method=SEASONAL_NAIVE_METHOD,
        fold_count=len(folds),
        metrics=calculate_baseline_metrics(
            actual_values=seasonal_run.actual,
            predicted_values=seasonal_run.predicted,
            mase_scales=seasonal_run.mase_scales,
        ),
    )
    selected_method = _select_validation_baseline(trailing, seasonal)
    return _SeriesRun(
        report=SeriesBaselineEvaluation(
            store_id=demand_series.store_id,
            product_id=demand_series.product_id,
            demand_stratum=adapted.demand_stratum,
            eligibility=eligibility,
            trailing_mean=trailing,
            seasonal_naive=seasonal,
            selected_method=selected_method,
        ),
        trailing_run=trailing_run,
        seasonal_run=seasonal_run,
    )


def _evaluate_method_runs(
    folds,
    units_by_date: dict[date, int],
    method: str,
) -> _ForecastRun:
    actual_values: list[float] = []
    predicted_values: list[float] = []
    mase_scales: list[float | None] = []
    for fold in folds:
        train = [units_by_date[value] for value in fold.train_dates]
        actual = [units_by_date[value] for value in fold.validation_dates]
        if method == TRAILING_MEAN_METHOD:
            predicted = trailing_seven_day_mean_forecast(train)
        elif method == SEASONAL_NAIVE_METHOD:
            predicted = seasonal_naive_seven_day_forecast(train)
        else:
            raise ForecastBaselineError("Unknown baseline method.")
        if len(actual) != HORIZON_DAYS or len(predicted) != HORIZON_DAYS:
            raise ForecastBaselineError("Seven-day validation folds must be complete.")
        actual_values.extend(actual)
        predicted_values.extend(predicted)
        mase_scales.append(_seasonal_mase_scale(train))
    return _ForecastRun(tuple(actual_values), tuple(predicted_values), tuple(mase_scales))


def _summarize_stratum(
    evaluated_runs: tuple[_SeriesRun, ...], demand_stratum: str
) -> StratumBaselineSummary:
    selected = tuple(run for run in evaluated_runs if run.report.demand_stratum == demand_stratum)
    evaluated = tuple(
        run for run in selected if run.report.trailing_mean and run.report.seasonal_naive
    )
    return StratumBaselineSummary(
        demand_stratum=demand_stratum,
        series_count=len(selected),
        eligible_series_count=sum(run.report.eligibility.eligible for run in selected),
        evaluated_series_count=len(evaluated),
        trailing_mean=_aggregate_method_runs(evaluated, "trailing_run"),
        seasonal_naive=_aggregate_method_runs(evaluated, "seasonal_run"),
    )


def _aggregate_method_runs(
    evaluated: tuple[_SeriesRun, ...], attribute: str
) -> MethodBaselineEvaluation | None:
    runs = tuple(getattr(run, attribute) for run in evaluated)
    if not runs:
        return None
    if any(run is None for run in runs):
        raise ForecastBaselineError("Evaluated series must have complete baseline runs.")
    actual = tuple(value for run in runs if run for value in run.actual)
    predicted = tuple(value for run in runs if run for value in run.predicted)
    scales = tuple(value for run in runs if run for value in run.mase_scales)
    method = TRAILING_MEAN_METHOD if attribute == "trailing_run" else SEASONAL_NAIVE_METHOD
    return MethodBaselineEvaluation(
        method=method,
        fold_count=len(actual) // HORIZON_DAYS,
        metrics=calculate_baseline_metrics(
            actual_values=actual,
            predicted_values=predicted,
            mase_scales=scales,
        ),
    )


def _select_validation_baseline(
    trailing: MethodBaselineEvaluation, seasonal: MethodBaselineEvaluation
) -> str:
    if not trailing.metrics or not seasonal.metrics:
        raise ForecastBaselineError("Baseline selection requires validation metrics.")
    seasonal_mae = seasonal.metrics.regression.mae
    trailing_mae = trailing.metrics.regression.mae
    if seasonal_mae is None or trailing_mae is None:
        raise ForecastBaselineError("Baseline selection requires non-empty validation errors.")
    return SEASONAL_NAIVE_METHOD if seasonal_mae < trailing_mae else TRAILING_MEAN_METHOD


def _demand_stratum(quality: SeriesQuality) -> str:
    if quality.observed_day_count == 0:
        return "sparse"
    nonzero_ratio = quality.nonzero_observation_count / quality.observed_day_count
    return "sparse" if nonzero_ratio < SPARSE_NONZERO_RATIO else "dense"


def _series_date_bounds(points: tuple[DailyDemandPoint, ...]) -> tuple[date, date]:
    if not points:
        return date.min, date.min
    return points[0].period_date, points[-1].period_date


def _seasonal_mase_scale(train: list[int]) -> float | None:
    differences = [
        abs(train[index] - train[index - HORIZON_DAYS])
        for index in range(HORIZON_DAYS, len(train))
    ]
    if not differences:
        return None
    scale = fmean(differences)
    return scale if scale > 0 else None


def _validate_baseline_config(config: TemporalEvaluationConfig) -> None:
    config.validate()
    if config.validation_window_days != HORIZON_DAYS or config.final_holdout_days != HORIZON_DAYS:
        raise ForecastBaselineError("Only the approved seven-day horizon may be evaluated.")
    if config.label_horizon_days != 0:
        raise ForecastBaselineError("Demand baseline folds do not use a label-horizon purge.")
