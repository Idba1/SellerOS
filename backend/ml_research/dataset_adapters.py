"""Versioned, offline adapters for approved SellerOS ML research inputs."""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, pstdev
from uuid import UUID

from apps.forecast.synthetic import SCHEMA_VERSION, SYNTHETIC_LABEL
from ml_research.benchmark_registry import APPROVED_RESEARCH, BenchmarkDatasetSpec


class DatasetAdapterError(ValueError):
    """Safe error that does not include raw dataset rows or local paths."""


@dataclass(frozen=True)
class NormalizedDailyObservation:
    store_id: UUID
    product_id: UUID
    period_date: date
    delivered_units: int


@dataclass(frozen=True)
class SeriesQuality:
    store_id: UUID
    product_id: UUID
    expected_day_count: int
    observed_day_count: int
    missing_day_count: int
    zero_observation_count: int
    nonzero_observation_count: int
    coverage_complete: bool
    outlier_candidate_count: int
    issue_codes: tuple[str, ...]


@dataclass(frozen=True)
class DatasetQualityReport:
    schema_version: str
    provenance: str
    source_fingerprint: str
    series_count: int
    observation_count: int
    complete_series_count: int
    incomplete_series_count: int
    issue_counts: tuple[tuple[str, int], ...]
    series: tuple[SeriesQuality, ...]


@dataclass(frozen=True)
class NormalizedSyntheticDataset:
    schema_version: str
    source_fingerprint: str
    observations: tuple[NormalizedDailyObservation, ...]
    report: DatasetQualityReport


def load_synthetic_historical_sales(path: Path) -> NormalizedSyntheticDataset:
    """Read one SML-02 JSON manifest without mutating or imputing its raw data."""

    payload = _read_json_object(Path(path))
    _validate_synthetic_manifest_metadata(payload)
    fingerprint = _validate_fingerprint(payload)
    date_range = _parse_date_range(payload)
    declared_stores = _declared_stores(payload)
    observations: list[NormalizedDailyObservation] = []
    series_quality: list[SeriesQuality] = []
    observed_keys: set[tuple[UUID, UUID, date]] = set()
    for series in _require_list(payload, "series"):
        normalized, quality = _normalize_series(
            series=series,
            date_range=date_range,
            declared_stores=declared_stores,
            observed_keys=observed_keys,
        )
        observations.extend(normalized)
        series_quality.append(quality)
    if not series_quality:
        raise DatasetAdapterError("Synthetic dataset must include at least one series.")
    observations.sort(
        key=lambda row: (row.period_date, str(row.store_id), str(row.product_id))
    )
    report = _quality_report(
        fingerprint=fingerprint,
        observations=observations,
        series_quality=series_quality,
    )
    return NormalizedSyntheticDataset(
        schema_version=SCHEMA_VERSION,
        source_fingerprint=fingerprint,
        observations=tuple(observations),
        report=report,
    )


def require_approved_public_benchmark(specification: BenchmarkDatasetSpec) -> None:
    """Make the public-data gate explicit before a future source adapter runs."""

    if specification.approval_status != APPROVED_RESEARCH:
        raise DatasetAdapterError(
            "Public benchmark use is blocked until its registered approval is granted."
        )


def _read_json_object(path: Path) -> dict[str, object]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DatasetAdapterError("Synthetic dataset manifest could not be read.") from error
    if not isinstance(payload, dict):
        raise DatasetAdapterError("Synthetic dataset manifest must be a JSON object.")
    return payload


def _validate_synthetic_manifest_metadata(payload: dict[str, object]) -> None:
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise DatasetAdapterError("Unsupported synthetic dataset schema version.")
    if payload.get("provenance") != "synthetic" or payload.get("label") != SYNTHETIC_LABEL:
        raise DatasetAdapterError("Synthetic dataset provenance label is invalid.")
    if (
        not isinstance(payload.get("generator"), str)
        or not payload["generator"]
        or isinstance(payload.get("seed"), bool)
        or not isinstance(payload.get("seed"), int)
    ):
        raise DatasetAdapterError("Synthetic dataset generator metadata is invalid.")


def _validate_fingerprint(payload: dict[str, object]) -> str:
    fingerprint = payload.get("fingerprint_sha256")
    if not isinstance(fingerprint, str) or len(fingerprint) != 64:
        raise DatasetAdapterError("Synthetic dataset fingerprint is invalid.")
    unsigned_payload = dict(payload)
    unsigned_payload.pop("fingerprint_sha256", None)
    actual = hashlib.sha256(_canonical_bytes(unsigned_payload)).hexdigest()
    if fingerprint != actual:
        raise DatasetAdapterError("Synthetic dataset fingerprint does not match its contents.")
    return fingerprint


def _parse_date_range(payload: dict[str, object]) -> tuple[date, date, int]:
    raw_range = payload.get("date_range")
    if not isinstance(raw_range, dict):
        raise DatasetAdapterError("Synthetic dataset date range is invalid.")
    start_date = _parse_date(raw_range.get("start_date"))
    end_date = _parse_date(raw_range.get("end_date"))
    day_count = raw_range.get("day_count")
    if (
        isinstance(day_count, bool)
        or not isinstance(day_count, int)
        or day_count < 1
        or end_date < start_date
    ):
        raise DatasetAdapterError("Synthetic dataset date range is invalid.")
    if (end_date - start_date).days + 1 != day_count:
        raise DatasetAdapterError("Synthetic dataset day count does not match its date range.")
    return start_date, end_date, day_count


def _declared_stores(payload: dict[str, object]) -> dict[str, UUID]:
    stores: dict[str, UUID] = {}
    for raw_store in _require_list(payload, "stores"):
        if not isinstance(raw_store, dict):
            raise DatasetAdapterError("Synthetic store metadata is invalid.")
        store_key = raw_store.get("store_key")
        store_id = _parse_uuid(raw_store.get("store_id"))
        if not isinstance(store_key, str) or not store_key or store_key in stores:
            raise DatasetAdapterError("Synthetic store keys must be unique and non-empty.")
        stores[store_key] = store_id
    if not stores:
        raise DatasetAdapterError("Synthetic dataset must declare at least one store.")
    if len(set(stores.values())) != len(stores):
        raise DatasetAdapterError("Synthetic store identifiers must be unique.")
    return stores


def _normalize_series(
    *,
    series: object,
    date_range: tuple[date, date, int],
    declared_stores: dict[str, UUID],
    observed_keys: set[tuple[UUID, UUID, date]],
) -> tuple[tuple[NormalizedDailyObservation, ...], SeriesQuality]:
    if not isinstance(series, dict):
        raise DatasetAdapterError("Synthetic series metadata is invalid.")
    start_date, end_date, expected_day_count = date_range
    store_key = series.get("store_key")
    store_id = _parse_uuid(series.get("store_id"))
    product_id = _parse_uuid(series.get("product_id"))
    product_key = series.get("product_key")
    coverage_complete = series.get("coverage_complete")
    if (
        not isinstance(store_key, str)
        or declared_stores.get(store_key) != store_id
        or not isinstance(product_key, str)
        or not product_key
        or not isinstance(coverage_complete, bool)
    ):
        raise DatasetAdapterError("Synthetic series tenant or coverage metadata is invalid.")
    missing_dates = {_parse_date(value) for value in _require_list(series, "missing_dates")}
    if len(missing_dates) != len(_require_list(series, "missing_dates")):
        raise DatasetAdapterError("Synthetic series has duplicate missing dates.")
    expected_dates = {
        start_date + timedelta(days=offset) for offset in range(expected_day_count)
    }
    if not missing_dates.issubset(expected_dates) or coverage_complete != (not missing_dates):
        raise DatasetAdapterError("Synthetic series coverage metadata is inconsistent.")
    normalized: list[NormalizedDailyObservation] = []
    observed_dates: set[date] = set()
    for raw_observation in _require_list(series, "observations"):
        if not isinstance(raw_observation, dict):
            raise DatasetAdapterError("Synthetic observation is invalid.")
        period_date = _parse_date(raw_observation.get("period_date"))
        units = raw_observation.get("delivered_units")
        if (
            period_date not in expected_dates
            or period_date in missing_dates
            or period_date in observed_dates
            or isinstance(units, bool)
            or not isinstance(units, int)
            or units < 0
        ):
            raise DatasetAdapterError("Synthetic observation has invalid date or units.")
        key = (store_id, product_id, period_date)
        if key in observed_keys:
            raise DatasetAdapterError("Duplicate store/product/day observation key.")
        observed_keys.add(key)
        observed_dates.add(period_date)
        normalized.append(
            NormalizedDailyObservation(
                store_id=store_id,
                product_id=product_id,
                period_date=period_date,
                delivered_units=units,
            )
        )
    if observed_dates | missing_dates != expected_dates:
        raise DatasetAdapterError("Every synthetic date must be observed or explicitly unknown.")
    normalized.sort(key=lambda row: row.period_date)
    values = [row.delivered_units for row in normalized]
    issue_codes = _issue_codes(
        coverage_complete=coverage_complete,
        values=values,
        expected_day_count=expected_day_count,
    )
    return tuple(normalized), SeriesQuality(
        store_id=store_id,
        product_id=product_id,
        expected_day_count=expected_day_count,
        observed_day_count=len(normalized),
        missing_day_count=len(missing_dates),
        zero_observation_count=sum(value == 0 for value in values),
        nonzero_observation_count=sum(value > 0 for value in values),
        coverage_complete=coverage_complete,
        outlier_candidate_count=_outlier_candidate_count(values),
        issue_codes=issue_codes,
    )


def _issue_codes(*, coverage_complete: bool, values: list[int], expected_day_count: int) -> tuple[str, ...]:
    issues: list[str] = []
    if not coverage_complete:
        issues.append("history_coverage_unknown")
    if not values:
        issues.append("no_observations")
    elif all(value == 0 for value in values):
        issues.append("complete_known_zero_sales")
    elif sum(value > 0 for value in values) / expected_day_count < 0.2:
        issues.append("sparse_observed_demand")
    return tuple(issues)


def _outlier_candidate_count(values: list[int]) -> int:
    if len(values) < 8 or len(set(values)) < 2:
        return 0
    average = mean(values)
    deviation = pstdev(values)
    if not math.isfinite(average) or not math.isfinite(deviation) or deviation == 0:
        raise DatasetAdapterError("Synthetic numeric values are non-finite or invalid.")
    return sum(abs(value - average) > 4 * deviation for value in values)


def _quality_report(
    *,
    fingerprint: str,
    observations: list[NormalizedDailyObservation],
    series_quality: list[SeriesQuality],
) -> DatasetQualityReport:
    issue_counts: dict[str, int] = {}
    for series in series_quality:
        for issue in series.issue_codes:
            issue_counts[issue] = issue_counts.get(issue, 0) + 1
    return DatasetQualityReport(
        schema_version=SCHEMA_VERSION,
        provenance="synthetic",
        source_fingerprint=fingerprint,
        series_count=len(series_quality),
        observation_count=len(observations),
        complete_series_count=sum(series.coverage_complete for series in series_quality),
        incomplete_series_count=sum(not series.coverage_complete for series in series_quality),
        issue_counts=tuple(sorted(issue_counts.items())),
        series=tuple(series_quality),
    )


def _parse_date(value: object) -> date:
    if not isinstance(value, str):
        raise DatasetAdapterError("Dataset date must be an ISO date string.")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise DatasetAdapterError("Dataset date must be an ISO date string.") from error


def _parse_uuid(value: object) -> UUID:
    if not isinstance(value, str):
        raise DatasetAdapterError("Dataset identifier must be a UUID string.")
    try:
        return UUID(value)
    except ValueError as error:
        raise DatasetAdapterError("Dataset identifier must be a UUID string.") from error


def _require_list(payload: dict[str, object], key: str) -> list[object]:
    value = payload.get(key)
    if not isinstance(value, list):
        raise DatasetAdapterError("Dataset list field is invalid.")
    return value


def _canonical_bytes(payload: dict[str, object]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )
