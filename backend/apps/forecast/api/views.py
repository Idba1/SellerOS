"""Store-scoped seven-day forecast response with explicit unavailable states."""
from __future__ import annotations

from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.forecast.core import HORIZON_DAYS, forecast_product_demand
from apps.forecast.pipeline import build_daily_product_series
from apps.forecast.provenance import is_trusted_synthetic_product, synthetic_coverage_window, synthetic_provenance_reason
from apps.orders.models import OrderStatusEvent, SalesOrder
from core.api.query import validate_query_parameters
from core.permissions import require_authorized_store, scope_to_authorized_store


FORECAST_QUERY_PARAMETERS = {"as_of"}


def parse_as_of(value: str | None, store_timezone: str) -> date:
    if value is None or len(value) != 10:
        raise ValidationError({"as_of": ["Use an ISO YYYY-MM-DD date."]})
    try:
        as_of = date.fromisoformat(value)
    except ValueError as error:
        raise ValidationError({"as_of": ["Use an ISO YYYY-MM-DD date."]}) from error
    local_today = timezone.localdate(timezone=ZoneInfo(store_timezone))
    # A current partial local day could reveal later same-day events to a model.
    if as_of >= local_today:
        raise ValidationError({"as_of": ["Use a completed store-local day before today."]})
    return as_of


def build_store_product_series(*, store, product, as_of: date):
    """Build server-owned history metadata without inferring seller coverage.

    The only complete-history exception is the explicitly synthetic RUP-SYN
    hosted demonstration, whose seed manifest owns the full 600-day window.
    Real seller products remain unknown until an approved completeness source
    exists.
    """

    zone = ZoneInfo(store.timezone)
    created_on = product.created_at.astimezone(zone).date()
    is_synthetic_demo = is_trusted_synthetic_product(store=store, product=product, as_of=as_of)
    _, trusted_end = synthetic_coverage_window()
    if product.sku and product.sku.upper().startswith("RUP-SYN-P-") and (not is_synthetic_demo or as_of > trusted_end):
        # A lookalike or out-of-manifest request must remain an honest
        # unavailable state rather than claiming complete future coverage.
        return None
    if as_of < created_on:
        if not is_synthetic_demo:
            return None
        # A prior hosted seed could create the catalogue after its historical
        # orders. For the explicitly synthetic demo, anchor the series to its
        # first immutable delivered event; seller products remain unchanged.
        first_delivery = (
            OrderStatusEvent.objects.filter(
                order__store=store,
                order__items__product=product,
                to_status=SalesOrder.Status.DELIVERED,
            )
            .order_by("occurred_at", "id")
            .first()
        )
        if first_delivery is None:
            return None
        created_on = first_delivery.occurred_at.astimezone(zone).date()
        if as_of < created_on:
            return None
    return build_daily_product_series(
        store=store,
        product=product,
        start_date=created_on,
        end_date=as_of,
        coverage_complete=bool(
            is_synthetic_demo
        ),
    )


def serialize_product_forecast(*, product, as_of: date, series, unavailable_reason: str | None = None):
    history = {
        "start_date": None if series is None else series.start_date.isoformat(),
        "end_date": as_of.isoformat(),
        "coverage_state": "unknown" if series is None or not series.coverage_complete else "complete",
        "observed_day_count": 0 if series is None else len(series.points),
        "observations": [] if series is None else [{"date": point.period_date.isoformat(), "units": point.units} for point in series.points],
    }
    base = {
        "product_id": str(product.pk),
        "as_of": as_of.isoformat(),
        "horizon_days": HORIZON_DAYS,
        "observed_history": history,
        "interval": None,
        "model": {
            "policy_version": "forecast-v1-daily",
            "artifact_id": None,
            "model_version": None,
            "provenance": "server_prepared_history",
            "ml_artifact_state": "unavailable_synthetic_research_only",
        },
    }
    if series is None:
        reason = unavailable_reason or "history_before_product_record"
        return {
            **base,
            "result_state": "unavailable",
            "source": None,
            "eligibility": {"eligible": False, "reasons": [reason]},
            "estimates": [],
            "warnings": ["history_coverage_unknown", "no_calibrated_prediction_interval"],
        }
    result = forecast_product_demand(series)
    eligibility = {"eligible": result.eligibility.eligible, "reasons": list(result.eligibility.reasons)}
    if not result.eligibility.eligible:
        return {
            **base,
            "result_state": "unavailable",
            "source": None,
            "eligibility": eligibility,
            "estimates": [],
            "warnings": [*result.limitations, "no_calibrated_prediction_interval"],
            "evaluation": None,
        }
    if not settings.FORECAST_BASELINE_API_ENABLED:
        return {
            **base,
            "result_state": "unavailable",
            "source": None,
            "eligibility": eligibility,
            "estimates": [],
            "warnings": ["forecast_baseline_api_disabled", "no_calibrated_prediction_interval"],
            "evaluation": None,
        }
    return {
        **base,
        "result_state": "available",
        "source": {"kind": "deterministic_baseline", "method": result.method, "research_only": False},
        "eligibility": eligibility,
        "estimates": [
            {"horizon_day": index, "target_date": (as_of + timedelta(days=index)).isoformat(), "predicted_units": value}
            for index, value in enumerate(result.estimates, start=1)
        ],
        "warnings": [*result.limitations, "no_calibrated_prediction_interval"],
        "evaluation": None if result.evaluation is None else {
            "fold_count": result.evaluation.fold_count,
            "baseline_mae": result.evaluation.baseline_mae,
            "candidate_mae": result.evaluation.candidate_mae,
            "baseline_rmse": result.evaluation.baseline_rmse,
            "candidate_rmse": result.evaluation.candidate_rmse,
            "selected_method": result.method,
            "selected_mae": result.evaluation.candidate_mae if result.method == "seasonal_naive_7_day" else result.evaluation.baseline_mae,
            "selected_rmse": result.evaluation.candidate_rmse if result.method == "seasonal_naive_7_day" else result.evaluation.baseline_rmse,
        },
    }


class ProductForecastView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, product_id):
        validate_query_parameters(request.query_params, FORECAST_QUERY_PARAMETERS)
        store = require_authorized_store(request.user)
        product = get_object_or_404(scope_to_authorized_store(Product.objects.all(), request.user), pk=product_id)
        as_of = parse_as_of(request.query_params.get("as_of"), store.timezone)
        series = build_store_product_series(store=store, product=product, as_of=as_of)
        reason = None
        if series is None and (product.sku or "").upper().startswith("RUP-SYN-P-"):
            reason = synthetic_provenance_reason(store=store, product=product, as_of=as_of)
        return Response(serialize_product_forecast(product=product, as_of=as_of, series=series, unavailable_reason=reason))
