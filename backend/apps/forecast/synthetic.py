"""Generate isolated, fictional daily demand data for offline ML research."""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from tempfile import gettempdir
from typing import TYPE_CHECKING
from uuid import NAMESPACE_URL, UUID, uuid5

if TYPE_CHECKING:
    from apps.forecast.pipeline import DailyDemandSeries


SCHEMA_VERSION = "selleros.synthetic-historical-sales.v1"
SYNTHETIC_LABEL = "SYNTHETIC DATA — NOT SELLER PERFORMANCE"
GENERATOR_ID = "apps.forecast.synthetic.generate_synthetic_historical_sales"
SCENARIOS = ("eligible", "intermittent", "zero_sales", "unknown_coverage")


class SyntheticDatasetError(ValueError):
    """Raised when a research-only synthetic dataset is invalid or unsafe to write."""


@dataclass(frozen=True)
class SyntheticDatasetConfig:
    """Input-only configuration for a reproducible synthetic research dataset."""

    start_date: date = date(2025, 1, 1)
    day_count: int = 365
    store_count: int = 3
    products_per_store: int = 20
    seed: int = 20261129

    def validate(self) -> None:
        if not isinstance(self.start_date, date):
            raise SyntheticDatasetError("start_date must be a date.")
        if (
            isinstance(self.day_count, bool)
            or not isinstance(self.day_count, int)
            or not 56 <= self.day_count <= 3_660
        ):
            raise SyntheticDatasetError("day_count must be an integer from 56 to 3660.")
        if (
            isinstance(self.store_count, bool)
            or not isinstance(self.store_count, int)
            or not 1 <= self.store_count <= 100
        ):
            raise SyntheticDatasetError("store_count must be an integer from 1 to 100.")
        if (
            isinstance(self.products_per_store, bool)
            or not isinstance(self.products_per_store, int)
            or not 1 <= self.products_per_store <= 1_000
        ):
            raise SyntheticDatasetError(
                "products_per_store must be an integer from 1 to 1000."
            )
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise SyntheticDatasetError("seed must be an integer.")
        if self.store_count * self.products_per_store < len(SCENARIOS):
            raise SyntheticDatasetError(
                "At least four store/product series are required to cover every scenario."
            )

    @property
    def end_date(self) -> date:
        return self.start_date + timedelta(days=self.day_count - 1)


@dataclass(frozen=True)
class SyntheticStore:
    store_key: str
    store_id: UUID


@dataclass(frozen=True)
class SyntheticDailyObservation:
    period_date: date
    delivered_units: int


@dataclass(frozen=True)
class SyntheticDemandSeries:
    store_key: str
    store_id: UUID
    product_key: str
    product_id: UUID
    scenario: str
    start_date: date
    end_date: date
    coverage_complete: bool
    missing_dates: tuple[date, ...]
    observations: tuple[SyntheticDailyObservation, ...]

    def validate(self) -> None:
        if self.scenario not in SCENARIOS:
            raise SyntheticDatasetError("Unknown synthetic demand scenario.")
        if self.end_date < self.start_date:
            raise SyntheticDatasetError("Series end_date must not precede start_date.")
        if self.coverage_complete != (not self.missing_dates):
            raise SyntheticDatasetError(
                "coverage_complete must be false exactly when dates are unknown."
            )
        expected_dates = set(_date_range(self.start_date, self.end_date))
        observation_dates = [observation.period_date for observation in self.observations]
        missing_dates = set(self.missing_dates)
        if len(observation_dates) != len(set(observation_dates)):
            raise SyntheticDatasetError("Duplicate daily observations are not allowed.")
        if len(self.missing_dates) != len(missing_dates):
            raise SyntheticDatasetError("Duplicate missing dates are not allowed.")
        if not set(observation_dates).issubset(expected_dates) or not missing_dates.issubset(
            expected_dates
        ):
            raise SyntheticDatasetError("Observation dates must be inside the series range.")
        if set(observation_dates) & missing_dates:
            raise SyntheticDatasetError("A date cannot be both observed and unknown.")
        if set(observation_dates) | missing_dates != expected_dates:
            raise SyntheticDatasetError("Every date must be observed or explicitly unknown.")
        if any(
            isinstance(observation.delivered_units, bool)
            or not isinstance(observation.delivered_units, int)
            or observation.delivered_units < 0
            for observation in self.observations
        ):
            raise SyntheticDatasetError("Delivered units must be non-negative integers.")

    def to_pipeline_series(self) -> "DailyDemandSeries":
        """Adapt this fixture to the existing pipeline without claiming unknown is zero.

        The pipeline has no missing-value field. Unknown dates are zero-filled only
        as a transport value while ``coverage_complete=False`` guarantees that its
        eligibility gate refuses a numerical forecast.
        """

        from apps.forecast.pipeline import DailyDemandPoint, DailyDemandSeries

        self.validate()
        units_by_date = {
            observation.period_date: observation.delivered_units
            for observation in self.observations
        }
        return DailyDemandSeries(
            store_id=self.store_id,
            product_id=self.product_id,
            start_date=self.start_date,
            end_date=self.end_date,
            points=tuple(
                DailyDemandPoint(period_date, units_by_date.get(period_date, 0))
                for period_date in _date_range(self.start_date, self.end_date)
            ),
            coverage_complete=self.coverage_complete,
            duplicate_delivery_order_count=0,
            return_affected_order_count=0,
        )


@dataclass(frozen=True)
class SyntheticHistoricalSalesDataset:
    config: SyntheticDatasetConfig
    stores: tuple[SyntheticStore, ...]
    series: tuple[SyntheticDemandSeries, ...]

    def validate(self) -> None:
        self.config.validate()
        expected_store_count = self.config.store_count
        expected_series_count = self.config.store_count * self.config.products_per_store
        if len(self.stores) != expected_store_count or len(self.series) != expected_series_count:
            raise SyntheticDatasetError("Dataset does not match its configured tenant shape.")
        store_keys = [store.store_key for store in self.stores]
        store_ids = [store.store_id for store in self.stores]
        if len(store_keys) != len(set(store_keys)) or len(store_ids) != len(set(store_ids)):
            raise SyntheticDatasetError("Synthetic stores must have unique keys and identifiers.")
        known_stores = {store.store_key: store.store_id for store in self.stores}
        product_keys = []
        for item in self.series:
            item.validate()
            if item.store_key not in known_stores or known_stores[item.store_key] != item.store_id:
                raise SyntheticDatasetError("A series must belong to a declared synthetic store.")
            if (
                item.start_date != self.config.start_date
                or item.end_date != self.config.end_date
            ):
                raise SyntheticDatasetError("Series dates must match the dataset configuration.")
            product_keys.append(item.product_key)
        if len(product_keys) != len(set(product_keys)):
            raise SyntheticDatasetError("Synthetic product keys must be unique across tenants.")
        observed_scenarios = {item.scenario for item in self.series}
        if set(SCENARIOS) - observed_scenarios:
            raise SyntheticDatasetError("Dataset must retain each required demand scenario.")

    @property
    def fingerprint(self) -> str:
        self.validate()
        return hashlib.sha256(_canonical_bytes(self._manifest_without_fingerprint())).hexdigest()

    def to_manifest(self) -> dict[str, object]:
        self.validate()
        manifest = self._manifest_without_fingerprint()
        manifest["fingerprint_sha256"] = self.fingerprint
        return manifest

    def _manifest_without_fingerprint(self) -> dict[str, object]:
        return {
            "schema_version": SCHEMA_VERSION,
            "provenance": "synthetic",
            "label": SYNTHETIC_LABEL,
            "generator": GENERATOR_ID,
            "seed": self.config.seed,
            "date_range": {
                "start_date": self.config.start_date.isoformat(),
                "end_date": self.config.end_date.isoformat(),
                "day_count": self.config.day_count,
            },
            "tenant_shape": {
                "store_count": self.config.store_count,
                "products_per_store": self.config.products_per_store,
            },
            "stores": [
                {"store_key": store.store_key, "store_id": str(store.store_id)}
                for store in self.stores
            ],
            "series": [
                {
                    "store_key": item.store_key,
                    "store_id": str(item.store_id),
                    "product_key": item.product_key,
                    "product_id": str(item.product_id),
                    "scenario": item.scenario,
                    "coverage_complete": item.coverage_complete,
                    "missing_dates": [day.isoformat() for day in item.missing_dates],
                    "observations": [
                        {
                            "period_date": observation.period_date.isoformat(),
                            "delivered_units": observation.delivered_units,
                        }
                        for observation in item.observations
                    ],
                }
                for item in self.series
            ],
        }


def generate_synthetic_historical_sales(
    config: SyntheticDatasetConfig = SyntheticDatasetConfig(),
) -> SyntheticHistoricalSalesDataset:
    """Build reproducible, fictional demand series without reading or writing Django data."""

    config.validate()
    generator = random.Random(config.seed)
    stores = tuple(
        SyntheticStore(
            store_key=f"synthetic-store-{store_index:03d}",
            store_id=_stable_id(f"store:{store_index}"),
        )
        for store_index in range(1, config.store_count + 1)
    )
    series: list[SyntheticDemandSeries] = []
    series_index = 0
    for store in stores:
        for product_index in range(1, config.products_per_store + 1):
            scenario = SCENARIOS[series_index % len(SCENARIOS)]
            product_key = f"{store.store_key}-product-{product_index:03d}"
            series.append(
                _build_series(
                    config=config,
                    random_source=generator,
                    store=store,
                    product_key=product_key,
                    product_id=_stable_id(f"product:{product_key}"),
                    scenario=scenario,
                    series_index=series_index,
                )
            )
            series_index += 1
    dataset = SyntheticHistoricalSalesDataset(config=config, stores=stores, series=tuple(series))
    dataset.validate()
    return dataset


def write_synthetic_dataset(
    *, dataset: SyntheticHistoricalSalesDataset, output_path: Path
) -> Path:
    """Write a manifest once to an explicit ignored/temp target; never overwrite."""

    dataset.validate()
    target = Path(output_path)
    if target.suffix.lower() != ".json":
        raise SyntheticDatasetError("Synthetic dataset output must be a .json file.")
    if not _is_allowed_output_target(target):
        raise SyntheticDatasetError(
            "Synthetic data may be written only to ignored data/generated or a temporary directory."
        )
    if not target.parent.is_dir():
        raise SyntheticDatasetError("Create an explicit output directory before writing data.")
    try:
        with target.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(dataset.to_manifest(), handle, indent=2, sort_keys=True)
            handle.write("\n")
    except FileExistsError as error:
        raise SyntheticDatasetError("Refusing to overwrite an existing synthetic dataset.") from error
    return target


def _build_series(
    *,
    config: SyntheticDatasetConfig,
    random_source: random.Random,
    store: SyntheticStore,
    product_key: str,
    product_id: UUID,
    scenario: str,
    series_index: int,
) -> SyntheticDemandSeries:
    missing_dates = _missing_dates(config, scenario)
    observations = tuple(
        SyntheticDailyObservation(
            period_date=period_date,
            delivered_units=_units_for_day(
                scenario=scenario,
                day_index=day_index,
                day_count=config.day_count,
                series_index=series_index,
                random_source=random_source,
            ),
        )
        for day_index, period_date in enumerate(_date_range(config.start_date, config.end_date))
        if period_date not in missing_dates
    )
    return SyntheticDemandSeries(
        store_key=store.store_key,
        store_id=store.store_id,
        product_key=product_key,
        product_id=product_id,
        scenario=scenario,
        start_date=config.start_date,
        end_date=config.end_date,
        coverage_complete=not missing_dates,
        missing_dates=missing_dates,
        observations=observations,
    )


def _units_for_day(
    *,
    scenario: str,
    day_index: int,
    day_count: int,
    series_index: int,
    random_source: random.Random,
) -> int:
    if scenario == "zero_sales":
        return 0
    if scenario == "intermittent":
        return 1 + (series_index % 3) if day_index % 30 == 0 else 0
    weekly_effect = (0, 1, 2, 2, 3, 1, 0)[day_index % 7]
    trend = (day_index * 4) // max(day_count, 1)
    baseline = 3 + (series_index % 5) + weekly_effect + trend
    return max(0, baseline + random_source.randint(-1, 1))


def _missing_dates(config: SyntheticDatasetConfig, scenario: str) -> tuple[date, ...]:
    if scenario != "unknown_coverage":
        return ()
    return tuple(
        period_date
        for day_index, period_date in enumerate(_date_range(config.start_date, config.end_date))
        if day_index % 11 == 5
    )


def _date_range(start_date: date, end_date: date) -> tuple[date, ...]:
    return tuple(
        start_date + timedelta(days=offset)
        for offset in range((end_date - start_date).days + 1)
    )


def _stable_id(value: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"selleros-synthetic-history-v1:{value}")


def _is_allowed_output_target(target: Path) -> bool:
    repository_root = Path(__file__).resolve().parents[3]
    generated_root = (repository_root / "data" / "generated").resolve()
    temporary_root = Path(gettempdir()).resolve()
    resolved_target = target.resolve()
    return _is_within(resolved_target, generated_root) or _is_within(
        resolved_target, temporary_root
    )


def _is_within(target: Path, root: Path) -> bool:
    try:
        target.relative_to(root)
    except ValueError:
        return False
    return True


def _canonical_bytes(value: dict[str, object]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )
