"""Past-only direct multi-step features for the approved SellerOS seven-day horizon."""
from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import fmean, pstdev
from typing import Iterable
from uuid import UUID

from apps.forecast.core import HORIZON_DAYS, DailyDemandPoint, DailyDemandSeries, assess_eligibility
from ml_research.dataset_adapters import NormalizedSyntheticDataset
from ml_research.forecast_baselines import AdaptedDemandSeries, adapt_normalized_synthetic_dataset


FEATURE_SCHEMA_VERSION = "selleros.product-demand-features.v1"
LAG_DAYS = (1, 7, 14, 28)
ROLLING_WINDOWS = (7, 14, 28)


class FeatureBuildError(ValueError):
    """Raised when a series cannot safely produce past-only research features."""


@dataclass(frozen=True)
class ProductDemandFeatureConfig:
    forecast_horizon_days: int = HORIZON_DAYS
    lag_days: tuple[int, ...] = LAG_DAYS
    rolling_windows: tuple[int, ...] = ROLLING_WINDOWS

    def validate(self) -> None:
        if self.forecast_horizon_days != HORIZON_DAYS:
            raise FeatureBuildError("Only the approved seven-day forecast horizon is supported.")
        _validate_positive_unique(self.lag_days, "lag_days")
        _validate_positive_unique(self.rolling_windows, "rolling_windows")
        if max(self.lag_days + self.rolling_windows) > 366:
            raise FeatureBuildError("Feature windows exceed the bounded research history.")

    @property
    def minimum_history_days(self) -> int:
        self.validate()
        return max(self.lag_days + self.rolling_windows)

    @property
    def feature_names(self) -> tuple[str, ...]:
        self.validate()
        names = [f"lag_{day}" for day in self.lag_days]
        names.extend(f"rolling_mean_{day}" for day in self.rolling_windows)
        names.extend(f"rolling_std_{day}" for day in self.rolling_windows)
        names.extend(("origin_weekday", "target_weekday", "target_month", "horizon_day"))
        return tuple(names)


@dataclass(frozen=True)
class ProductDemandFeatureRow:
    store_id: UUID
    product_id: UUID
    origin_date: str
    target_date: str
    horizon_day: int
    feature_values: tuple[float, ...]
    target_units: int

    def as_feature_mapping(self, config: ProductDemandFeatureConfig) -> dict[str, float]:
        if len(self.feature_values) != len(config.feature_names):
            raise FeatureBuildError("Feature row does not match the configured schema.")
        return dict(zip(config.feature_names, self.feature_values, strict=True))


@dataclass(frozen=True)
class SkippedFeatureSeries:
    store_id: UUID
    product_id: UUID
    reason_codes: tuple[str, ...]


@dataclass(frozen=True)
class ProductDemandFeatureDataset:
    schema_version: str
    source_fingerprint: str
    config: ProductDemandFeatureConfig
    rows: tuple[ProductDemandFeatureRow, ...]
    skipped_series: tuple[SkippedFeatureSeries, ...]

    @property
    def feature_names(self) -> tuple[str, ...]:
        return self.config.feature_names

    @property
    def series_row_counts(self) -> tuple[tuple[UUID, UUID, int], ...]:
        counts: dict[tuple[UUID, UUID], int] = {}
        for row in self.rows:
            key = (row.store_id, row.product_id)
            counts[key] = counts.get(key, 0) + 1
        return tuple(
            sorted(
                ((store_id, product_id, count) for (store_id, product_id), count in counts.items()),
                key=lambda value: (str(value[0]), str(value[1])),
            )
        )


def build_synthetic_feature_dataset(
    *,
    dataset: NormalizedSyntheticDataset,
    config: ProductDemandFeatureConfig = ProductDemandFeatureConfig(),
) -> ProductDemandFeatureDataset:
    """Build synthetic-only rows, retaining store/product identifiers to prevent cross-series joins."""

    config.validate()
    rows: list[ProductDemandFeatureRow] = []
    skipped: list[SkippedFeatureSeries] = []
    for adapted in adapt_normalized_synthetic_dataset(dataset):
        try:
            rows.extend(build_features_for_series(adapted=adapted, config=config))
        except FeatureBuildError as error:
            skipped.append(
                SkippedFeatureSeries(
                    store_id=adapted.demand_series.store_id,
                    product_id=adapted.demand_series.product_id,
                    reason_codes=(str(error),),
                )
            )
    return ProductDemandFeatureDataset(
        schema_version=FEATURE_SCHEMA_VERSION,
        source_fingerprint=dataset.source_fingerprint,
        config=config,
        rows=tuple(rows),
        skipped_series=tuple(skipped),
    )


def build_features_for_series(
    *,
    adapted: AdaptedDemandSeries,
    config: ProductDemandFeatureConfig = ProductDemandFeatureConfig(),
) -> tuple[ProductDemandFeatureRow, ...]:
    """Create origin/target rows using only values dated strictly before the origin."""

    config.validate()
    series = adapted.demand_series
    if not series.coverage_complete:
        raise FeatureBuildError("history_coverage_unknown")
    _validate_complete_daily_points(series)
    eligibility = assess_eligibility(series)
    if not eligibility.eligible:
        raise FeatureBuildError(";".join(eligibility.reasons))
    points = series.points
    first_origin_index = config.minimum_history_days
    last_origin_index = len(points) - config.forecast_horizon_days
    if last_origin_index < first_origin_index:
        raise FeatureBuildError("cold_start_insufficient_history_for_feature_window")
    rows: list[ProductDemandFeatureRow] = []
    for origin_index in range(first_origin_index, last_origin_index + 1):
        history = points[:origin_index]
        origin = points[origin_index]
        for horizon_day in range(1, config.forecast_horizon_days + 1):
            target = points[origin_index + horizon_day - 1]
            values = _feature_values(
                history=history,
                origin=origin,
                target=target,
                horizon_day=horizon_day,
                config=config,
            )
            rows.append(
                ProductDemandFeatureRow(
                    store_id=series.store_id,
                    product_id=series.product_id,
                    origin_date=origin.period_date.isoformat(),
                    target_date=target.period_date.isoformat(),
                    horizon_day=horizon_day,
                    feature_values=values,
                    target_units=target.units,
                )
            )
    return tuple(rows)


def _feature_values(
    *,
    history: tuple[DailyDemandPoint, ...],
    origin: DailyDemandPoint,
    target: DailyDemandPoint,
    horizon_day: int,
    config: ProductDemandFeatureConfig,
) -> tuple[float, ...]:
    if any(point.period_date >= origin.period_date for point in history):
        raise FeatureBuildError("future_or_origin_sales_in_feature_history")
    history_units = tuple(point.units for point in history)
    values: list[float] = []
    values.extend(float(history_units[-day]) for day in config.lag_days)
    for window in config.rolling_windows:
        values.append(fmean(history_units[-window:]))
    for window in config.rolling_windows:
        values.append(pstdev(history_units[-window:]))
    values.extend(
        (
            float(origin.period_date.weekday()),
            float(target.period_date.weekday()),
            float(target.period_date.month),
            float(horizon_day),
        )
    )
    if any(not math.isfinite(value) for value in values):
        raise FeatureBuildError("nonfinite_feature_value")
    return tuple(values)


def _validate_complete_daily_points(series: DailyDemandSeries) -> None:
    if not series.points:
        raise FeatureBuildError("cold_start_no_observations")
    expected_dates = [
        series.start_date.fromordinal(series.start_date.toordinal() + offset)
        for offset in range((series.end_date - series.start_date).days + 1)
    ]
    actual_dates = [point.period_date for point in series.points]
    if actual_dates != expected_dates:
        raise FeatureBuildError("date_gap_in_complete_series")
    if any(point.units < 0 for point in series.points):
        raise FeatureBuildError("negative_observed_units")


def _validate_positive_unique(values: tuple[int, ...], name: str) -> None:
    if not values or any(isinstance(value, bool) or not isinstance(value, int) or value < 1 for value in values):
        raise FeatureBuildError(f"{name} must contain positive integer windows.")
    if len(values) != len(set(values)):
        raise FeatureBuildError(f"{name} must not contain duplicate windows.")
