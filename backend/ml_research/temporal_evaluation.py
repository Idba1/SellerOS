"""Offline, deterministic temporal splits and experiment metadata for ML research."""
from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from statistics import fmean, pstdev
from typing import Iterable, Sequence


DEFAULT_RESEARCH_SEED = 20261129


class TemporalEvaluationError(ValueError):
    """Raised when an offline experiment would violate its temporal contract."""


@dataclass(frozen=True)
class TemporalEvaluationConfig:
    """Shared, bounded configuration for chronological research comparisons."""

    minimum_train_days: int = 56
    validation_window_days: int = 14
    final_holdout_days: int = 14
    label_horizon_days: int = 0
    rolling_origin_count: int = 3
    rolling_step_days: int = 7
    random_seed: int = DEFAULT_RESEARCH_SEED
    max_evaluation_points: int = 100_000

    def validate(self) -> None:
        _require_integer(self.minimum_train_days, "minimum_train_days", minimum=1, maximum=3_660)
        _require_integer(
            self.validation_window_days,
            "validation_window_days",
            minimum=1,
            maximum=366,
        )
        _require_integer(
            self.final_holdout_days,
            "final_holdout_days",
            minimum=1,
            maximum=366,
        )
        _require_integer(
            self.label_horizon_days,
            "label_horizon_days",
            minimum=0,
            maximum=366,
        )
        _require_integer(
            self.rolling_origin_count,
            "rolling_origin_count",
            minimum=1,
            maximum=12,
        )
        _require_integer(
            self.rolling_step_days,
            "rolling_step_days",
            minimum=1,
            maximum=366,
        )
        _require_integer(self.random_seed, "random_seed", minimum=0, maximum=2**63 - 1)
        _require_integer(
            self.max_evaluation_points,
            "max_evaluation_points",
            minimum=1,
            maximum=1_000_000,
        )

    @property
    def fingerprint(self) -> str:
        self.validate()
        return _sha256(asdict(self))


@dataclass(frozen=True)
class TemporalSplitManifest:
    """Date-only split manifest; it never contains raw seller or customer records."""

    dataset_fingerprint: str
    code_revision: str
    feature_schema_version: str
    config: TemporalEvaluationConfig
    train_dates: tuple[date, ...]
    validation_dates: tuple[date, ...]
    final_holdout_dates: tuple[date, ...]
    purged_dates: tuple[date, ...]

    def validate(self) -> None:
        self.config.validate()
        _require_sha256(self.dataset_fingerprint, "dataset_fingerprint")
        _require_nonempty_text(self.code_revision, "code_revision")
        _require_nonempty_text(self.feature_schema_version, "feature_schema_version")
        for values, name in (
            (self.train_dates, "train_dates"),
            (self.validation_dates, "validation_dates"),
            (self.final_holdout_dates, "final_holdout_dates"),
            (self.purged_dates, "purged_dates"),
        ):
            _validate_sorted_unique_dates(values, name)
        if len(self.train_dates) < self.config.minimum_train_days:
            raise TemporalEvaluationError("Training window does not meet the configured minimum.")
        if not self.validation_dates:
            raise TemporalEvaluationError("Validation window must contain at least one date.")
        if self.train_dates[-1] >= self.validation_dates[0]:
            raise TemporalEvaluationError("Training dates must precede validation dates.")
        if self.purged_dates and self.train_dates[-1] >= self.purged_dates[0]:
            raise TemporalEvaluationError("Purged dates must follow training dates.")
        if self.purged_dates and self.purged_dates[-1] >= self.validation_dates[0]:
            raise TemporalEvaluationError("Purged dates must precede validation dates.")
        if self.final_holdout_dates:
            if self.validation_dates[-1] >= self.final_holdout_dates[0]:
                raise TemporalEvaluationError("Final holdout dates must follow validation dates.")
        all_dates = (
            self.train_dates
            + self.validation_dates
            + self.final_holdout_dates
            + self.purged_dates
        )
        if len(all_dates) != len(set(all_dates)):
            raise TemporalEvaluationError("Temporal split windows must be disjoint.")

    @property
    def fingerprint(self) -> str:
        self.validate()
        return _sha256(self.to_dict())

    def to_dict(self) -> dict[str, object]:
        self.validate()
        return {
            "dataset_fingerprint": self.dataset_fingerprint,
            "code_revision": self.code_revision,
            "feature_schema_version": self.feature_schema_version,
            "config": asdict(self.config),
            "train_dates": [value.isoformat() for value in self.train_dates],
            "validation_dates": [value.isoformat() for value in self.validation_dates],
            "final_holdout_dates": [value.isoformat() for value in self.final_holdout_dates],
            "purged_dates": [value.isoformat() for value in self.purged_dates],
        }

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "TemporalSplitManifest":
        try:
            raw_config = payload["config"]
            if not isinstance(raw_config, dict):
                raise TypeError
            manifest = cls(
                dataset_fingerprint=_require_text_value(payload, "dataset_fingerprint"),
                code_revision=_require_text_value(payload, "code_revision"),
                feature_schema_version=_require_text_value(payload, "feature_schema_version"),
                config=TemporalEvaluationConfig(**raw_config),
                train_dates=_parse_dates(payload, "train_dates"),
                validation_dates=_parse_dates(payload, "validation_dates"),
                final_holdout_dates=_parse_dates(payload, "final_holdout_dates"),
                purged_dates=_parse_dates(payload, "purged_dates"),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise TemporalEvaluationError("Temporal split manifest is invalid.") from error
        manifest.validate()
        return manifest


@dataclass(frozen=True)
class RegressionMetrics:
    observation_count: int
    zero_actual_count: int
    mae: float | None
    rmse: float | None
    mape_percent: float | None
    smape_percent: float | None
    convention_codes: tuple[str, ...]


@dataclass(frozen=True)
class TrainStandardizer:
    """A train-fitted normalizer kept separate from raw temporal values."""

    train_count: int
    mean: float
    scale: float
    zero_variance: bool

    def transform(self, values: Iterable[float]) -> tuple[float, ...]:
        return tuple((_require_finite_number(value) - self.mean) / self.scale for value in values)


@dataclass(frozen=True)
class ExperimentMetadata:
    """Serializable evidence for one bounded offline experiment, not an artifact."""

    status: str
    manifest_fingerprint: str
    dataset_fingerprint: str
    code_revision: str
    feature_schema_version: str
    config_fingerprint: str
    random_seed: int
    runtime_seconds: float
    metrics: RegressionMetrics | None
    failure_reasons: tuple[str, ...]

    def validate(self) -> None:
        if self.status not in {"completed", "failed"}:
            raise TemporalEvaluationError("Experiment status must be completed or failed.")
        for value, name in (
            (self.manifest_fingerprint, "manifest_fingerprint"),
            (self.dataset_fingerprint, "dataset_fingerprint"),
            (self.config_fingerprint, "config_fingerprint"),
        ):
            _require_sha256(value, name)
        _require_nonempty_text(self.code_revision, "code_revision")
        _require_nonempty_text(self.feature_schema_version, "feature_schema_version")
        _require_integer(self.random_seed, "random_seed", minimum=0, maximum=2**63 - 1)
        if not math.isfinite(self.runtime_seconds) or self.runtime_seconds < 0:
            raise TemporalEvaluationError("Experiment runtime must be a non-negative finite number.")
        if self.status == "completed" and self.failure_reasons:
            raise TemporalEvaluationError("Completed experiments cannot contain failure reasons.")
        if self.status == "failed" and not self.failure_reasons:
            raise TemporalEvaluationError("Failed experiments must record a safe failure reason.")

    def to_dict(self) -> dict[str, object]:
        self.validate()
        return {
            "status": self.status,
            "manifest_fingerprint": self.manifest_fingerprint,
            "dataset_fingerprint": self.dataset_fingerprint,
            "code_revision": self.code_revision,
            "feature_schema_version": self.feature_schema_version,
            "config_fingerprint": self.config_fingerprint,
            "random_seed": self.random_seed,
            "runtime_seconds": self.runtime_seconds,
            "metrics": None if self.metrics is None else asdict(self.metrics),
            "failure_reasons": list(self.failure_reasons),
        }


def build_final_holdout_manifest(
    *,
    available_dates: Iterable[date],
    dataset_fingerprint: str,
    code_revision: str,
    feature_schema_version: str,
    config: TemporalEvaluationConfig,
) -> TemporalSplitManifest:
    """Split globally by date and purge train labels overlapping validation outcomes."""

    config.validate()
    dates = _normalize_available_dates(available_dates)
    holdout_end = dates[-1]
    holdout_start = holdout_end - timedelta(days=config.final_holdout_days - 1)
    validation_end = holdout_start - timedelta(days=1)
    return _build_manifest(
        available_dates=dates,
        dataset_fingerprint=dataset_fingerprint,
        code_revision=code_revision,
        feature_schema_version=feature_schema_version,
        config=config,
        validation_end=validation_end,
        holdout_start=holdout_start,
        holdout_end=holdout_end,
    )


def build_rolling_origin_manifests(
    *,
    available_dates: Iterable[date],
    dataset_fingerprint: str,
    code_revision: str,
    feature_schema_version: str,
    config: TemporalEvaluationConfig,
) -> tuple[TemporalSplitManifest, ...]:
    """Create bounded oldest-to-newest tuning folds before the final holdout window."""

    final_manifest = build_final_holdout_manifest(
        available_dates=available_dates,
        dataset_fingerprint=dataset_fingerprint,
        code_revision=code_revision,
        feature_schema_version=feature_schema_version,
        config=config,
    )
    dates = _normalize_available_dates(available_dates)
    latest_validation_end = final_manifest.validation_dates[-1]
    candidates: list[TemporalSplitManifest] = []
    for index in range(config.rolling_origin_count):
        validation_end = latest_validation_end - timedelta(days=index * config.rolling_step_days)
        try:
            candidates.append(
                _build_manifest(
                    available_dates=dates,
                    dataset_fingerprint=dataset_fingerprint,
                    code_revision=code_revision,
                    feature_schema_version=feature_schema_version,
                    config=config,
                    validation_end=validation_end,
                    holdout_start=None,
                    holdout_end=None,
                )
            )
        except TemporalEvaluationError:
            break
    if not candidates:
        raise TemporalEvaluationError("Not enough chronological history for a rolling-origin fold.")
    candidates.reverse()
    return tuple(candidates)


def fit_train_standardizer(train_values: Iterable[float]) -> TrainStandardizer:
    """Fit preprocessing from training values only; callers transform later windows separately."""

    values = tuple(_require_finite_number(value) for value in train_values)
    if not values:
        raise TemporalEvaluationError("Train-only preprocessing requires at least one value.")
    standard_deviation = pstdev(values)
    zero_variance = standard_deviation == 0
    return TrainStandardizer(
        train_count=len(values),
        mean=fmean(values),
        scale=1.0 if zero_variance else standard_deviation,
        zero_variance=zero_variance,
    )


def evaluate_regression_metrics(
    actual_values: Sequence[float], predicted_values: Sequence[float]
) -> RegressionMetrics:
    """Calculate explicit empty/zero-safe regression metrics without hidden exclusions."""

    actual = tuple(_require_finite_number(value) for value in actual_values)
    predicted = tuple(_require_finite_number(value) for value in predicted_values)
    if len(actual) != len(predicted):
        raise TemporalEvaluationError("Actual and predicted values must have equal length.")
    if not actual:
        return RegressionMetrics(0, 0, None, None, None, None, ("empty_evaluation",))
    errors = tuple(observed - estimate for observed, estimate in zip(actual, predicted))
    zero_actual_count = sum(value == 0 for value in actual)
    codes: list[str] = []
    nonzero_percentage_errors = [
        abs(error) / abs(observed)
        for observed, error in zip(actual, errors)
        if observed != 0
    ]
    if zero_actual_count:
        codes.append("mape_excludes_zero_actuals")
    if not nonzero_percentage_errors:
        codes.append("mape_undefined_all_actuals_zero")
        mape = None
    else:
        mape = 100 * fmean(nonzero_percentage_errors)
    smape_terms = []
    for observed, estimate in zip(actual, predicted):
        denominator = abs(observed) + abs(estimate)
        smape_terms.append(0.0 if denominator == 0 else 2 * abs(observed - estimate) / denominator)
    return RegressionMetrics(
        observation_count=len(actual),
        zero_actual_count=zero_actual_count,
        mae=fmean(abs(error) for error in errors),
        rmse=math.sqrt(fmean(error * error for error in errors)),
        mape_percent=mape,
        smape_percent=100 * fmean(smape_terms),
        convention_codes=tuple(codes),
    )


def deterministic_random(config: TemporalEvaluationConfig) -> random.Random:
    """Return a per-experiment RNG; no module-global random state is used."""

    config.validate()
    return random.Random(config.random_seed)


def estimate_evaluation_points(*, series_count: int, config: TemporalEvaluationConfig) -> int:
    """Fail before scheduling an evaluation larger than the approved local budget."""

    config.validate()
    _require_integer(series_count, "series_count", minimum=1, maximum=100_000)
    points = series_count * config.rolling_origin_count * config.validation_window_days
    if points > config.max_evaluation_points:
        raise TemporalEvaluationError("Requested evaluation exceeds the configured compute budget.")
    return points


def create_experiment_metadata(
    *,
    manifest: TemporalSplitManifest,
    status: str,
    runtime_seconds: float,
    metrics: RegressionMetrics | None = None,
    failure_reasons: Iterable[str] = (),
) -> ExperimentMetadata:
    """Capture reproducibility evidence in memory; callers choose an ignored local destination."""

    manifest.validate()
    reasons = tuple(failure_reasons)
    if any(not isinstance(reason, str) or not reason for reason in reasons):
        raise TemporalEvaluationError("Experiment failure reasons must be non-empty safe codes.")
    metadata = ExperimentMetadata(
        status=status,
        manifest_fingerprint=manifest.fingerprint,
        dataset_fingerprint=manifest.dataset_fingerprint,
        code_revision=manifest.code_revision,
        feature_schema_version=manifest.feature_schema_version,
        config_fingerprint=manifest.config.fingerprint,
        random_seed=manifest.config.random_seed,
        runtime_seconds=runtime_seconds,
        metrics=metrics,
        failure_reasons=reasons,
    )
    metadata.validate()
    return metadata


def _build_manifest(
    *,
    available_dates: tuple[date, ...],
    dataset_fingerprint: str,
    code_revision: str,
    feature_schema_version: str,
    config: TemporalEvaluationConfig,
    validation_end: date,
    holdout_start: date | None,
    holdout_end: date | None,
) -> TemporalSplitManifest:
    validation_start = validation_end - timedelta(days=config.validation_window_days - 1)
    train_end = validation_start - timedelta(days=config.label_horizon_days + 1)
    purge_start = train_end + timedelta(days=1)
    train_dates = tuple(value for value in available_dates if value <= train_end)
    validation_dates = tuple(
        value for value in available_dates if validation_start <= value <= validation_end
    )
    purged_dates = tuple(value for value in available_dates if purge_start <= value < validation_start)
    holdout_dates = (
        ()
        if holdout_start is None or holdout_end is None
        else tuple(value for value in available_dates if holdout_start <= value <= holdout_end)
    )
    if holdout_start is not None and not holdout_dates:
        raise TemporalEvaluationError("Final holdout window does not contain an available date.")
    manifest = TemporalSplitManifest(
        dataset_fingerprint=dataset_fingerprint,
        code_revision=code_revision,
        feature_schema_version=feature_schema_version,
        config=config,
        train_dates=train_dates,
        validation_dates=validation_dates,
        final_holdout_dates=holdout_dates,
        purged_dates=purged_dates,
    )
    manifest.validate()
    return manifest


def _normalize_available_dates(values: Iterable[date]) -> tuple[date, ...]:
    dates = tuple(values)
    if not dates:
        raise TemporalEvaluationError("Temporal evaluation requires at least one available date.")
    if any(not isinstance(value, date) or isinstance(value, datetime) for value in dates):
        raise TemporalEvaluationError("available_dates must contain date values.")
    if len(dates) != len(set(dates)):
        raise TemporalEvaluationError("Available dates must be unique for global date splitting.")
    return tuple(sorted(dates))


def _validate_sorted_unique_dates(values: tuple[date, ...], name: str) -> None:
    if any(not isinstance(value, date) or isinstance(value, datetime) for value in values):
        raise TemporalEvaluationError(f"{name} must contain date values.")
    if tuple(sorted(values)) != values or len(values) != len(set(values)):
        raise TemporalEvaluationError(f"{name} must be sorted and unique.")


def _require_finite_number(value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise TemporalEvaluationError("Metric and preprocessing values must be finite numbers.")
    return float(value)


def _require_integer(value: object, name: str, *, minimum: int, maximum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise TemporalEvaluationError(f"{name} must be an integer within its configured bounds.")


def _require_sha256(value: str, name: str) -> None:
    if not isinstance(value, str) or len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise TemporalEvaluationError(f"{name} must be a lowercase SHA-256 digest.")


def _require_nonempty_text(value: str, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise TemporalEvaluationError(f"{name} must be non-empty.")


def _require_text_value(payload: dict[str, object], name: str) -> str:
    value = payload[name]
    if not isinstance(value, str):
        raise TemporalEvaluationError("Temporal split manifest is invalid.")
    return value


def _parse_dates(payload: dict[str, object], name: str) -> tuple[date, ...]:
    values = payload[name]
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise TemporalEvaluationError("Temporal split manifest is invalid.")
    try:
        return tuple(date.fromisoformat(value) for value in values)
    except ValueError as error:
        raise TemporalEvaluationError("Temporal split manifest is invalid.") from error


def _sha256(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
