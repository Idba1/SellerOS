"""Synthetic-only, store-isolated aggregate delivered-unit forecast research."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean
from uuid import UUID

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from apps.forecast.core import HORIZON_DAYS, DailyDemandPoint, DailyDemandSeries, assess_eligibility
from ml_research.dataset_adapters import NormalizedSyntheticDataset
from ml_research.forecast_baselines import adapt_normalized_synthetic_dataset
from ml_research.temporal_evaluation import TemporalEvaluationConfig, build_rolling_origin_manifests, evaluate_regression_metrics


class AggregateSalesError(ValueError):
    """Raised when aggregate research would conceal incomplete product coverage."""


@dataclass(frozen=True)
class AggregateMetrics:
    mae: float | None
    rmse: float | None
    wape_percent: float | None
    observation_count: int
    convention_codes: tuple[str, ...]


@dataclass(frozen=True)
class AggregateMethodEvaluation:
    method: str
    metrics: AggregateMetrics


@dataclass(frozen=True)
class StoreAggregateForecastResult:
    store_id: UUID
    result_state: str
    included_product_count: int
    excluded_products: tuple[tuple[UUID, tuple[str, ...]], ...]
    methods: tuple[AggregateMethodEvaluation, ...]
    selected_method: str | None
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class AggregateSalesForecastReport:
    dataset_fingerprint: str
    horizon_days: int
    store_results: tuple[StoreAggregateForecastResult, ...]
    limitations: tuple[str, ...]


def aggregate_sales_config() -> TemporalEvaluationConfig:
    return TemporalEvaluationConfig(
        minimum_train_days=56,
        validation_window_days=HORIZON_DAYS,
        final_holdout_days=HORIZON_DAYS,
        label_horizon_days=0,
        rolling_origin_count=3,
        rolling_step_days=HORIZON_DAYS,
    )


def evaluate_synthetic_aggregate_sales(*, dataset: NormalizedSyntheticDataset, code_revision: str) -> AggregateSalesForecastReport:
    """Compare direct and complete bottom-up store forecasts without pooling stores."""

    if not code_revision.strip():
        raise AggregateSalesError("Code revision is required for research evidence.")
    per_store: dict[UUID, list[DailyDemandSeries]] = {}
    excluded: dict[UUID, list[tuple[UUID, tuple[str, ...]]]] = {}
    for adapted in adapt_normalized_synthetic_dataset(dataset):
        series = adapted.demand_series
        eligibility = assess_eligibility(series)
        if eligibility.eligible:
            per_store.setdefault(series.store_id, []).append(series)
        else:
            excluded.setdefault(series.store_id, []).append((series.product_id, eligibility.reasons))
            per_store.setdefault(series.store_id, [])
    stores = sorted(per_store, key=str)
    results = tuple(
        _evaluate_store(
            store_id=store_id,
            products=tuple(per_store[store_id]),
            excluded=tuple(excluded.get(store_id, ())),
            dataset_fingerprint=dataset.source_fingerprint,
            code_revision=code_revision,
        )
        for store_id in stores
    )
    return AggregateSalesForecastReport(
        dataset_fingerprint=dataset.source_fingerprint,
        horizon_days=HORIZON_DAYS,
        store_results=results,
        limitations=(
            "synthetic_research_only",
            "excluded_product_blocks_complete_aggregate",
            "no_live_seller_ml_release",
            "acceptance_threshold_ml_dr_07_unresolved",
        ),
    )


def _evaluate_store(*, store_id, products, excluded, dataset_fingerprint, code_revision):
    if excluded or not products:
        return StoreAggregateForecastResult(
            store_id=store_id,
            result_state="unavailable_incomplete_product_coverage",
            included_product_count=len(products),
            excluded_products=tuple(sorted(excluded, key=lambda item: str(item[0]))),
            methods=(),
            selected_method=None,
            limitations=("partial_bottom_up_sum_prohibited",),
        )
    aggregate = _sum_store_series(store_id, products)
    config = aggregate_sales_config()
    dates = tuple(point.period_date for point in aggregate.points)
    folds = build_rolling_origin_manifests(
        available_dates=dates,
        dataset_fingerprint=dataset_fingerprint,
        code_revision=code_revision,
        feature_schema_version="selleros.store-delivered-units.v1",
        config=config,
    )
    actual: list[float] = []
    direct_ridge: list[float] = []
    direct_trailing: list[float] = []
    direct_seasonal: list[float] = []
    bottom_up: list[float] = []
    units = {point.period_date: point.units for point in aggregate.points}
    product_units = [{point.period_date: point.units for point in series.points} for series in products]
    rows = _feature_rows(aggregate.points)
    for fold in folds:
        train = [row for row in rows if row[0] in fold.train_dates]
        validation = [row for row in rows if row[0] in fold.validation_dates]
        if not train or not validation:
            raise AggregateSalesError("Aggregate temporal fold is incomplete.")
        model = Pipeline((("standardize", StandardScaler()), ("ridge", Ridge(alpha=1.0))))
        model.fit(np.asarray([row[2] for row in train]), np.asarray([row[3] for row in train], dtype=float))
        ridge_prediction = np.maximum(model.predict(np.asarray([row[2] for row in validation])), 0.0)
        for row, predicted in zip(validation, ridge_prediction, strict=True):
            target_date, origin, _, target = row
            actual.append(float(target))
            direct_ridge.append(float(predicted))
            direct_trailing.append(fmean(units[origin - timedelta(days=offset)] for offset in range(1, 8)))
            direct_seasonal.append(float(units[target_date - timedelta(days=HORIZON_DAYS)]))
            bottom_up.append(float(sum(values[target_date - timedelta(days=HORIZON_DAYS)] for values in product_units)))
    methods = (
        AggregateMethodEvaluation("direct_ridge", aggregate_metrics(actual, direct_ridge)),
        AggregateMethodEvaluation("direct_trailing_7_day_mean", aggregate_metrics(actual, direct_trailing)),
        AggregateMethodEvaluation("direct_seasonal_naive_7_day", aggregate_metrics(actual, direct_seasonal)),
        AggregateMethodEvaluation("bottom_up_seasonal_naive_7_day", aggregate_metrics(actual, bottom_up)),
    )
    selected = min(methods, key=lambda item: (float("inf") if item.metrics.mae is None else item.metrics.mae, item.method))
    return StoreAggregateForecastResult(
        store_id=store_id,
        result_state="research_evaluated",
        included_product_count=len(products),
        excluded_products=(),
        methods=methods,
        selected_method=selected.method,
        limitations=("research_selection_not_release_qualification",),
    )


def aggregate_metrics(actual_values, predicted_values) -> AggregateMetrics:
    regression = evaluate_regression_metrics(tuple(actual_values), tuple(predicted_values))
    actual = tuple(float(value) for value in actual_values)
    predicted = tuple(float(value) for value in predicted_values)
    total = sum(abs(value) for value in actual)
    codes = list(regression.convention_codes)
    if total == 0:
        wape = None
        codes.append("wape_undefined_zero_actual_total")
    else:
        wape = 100 * sum(abs(observed - estimate) for observed, estimate in zip(actual, predicted, strict=True)) / total
    return AggregateMetrics(regression.mae, regression.rmse, wape, regression.observation_count, tuple(sorted(set(codes))))


def _sum_store_series(store_id, products):
    dates = tuple(point.period_date for point in products[0].points)
    if any(tuple(point.period_date for point in series.points) != dates for series in products[1:]):
        raise AggregateSalesError("Eligible product calendars are not aligned.")
    return DailyDemandSeries(
        store_id=store_id,
        product_id=UUID(int=0),
        start_date=dates[0],
        end_date=dates[-1],
        points=tuple(DailyDemandPoint(day, sum(series.points[index].units for series in products)) for index, day in enumerate(dates)),
        coverage_complete=True,
        duplicate_delivery_order_count=0,
        return_affected_order_count=0,
    )


def _feature_rows(points):
    rows = []
    for origin_index in range(7, len(points) - HORIZON_DAYS + 1):
        origin_date = points[origin_index].period_date
        history = points[:origin_index]
        for horizon in range(1, HORIZON_DAYS + 1):
            target = points[origin_index + horizon - 1]
            rows.append((target.period_date, origin_date, (float(history[-1].units), float(history[-7].units), float(target.period_date.weekday()), float(horizon)), target.units))
    return tuple(rows)
