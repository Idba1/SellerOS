"""Pure daily-demand eligibility, baseline, and chronological evaluation logic."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import sqrt
from statistics import mean
from uuid import UUID


POLICY_VERSION = "forecast-v1-daily"
HORIZON_DAYS = 7
MIN_COMPLETE_DAYS = 56
MIN_NONZERO_DAYS = 14
BASELINE_WINDOW_DAYS = 7


@dataclass(frozen=True)
class DailyDemandPoint:
    period_date: date
    units: int


@dataclass(frozen=True)
class DailyDemandSeries:
    store_id: UUID
    product_id: UUID
    start_date: date
    end_date: date
    points: tuple[DailyDemandPoint, ...]
    coverage_complete: bool
    duplicate_delivery_order_count: int
    return_affected_order_count: int


@dataclass(frozen=True)
class ForecastEligibility:
    eligible: bool
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class ForecastEvaluation:
    fold_count: int
    baseline_mae: float | None
    candidate_mae: float | None
    baseline_rmse: float | None
    candidate_rmse: float | None


@dataclass(frozen=True)
class ForecastResult:
    state: str
    policy_version: str
    horizon_days: int
    method: str | None
    estimates: tuple[float, ...]
    eligibility: ForecastEligibility
    evaluation: ForecastEvaluation | None
    limitations: tuple[str, ...]


def assess_eligibility(series: DailyDemandSeries) -> ForecastEligibility:
    reasons: list[str] = []
    if not series.coverage_complete:
        reasons.append("history_coverage_unknown")
    if series.duplicate_delivery_order_count:
        reasons.append("duplicate_delivery_evidence")
    if series.return_affected_order_count:
        reasons.append("return_treatment_not_supported")
    if len(series.points) < MIN_COMPLETE_DAYS:
        reasons.append("fewer_than_56_complete_days")
    if sum(point.units > 0 for point in series.points) < MIN_NONZERO_DAYS:
        reasons.append("fewer_than_14_nonzero_days")
    return ForecastEligibility(eligible=not reasons, reasons=tuple(reasons))


def trailing_seven_day_mean_forecast(history: list[int]) -> list[float]:
    """Return the existing trailing-seven-day mean, repeated for the approved horizon."""

    return [mean(history[-BASELINE_WINDOW_DAYS:])] * HORIZON_DAYS


def seasonal_naive_seven_day_forecast(history: list[int]) -> list[float]:
    """Repeat the preceding weekly pattern without reading any future actual values."""

    return [float(value) for value in history[-HORIZON_DAYS:]]


def evaluate_chronologically(series: DailyDemandSeries) -> ForecastEvaluation:
    """Evaluate only past-to-future folds; no shuffle or final-test tuning."""

    eligibility = assess_eligibility(series)
    if not eligibility.eligible or len(series.points) < MIN_COMPLETE_DAYS + HORIZON_DAYS:
        return ForecastEvaluation(0, None, None, None, None)
    baseline_errors: list[float] = []
    candidate_errors: list[float] = []
    for cutoff in range(MIN_COMPLETE_DAYS, len(series.points) - HORIZON_DAYS + 1, HORIZON_DAYS):
        train = [point.units for point in series.points[:cutoff]]
        actual = [point.units for point in series.points[cutoff : cutoff + HORIZON_DAYS]]
        baseline = trailing_seven_day_mean_forecast(train)[0]
        candidate = seasonal_naive_seven_day_forecast(train)
        baseline_errors.extend(abs(value - baseline) for value in actual)
        candidate_errors.extend(abs(value - prediction) for value, prediction in zip(actual, candidate))
    return ForecastEvaluation(
        fold_count=len(baseline_errors) // HORIZON_DAYS,
        baseline_mae=mean(baseline_errors),
        candidate_mae=mean(candidate_errors),
        baseline_rmse=sqrt(mean(error * error for error in baseline_errors)),
        candidate_rmse=sqrt(mean(error * error for error in candidate_errors)),
    )


def forecast_product_demand(series: DailyDemandSeries) -> ForecastResult:
    """Return an estimate only after the fixed, observable v1 gate passes."""

    eligibility = assess_eligibility(series)
    if not eligibility.eligible:
        return ForecastResult(
            state="insufficient_history",
            policy_version=POLICY_VERSION,
            horizon_days=HORIZON_DAYS,
            method=None,
            estimates=(),
            eligibility=eligibility,
            evaluation=None,
            limitations=eligibility.reasons,
        )
    evaluation = evaluate_chronologically(series)
    history = [point.units for point in series.points]
    baseline = trailing_seven_day_mean_forecast(history)[0]
    candidate = seasonal_naive_seven_day_forecast(history)
    use_candidate = (
        evaluation.fold_count > 0
        and evaluation.candidate_mae is not None
        and evaluation.baseline_mae is not None
        and evaluation.candidate_mae < evaluation.baseline_mae
    )
    return ForecastResult(
        state="available",
        policy_version=POLICY_VERSION,
        horizon_days=HORIZON_DAYS,
        method="seasonal_naive_7_day" if use_candidate else "trailing_7_day_mean",
        estimates=tuple(candidate if use_candidate else [baseline] * HORIZON_DAYS),
        eligibility=eligibility,
        evaluation=evaluation,
        limitations=("synthetic_or_authorized_history_only",),
    )
