"""Privacy-preserving, read-only monitoring for SellerOS ML research.

This module deliberately keeps only bounded aggregate telemetry in process memory.
It has no Django route, database writes, external alerting, retraining, or release
control.  Callers must perform server-side authorization before they provide a
store ID; this module immediately replaces that ID with an HMAC tenant token.
"""
from __future__ import annotations

import hashlib
import hmac
import math
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable
from uuid import UUID


MONITORING_SCHEMA_VERSION = "selleros.ml-monitoring.v1"
OUTCOMES = frozenset(("eligible", "failure", "fallback"))
COHORTS = frozenset(("baseline", "current"))
DEFAULT_MONITORED_FEATURES = frozenset(
    (
        "lag_1",
        "lag_7",
        "lag_14",
        "lag_28",
        "rolling_mean_7",
        "rolling_mean_14",
        "rolling_mean_28",
        "rolling_std_7",
        "rolling_std_14",
        "rolling_std_28",
        "origin_weekday",
        "target_weekday",
        "target_month",
        "horizon_day",
    )
)


class MLMonitoringError(ValueError):
    """Safe monitoring rejection without leaking tenant data or configuration."""


@dataclass(frozen=True)
class MonitoringPolicy:
    """Conservative review triggers, not production qualification thresholds."""

    tenant_hmac_key: bytes
    retention_days: int = 30
    max_latency_samples: int = 256
    minimum_request_count_for_rate_review: int = 20
    minimum_mature_labels: int = 10
    failure_rate_review_threshold: float = 0.01
    fallback_rate_review_threshold: float = 0.05
    minimum_data_completeness: float = 0.95
    latency_p95_review_ms: float = 1000.0
    psi_warning_threshold: float = 0.20
    psi_review_threshold: float = 0.30
    allowed_feature_names: frozenset[str] = DEFAULT_MONITORED_FEATURES

    def validate(self) -> None:
        if not isinstance(self.tenant_hmac_key, bytes) or len(self.tenant_hmac_key) < 32:
            raise MLMonitoringError("Monitoring tenant key must contain at least 32 bytes.")
        if not 1 <= self.retention_days <= 365:
            raise MLMonitoringError("Monitoring retention must be between 1 and 365 days.")
        if not 8 <= self.max_latency_samples <= 4096:
            raise MLMonitoringError("Latency sample capacity is outside the supported range.")
        if self.minimum_request_count_for_rate_review < 1 or self.minimum_mature_labels < 1:
            raise MLMonitoringError("Monitoring minimum counts must be positive.")
        for value, name in (
            (self.failure_rate_review_threshold, "Failure rate threshold"),
            (self.fallback_rate_review_threshold, "Fallback rate threshold"),
            (self.minimum_data_completeness, "Data completeness threshold"),
        ):
            if not isinstance(value, (int, float)) or not 0 <= float(value) <= 1:
                raise MLMonitoringError(f"{name} must be between zero and one.")
        if (
            not isinstance(self.latency_p95_review_ms, (int, float))
            or not math.isfinite(float(self.latency_p95_review_ms))
            or self.latency_p95_review_ms <= 0
        ):
            raise MLMonitoringError("Latency review threshold must be a positive finite value.")
        if not 0 < self.psi_warning_threshold <= self.psi_review_threshold:
            raise MLMonitoringError("PSI review thresholds are invalid.")
        if not self.allowed_feature_names or any(
            not isinstance(name, str) or not name for name in self.allowed_feature_names
        ):
            raise MLMonitoringError("Monitored feature allowlist is invalid.")


@dataclass(frozen=True)
class DriftIndicator:
    feature_name: str
    population_stability_index: float | None
    state: str
    warning_codes: tuple[str, ...]


@dataclass(frozen=True)
class DelayedErrorMetrics:
    state: str
    mature_label_count: int
    pending_label_count: int
    missing_label_count: int
    late_label_count: int
    mae: float | None
    rmse: float | None
    signed_bias: float | None
    wape_percent: float | None
    warning_codes: tuple[str, ...]


@dataclass(frozen=True)
class MonitoringReport:
    schema_version: str
    available: bool
    model_version: str
    request_count: int
    eligibility_rate: float | None
    failure_rate: float | None
    fallback_rate: float | None
    data_completeness: float | None
    p50_latency_ms: float | None
    p95_latency_ms: float | None
    latency_sample_count: int
    delayed_error: DelayedErrorMetrics
    drift_indicators: tuple[DriftIndicator, ...]
    review_codes: tuple[str, ...]
    limitations: tuple[str, ...]


@dataclass
class _MonitoringBucket:
    first_observed_at: datetime
    last_observed_at: datetime
    request_count: int = 0
    eligible_count: int = 0
    failure_count: int = 0
    fallback_count: int = 0
    completeness_total: float = 0.0
    latency_samples: list[float] = field(default_factory=list)
    mature_label_count: int = 0
    pending_label_count: int = 0
    missing_label_count: int = 0
    late_label_count: int = 0
    absolute_error_total: float = 0.0
    squared_error_total: float = 0.0
    signed_error_total: float = 0.0
    absolute_actual_total: float = 0.0
    histograms: dict[str, dict[str, tuple[int, ...]]] = field(default_factory=dict)


class MLMonitoringLedger:
    """Bounded telemetry ledger with store-isolated, read-only diagnostics."""

    def __init__(
        self,
        policy: MonitoringPolicy,
        *,
        now: Callable[[], datetime] | None = None,
        aggregate_authorizer: Callable[[str], bool] | None = None,
    ):
        policy.validate()
        self.policy = policy
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._aggregate_authorizer = aggregate_authorizer or (lambda _operator_id: False)
        self._buckets: dict[tuple[str, str], _MonitoringBucket] = {}

    def record_inference(
        self,
        *,
        store_id: UUID,
        model_version: str,
        outcome: str,
        latency_ms: float,
        data_completeness: float,
        observed_at: datetime | None = None,
    ) -> None:
        """Record one aggregate-safe inference outcome without raw inputs or IDs."""

        model_version = _require_model_version(model_version)
        if outcome not in OUTCOMES:
            raise MLMonitoringError("Monitoring outcome is not supported.")
        latency = _finite_nonnegative(latency_ms, "Latency")
        completeness = _proportion(data_completeness, "Data completeness")
        captured_at = _utc_timestamp(observed_at or self._now(), "Observation timestamp")
        bucket = self._bucket(store_id, model_version, captured_at)
        bucket.request_count += 1
        if outcome == "eligible":
            bucket.eligible_count += 1
        elif outcome == "failure":
            bucket.failure_count += 1
        else:
            bucket.fallback_count += 1
        bucket.completeness_total += completeness
        bucket.latency_samples.append(latency)
        if len(bucket.latency_samples) > self.policy.max_latency_samples:
            del bucket.latency_samples[: len(bucket.latency_samples) - self.policy.max_latency_samples]

    def record_delayed_outcome(
        self,
        *,
        store_id: UUID,
        model_version: str,
        predicted_value: float | None,
        actual_value: float | None,
        due_at: datetime,
        observed_at: datetime | None = None,
    ) -> None:
        """Record only accumulated matured error; raw predictions/actuals are discarded."""

        model_version = _require_model_version(model_version)
        due = _utc_timestamp(due_at, "Outcome due timestamp")
        observed = _utc_timestamp(observed_at or self._now(), "Outcome observation timestamp")
        bucket = self._bucket(store_id, model_version, observed)
        if actual_value is None:
            if observed < due:
                bucket.pending_label_count += 1
            else:
                bucket.missing_label_count += 1
            return
        actual = _finite_nonnegative(actual_value, "Actual value")
        predicted = _finite_nonnegative(predicted_value, "Predicted value")
        if observed < due:
            raise MLMonitoringError("Outcome is not mature at the supplied observation timestamp.")
        error = predicted - actual
        bucket.mature_label_count += 1
        bucket.absolute_error_total += abs(error)
        bucket.squared_error_total += error * error
        bucket.signed_error_total += error
        bucket.absolute_actual_total += abs(actual)
        if observed > due:
            bucket.late_label_count += 1

    def record_feature_histogram(
        self,
        *,
        store_id: UUID,
        model_version: str,
        feature_name: str,
        cohort: str,
        bin_counts: Iterable[int],
        observed_at: datetime | None = None,
    ) -> None:
        """Store bounded aggregate bin counts, never raw feature values."""

        model_version = _require_model_version(model_version)
        if feature_name not in self.policy.allowed_feature_names:
            raise MLMonitoringError("Feature is not approved for telemetry.")
        if cohort not in COHORTS:
            raise MLMonitoringError("Histogram cohort is not supported.")
        bins = _validated_bins(bin_counts)
        captured_at = _utc_timestamp(observed_at or self._now(), "Histogram timestamp")
        bucket = self._bucket(store_id, model_version, captured_at)
        feature = bucket.histograms.setdefault(feature_name, {})
        existing = feature.get(cohort)
        if existing is not None and len(existing) != len(bins):
            raise MLMonitoringError("Histogram bins are incompatible with the prior aggregate.")
        feature[cohort] = tuple(
            left + right for left, right in zip(existing or (0,) * len(bins), bins, strict=True)
        )

    def diagnostic_report(self, *, store_id: UUID, model_version: str) -> MonitoringReport:
        """Return one tenant/model report.  It never exposes a tenant token or another store."""

        model_version = _require_model_version(model_version)
        self.purge_expired()
        bucket = self._buckets.get((self._tenant_token(store_id), model_version))
        if bucket is None:
            return _unavailable_report(model_version)
        return self._report(bucket, model_version)

    def aggregate_report(self, *, operator_id: str) -> MonitoringReport:
        """Return aggregate telemetry only to an explicitly authorized local operator."""

        if not isinstance(operator_id, str) or not operator_id.strip() or not self._aggregate_authorizer(operator_id):
            raise MLMonitoringError("Operator is not authorized for aggregate diagnostics.")
        self.purge_expired()
        buckets = tuple(self._buckets.values())
        if not buckets:
            return _unavailable_report("aggregate")
        combined = _combine_buckets(buckets, self.policy.max_latency_samples)
        return self._report(combined, "aggregate")

    def purge_expired(self, *, as_of: datetime | None = None) -> int:
        """Explicitly remove in-memory aggregate telemetry outside the approved retention period."""

        current = _utc_timestamp(as_of or self._now(), "Retention timestamp")
        cutoff = current - timedelta(days=self.policy.retention_days)
        expired = [key for key, bucket in self._buckets.items() if bucket.last_observed_at < cutoff]
        for key in expired:
            del self._buckets[key]
        return len(expired)

    def _bucket(self, store_id: UUID, model_version: str, observed_at: datetime) -> _MonitoringBucket:
        token = self._tenant_token(store_id)
        key = (token, model_version)
        existing = self._buckets.get(key)
        if existing is None:
            existing = _MonitoringBucket(first_observed_at=observed_at, last_observed_at=observed_at)
            self._buckets[key] = existing
        else:
            existing.last_observed_at = max(existing.last_observed_at, observed_at)
        return existing

    def _tenant_token(self, store_id: UUID) -> str:
        if not isinstance(store_id, UUID):
            raise MLMonitoringError("Store scope is invalid.")
        return hmac.new(
            self.policy.tenant_hmac_key,
            str(store_id).encode("ascii"),
            hashlib.sha256,
        ).hexdigest()

    def _report(self, bucket: _MonitoringBucket, model_version: str) -> MonitoringReport:
        request_count = bucket.request_count
        completeness = (
            bucket.completeness_total / request_count if request_count else None
        )
        drift = tuple(
            _drift_indicator(name, values, self.policy)
            for name, values in sorted(bucket.histograms.items())
        )
        delayed_error = _delayed_error_report(bucket, self.policy)
        review_codes: list[str] = []
        if request_count >= self.policy.minimum_request_count_for_rate_review:
            if bucket.failure_count / request_count >= self.policy.failure_rate_review_threshold:
                review_codes.append("review_failure_rate")
            if bucket.fallback_count / request_count >= self.policy.fallback_rate_review_threshold:
                review_codes.append("review_fallback_rate")
        if completeness is not None and completeness < self.policy.minimum_data_completeness:
            review_codes.append("review_data_completeness")
        p95 = _percentile(bucket.latency_samples, 0.95)
        if p95 is not None and p95 >= self.policy.latency_p95_review_ms:
            review_codes.append("review_latency_p95")
        for item in drift:
            if item.state == "review":
                review_codes.append("review_feature_drift")
                break
        if delayed_error.state == "available":
            review_codes.append("review_matured_error")
        return MonitoringReport(
            schema_version=MONITORING_SCHEMA_VERSION,
            available=True,
            model_version=model_version,
            request_count=request_count,
            eligibility_rate=_rate(bucket.eligible_count, request_count),
            failure_rate=_rate(bucket.failure_count, request_count),
            fallback_rate=_rate(bucket.fallback_count, request_count),
            data_completeness=completeness,
            p50_latency_ms=_percentile(bucket.latency_samples, 0.50),
            p95_latency_ms=p95,
            latency_sample_count=len(bucket.latency_samples),
            delayed_error=delayed_error,
            drift_indicators=drift,
            review_codes=tuple(sorted(set(review_codes))),
            limitations=(
                "aggregate_in_memory_research_telemetry_only",
                "no_raw_customer_text_identifiers_or_feature_values_retained",
                "review_codes_do_not_retrain_activate_or_contact_customers",
            ),
        )


def population_stability_index(
    baseline_bin_counts: Iterable[int], current_bin_counts: Iterable[int]
) -> DriftIndicator:
    """Calculate PSI from aggregate bins with an explicit zero-denominator state."""

    baseline = _validated_bins(baseline_bin_counts)
    current = _validated_bins(current_bin_counts)
    if len(baseline) != len(current):
        raise MLMonitoringError("PSI histogram bins must have the same length.")
    if sum(baseline) == 0 or sum(current) == 0:
        return DriftIndicator(
            feature_name="aggregate",
            population_stability_index=None,
            state="unavailable",
            warning_codes=("drift_unavailable_zero_denominator",),
        )
    smoothing = 1e-6
    baseline_total = float(sum(baseline)) + smoothing * len(baseline)
    current_total = float(sum(current)) + smoothing * len(current)
    value = sum(
        ((current_count + smoothing) / current_total - (baseline_count + smoothing) / baseline_total)
        * math.log(
            ((current_count + smoothing) / current_total)
            / ((baseline_count + smoothing) / baseline_total)
        )
        for baseline_count, current_count in zip(baseline, current, strict=True)
    )
    return DriftIndicator("aggregate", value, "stable", ())


def measure_recording_fixture_latency(
    *,
    ledger: MLMonitoringLedger,
    store_id: UUID,
    model_version: str,
    iterations: int = 100,
) -> float:
    """Measure local aggregate-recording latency for a documented, synthetic fixture."""

    if not isinstance(iterations, int) or iterations < 1 or iterations > 10_000:
        raise MLMonitoringError("Fixture iterations must be between 1 and 10000.")
    samples: list[float] = []
    for _ in range(iterations):
        started = time.perf_counter()
        ledger.record_inference(
            store_id=store_id,
            model_version=model_version,
            outcome="eligible",
            latency_ms=0.0,
            data_completeness=1.0,
        )
        samples.append((time.perf_counter() - started) * 1000)
    result = _percentile(samples, 0.95)
    assert result is not None
    return result


def _unavailable_report(model_version: str) -> MonitoringReport:
    return MonitoringReport(
        schema_version=MONITORING_SCHEMA_VERSION,
        available=False,
        model_version=model_version,
        request_count=0,
        eligibility_rate=None,
        failure_rate=None,
        fallback_rate=None,
        data_completeness=None,
        p50_latency_ms=None,
        p95_latency_ms=None,
        latency_sample_count=0,
        delayed_error=DelayedErrorMetrics(
            "pending", 0, 0, 0, 0, None, None, None, None, ("evaluation_pending_no_mature_labels",)
        ),
        drift_indicators=(),
        review_codes=(),
        limitations=("monitoring_metrics_unavailable",),
    )


def _combine_buckets(
    buckets: tuple[_MonitoringBucket, ...], max_latency_samples: int
) -> _MonitoringBucket:
    first = min(item.first_observed_at for item in buckets)
    last = max(item.last_observed_at for item in buckets)
    combined = _MonitoringBucket(first_observed_at=first, last_observed_at=last)
    for item in buckets:
        combined.request_count += item.request_count
        combined.eligible_count += item.eligible_count
        combined.failure_count += item.failure_count
        combined.fallback_count += item.fallback_count
        combined.completeness_total += item.completeness_total
        combined.latency_samples.extend(item.latency_samples)
        combined.mature_label_count += item.mature_label_count
        combined.pending_label_count += item.pending_label_count
        combined.missing_label_count += item.missing_label_count
        combined.late_label_count += item.late_label_count
        combined.absolute_error_total += item.absolute_error_total
        combined.squared_error_total += item.squared_error_total
        combined.signed_error_total += item.signed_error_total
        combined.absolute_actual_total += item.absolute_actual_total
    if len(combined.latency_samples) > max_latency_samples:
        combined.latency_samples = combined.latency_samples[-max_latency_samples:]
    return combined


def _drift_indicator(
    feature_name: str, cohorts: dict[str, tuple[int, ...]], policy: MonitoringPolicy
) -> DriftIndicator:
    baseline = cohorts.get("baseline")
    current = cohorts.get("current")
    if baseline is None or current is None:
        return DriftIndicator(feature_name, None, "pending", ("drift_pending_missing_cohort",))
    result = population_stability_index(baseline, current)
    if result.population_stability_index is None:
        return DriftIndicator(feature_name, None, result.state, result.warning_codes)
    value = result.population_stability_index
    if value >= policy.psi_review_threshold:
        return DriftIndicator(feature_name, value, "review", ("drift_review_population_stability",))
    if value >= policy.psi_warning_threshold:
        return DriftIndicator(feature_name, value, "warning", ("drift_warning_population_stability",))
    return DriftIndicator(feature_name, value, "stable", ())


def _delayed_error_report(bucket: _MonitoringBucket, policy: MonitoringPolicy) -> DelayedErrorMetrics:
    codes: list[str] = []
    if bucket.mature_label_count == 0:
        codes.append("evaluation_pending_no_mature_labels")
        state = "pending"
    elif bucket.mature_label_count < policy.minimum_mature_labels:
        codes.append("evaluation_preliminary_insufficient_mature_labels")
        state = "preliminary"
    else:
        state = "available"
    if bucket.pending_label_count:
        codes.append("evaluation_pending_future_labels")
    if bucket.missing_label_count:
        codes.append("evaluation_missing_mature_labels")
    if bucket.late_label_count:
        codes.append("evaluation_late_labels_recorded")
    if bucket.mature_label_count == 0:
        return DelayedErrorMetrics(
            state,
            0,
            bucket.pending_label_count,
            bucket.missing_label_count,
            bucket.late_label_count,
            None,
            None,
            None,
            None,
            tuple(codes),
        )
    if bucket.absolute_actual_total == 0:
        codes.append("wape_unavailable_zero_actual_total")
        wape = None
    else:
        wape = 100 * bucket.absolute_error_total / bucket.absolute_actual_total
    count = bucket.mature_label_count
    return DelayedErrorMetrics(
        state,
        count,
        bucket.pending_label_count,
        bucket.missing_label_count,
        bucket.late_label_count,
        bucket.absolute_error_total / count,
        math.sqrt(bucket.squared_error_total / count),
        bucket.signed_error_total / count,
        wape,
        tuple(codes),
    )


def _rate(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _percentile(values: Iterable[float], percentile: float) -> float | None:
    ordered = sorted(values)
    if not ordered:
        return None
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def _validated_bins(values: Iterable[int]) -> tuple[int, ...]:
    try:
        bins = tuple(values)
    except TypeError as error:
        raise MLMonitoringError("Histogram bins are invalid.") from error
    if not 2 <= len(bins) <= 64 or any(type(item) is not int or item < 0 for item in bins):
        raise MLMonitoringError("Histogram bins must be 2 to 64 nonnegative integers.")
    return bins


def _require_model_version(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise MLMonitoringError("Model version is invalid.")
    return value.strip()


def _finite_nonnegative(value: float | None, name: str) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(float(value)) or float(value) < 0:
        raise MLMonitoringError(f"{name} must be a finite nonnegative number.")
    return float(value)


def _proportion(value: float, name: str) -> float:
    numeric = _finite_nonnegative(value, name)
    if numeric > 1:
        raise MLMonitoringError(f"{name} must be between zero and one.")
    return numeric


def _utc_timestamp(value: datetime, name: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise MLMonitoringError(f"{name} must be timezone-aware.")
    return value.astimezone(timezone.utc)
