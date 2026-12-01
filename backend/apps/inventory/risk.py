"""Safe serialization of human-review-only inventory coverage insights."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.forecast.api.views import build_store_product_series
from apps.forecast.core import forecast_product_demand
from ml_research.inventory_readiness import build_inventory_readiness_report
from ml_research.stockout_risk import project_stock_coverage


def build_inventory_risk_insight(*, store, stock_unit):
    """Return a read-only risk contract; no unavailable input is treated as zero."""

    as_of = timezone.now()
    report = build_inventory_readiness_report(store=store, as_of=as_of)
    snapshot = next(item for item in report.snapshots if item.stock_unit_id == str(stock_unit.pk))
    local_today = timezone.localdate(timezone=ZoneInfo(store.timezone))
    forecast_as_of_date = local_today - timedelta(days=1)
    forecast_as_of = datetime.combine(forecast_as_of_date, time.min, tzinfo=ZoneInfo(store.timezone))
    forecast = None
    forecast_warning = None
    try:
        series = build_store_product_series(store=store, product=stock_unit.product, as_of=forecast_as_of_date)
        candidate = forecast_product_demand(series) if series is not None else None
        if candidate is not None and candidate.state == "available":
            forecast = candidate
        else:
            forecast_warning = "forecast_unavailable"
    except Exception:
        forecast_warning = "forecast_service_unavailable"

    assessment = project_stock_coverage(
        snapshot=snapshot,
        forecast=forecast,
        forecast_as_of=forecast_as_of if forecast is not None else None,
        known_inbound=None,
        lead_time_days=None,
        now=as_of,
    )
    warnings = [*assessment.warnings, *report.blockers]
    if forecast_warning:
        warnings.append(forecast_warning)
    return {
        "stock_unit_id": str(stock_unit.pk),
        "as_of": as_of.isoformat(),
        "actual_stock": {
            "quantity_on_hand": stock_unit.quantity_on_hand,
            "reconstructed_available_stock": snapshot.available_stock,
            "availability_state": snapshot.availability_state,
        },
        "horizon_days": report.horizon_days,
        "estimated_demand_units": None if forecast is None else f"{sum(forecast.estimates):.2f}",
        "risk_type": assessment.risk_state,
        "risk_probability": None,
        "days_of_cover": assessment.days_of_cover,
        "projected_stockout_day": assessment.projected_stockout_day,
        "model_source": {
            "kind": "deterministic_baseline" if forecast is not None else "unavailable",
            "policy_version": None if forecast is None else forecast.policy_version,
            "live_model_state": "disabled_pending_eligible_tenant_data_and_acceptance_gate",
        },
        "uncertainty": "No probability, automated replenishment, inventory mutation, or supplier contact is performed.",
        "unavailable_reasons": sorted(set(warnings)),
    }
