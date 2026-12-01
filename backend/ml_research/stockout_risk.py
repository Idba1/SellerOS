"""Deterministic inventory-coverage assessment with no invented probability.

SML-26 established that the production schema has no mature supervised stockout
labels.  This module therefore performs only transparent arithmetic when every
input is independently known; it never trains or exposes a classifier.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from apps.forecast.core import ForecastResult, HORIZON_DAYS, POLICY_VERSION
from ml_research.inventory_readiness import InventoryReadinessReport, InventoryResearchSnapshot


@dataclass(frozen=True)
class KnownInboundSupply:
    arrival_day: int
    quantity: Decimal


@dataclass(frozen=True)
class DeterministicStockoutAssessment:
    state: str
    days_of_cover: int | None
    projected_stockout_day: int | None
    projected_ending_stock: Decimal | None
    risk_state: str
    probability: None
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class StockoutTrainingDecision:
    accepted_method: str
    supervised_training_eligible: bool
    reason_codes: tuple[str, ...]


def assess_training_eligibility(report: InventoryReadinessReport) -> StockoutTrainingDecision:
    """Refuse ML training unless the read-only adapter has mature event labels."""

    if report.supervised_training_possible and report.valid_stockout_label_count > 0:
        return StockoutTrainingDecision("supervised_evaluation_required", True, ())
    return StockoutTrainingDecision(
        "deterministic_only",
        False,
        ("no_mature_stockout_labels", *report.blockers),
    )


def project_stock_coverage(
    *,
    snapshot: InventoryResearchSnapshot,
    forecast: ForecastResult | None,
    forecast_as_of: datetime | None,
    known_inbound: tuple[KnownInboundSupply, ...] | None,
    lead_time_days: int | None,
    now: datetime,
) -> DeterministicStockoutAssessment:
    """Calculate days of cover, not a stockout probability or reorder decision."""

    warnings = list(_input_warnings(snapshot, forecast, forecast_as_of, known_inbound, now))
    if warnings:
        return _unavailable(*warnings)
    assert forecast is not None
    assert known_inbound is not None
    if lead_time_days is not None and (isinstance(lead_time_days, bool) or lead_time_days < 0):
        return _unavailable("lead_time_invalid")

    inbound_by_day: dict[int, Decimal] = {}
    for supply in known_inbound:
        if not 1 <= supply.arrival_day <= HORIZON_DAYS or not supply.quantity.is_finite() or supply.quantity < 0:
            return _unavailable("known_inbound_invalid")
        inbound_by_day[supply.arrival_day] = inbound_by_day.get(supply.arrival_day, Decimal("0")) + supply.quantity

    remaining = Decimal(snapshot.available_stock)
    projected_stockout_day: int | None = None
    days_of_cover = HORIZON_DAYS
    for day, estimate in enumerate(forecast.estimates, start=1):
        demand = Decimal(str(estimate))
        if not demand.is_finite() or demand < 0:
            return _unavailable("forecast_estimate_invalid")
        remaining += inbound_by_day.get(day, Decimal("0"))
        remaining -= demand
        if projected_stockout_day is None and remaining <= 0:
            projected_stockout_day = day
            days_of_cover = day - 1

    if lead_time_days is None:
        risk_state = "lead_time_unknown"
        risk_warning = "supplier_lead_time_missing"
    elif projected_stockout_day is not None and projected_stockout_day <= lead_time_days:
        risk_state = "stockout_within_known_lead_time"
        risk_warning = "deterministic_coverage_not_probability"
    else:
        risk_state = "coverage_exceeds_known_lead_time"
        risk_warning = "deterministic_coverage_not_probability"
    return DeterministicStockoutAssessment(
        state="available",
        days_of_cover=days_of_cover,
        projected_stockout_day=projected_stockout_day,
        projected_ending_stock=remaining.quantize(Decimal("0.01")),
        risk_state=risk_state,
        probability=None,
        warnings=("stockout_censored_sales_unknown", risk_warning),
    )


def _input_warnings(snapshot, forecast, forecast_as_of, known_inbound, now) -> tuple[str, ...]:
    if snapshot.available_stock is None:
        return ("as_of_stock_unknown",)
    if forecast is None:
        return ("forecast_unavailable",)
    if forecast.state != "available" or forecast.policy_version != POLICY_VERSION or forecast.horizon_days != HORIZON_DAYS:
        return ("forecast_ineligible",)
    if len(forecast.estimates) != HORIZON_DAYS:
        return ("forecast_incomplete",)
    if forecast_as_of is None or forecast_as_of.tzinfo is None or forecast_as_of > now:
        return ("forecast_as_of_invalid",)
    if (now - forecast_as_of).days > HORIZON_DAYS:
        return ("forecast_stale",)
    if known_inbound is None:
        return ("known_inbound_stock_missing",)
    return ()


def _unavailable(*warnings: str) -> DeterministicStockoutAssessment:
    return DeterministicStockoutAssessment(
        state="unavailable",
        days_of_cover=None,
        projected_stockout_day=None,
        projected_ending_stock=None,
        risk_state="unavailable",
        probability=None,
        warnings=warnings,
    )
