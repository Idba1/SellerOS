"""Store-scoped seven-day forecast response with explicit unavailable states."""
from __future__ import annotations

from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.forecast.core import HORIZON_DAYS, forecast_product_demand
from apps.forecast.pipeline import build_daily_product_series
from apps.forecast.provenance import (
    _store_has_verified_seed_window,
    is_trusted_synthetic_product,
    synthetic_coverage_window,
    synthetic_provenance_reason,
)
from apps.orders.models import OrderStatusEvent, SalesOrder
from core.api.query import validate_query_parameters
from core.api.pagination import StandardPagination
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


def build_store_product_series(*, store, product, as_of: date, trusted_synthetic: bool | None = None):
    """Build server-owned history metadata without inferring seller coverage.

    The only complete-history exception is the explicitly synthetic RUP-SYN
    hosted demonstration, whose seed manifest owns the full 600-day window.
    Real seller products remain unknown until an approved completeness source
    exists.
    """

    zone = ZoneInfo(store.timezone)
    created_on = product.created_at.astimezone(zone).date()
    is_synthetic_demo = (
        is_trusted_synthetic_product(store=store, product=product, as_of=as_of)
        if trusted_synthetic is None else trusted_synthetic
    )
    _, trusted_end = synthetic_coverage_window()
    if product.sku and product.sku.upper().startswith("RUP-SYN-P-") and (not is_synthetic_demo or as_of > trusted_end):
        # A lookalike or out-of-manifest request must remain an honest
        # unavailable state rather than claiming complete future coverage.
        return None
    if is_synthetic_demo:
        # The original local seed preserved immutable delivery history but
        # some catalogue rows were created with a later catalogue timestamp.
        # Anchor trusted synthetic history to the first verified delivery so
        # a late row timestamp cannot hide otherwise complete observations.
        first_delivery = (
            OrderStatusEvent.objects.filter(
                order__store=store,
                order__items__product=product,
                to_status=SalesOrder.Status.DELIVERED,
            )
            .order_by("occurred_at", "id")
            .first()
        )
        if first_delivery is not None:
            first_delivery_on = first_delivery.occurred_at.astimezone(zone).date()
            created_on = min(created_on, first_delivery_on)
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


CATALOGUE_QUERY_PARAMETERS = {
    "as_of", "search", "category", "is_active", "availability", "ordering", "page", "page_size",
}


def _catalogue_as_of(value: str | None, store_timezone: str) -> tuple[date, str]:
    """Choose the reviewed synthetic cutoff when no current complete source exists."""
    if value:
        return parse_as_of(value, store_timezone), "historical_demo"
    local_today = timezone.localdate(timezone=ZoneInfo(store_timezone))
    _, trusted_end = synthetic_coverage_window()
    cutoff = min(local_today - timedelta(days=1), trusted_end)
    return cutoff, "historical_demo" if cutoff == trusted_end and trusted_end < local_today else "current"


def _catalogue_row(*, store, product, as_of: date, trusted_synthetic: bool):
    series = build_store_product_series(
        store=store, product=product, as_of=as_of, trusted_synthetic=trusted_synthetic
    )
    reason = None
    if series is None and (product.sku or "").upper().startswith("RUP-SYN-P-"):
        reason = (
            "outside_verified_history_window"
            if not settings.TRUSTED_SYNTHETIC_HISTORY_START <= as_of <= settings.TRUSTED_SYNTHETIC_HISTORY_END
            else "trusted_provenance_mismatch"
        )
    forecast = serialize_product_forecast(
        product=product, as_of=as_of, series=series, unavailable_reason=reason
    )
    primary = next((image for image in product.images.all() if image.is_primary), None)
    stock = sum(unit.quantity_on_hand for unit in product.stock_units.all())
    estimates = forecast["estimates"]
    return {
        "product_id": forecast["product_id"],
        "name": product.name,
        "sku": product.sku,
        "category": product.category,
        "is_active": product.is_active,
        "selling_price": str(product.selling_price),
        "unit_cost": None if product.unit_cost is None else str(product.unit_cost),
        "image": None if primary is None else {
            "id": str(primary.pk), "mime_type": primary.mime_type,
            "alt_text": primary.alt_text, "is_primary": True,
        },
        "stock_on_hand": stock,
        "result_state": forecast["result_state"],
        "coverage_state": forecast["observed_history"]["coverage_state"],
        "observed_day_count": forecast["observed_history"]["observed_day_count"],
        "eligibility": forecast["eligibility"],
        "estimates": estimates,
        "seven_day_total": round(sum(row["predicted_units"] for row in estimates), 2),
        "average_daily_units": round(sum(row["predicted_units"] for row in estimates) / len(estimates), 2) if estimates else None,
        "method": None if forecast["source"] is None else forecast["source"]["method"],
        "warnings": forecast["warnings"],
    }


class CatalogueForecastOverviewView(APIView):
    """Store-scoped, paginated demand planning view for the complete catalogue."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, CATALOGUE_QUERY_PARAMETERS)
        store = require_authorized_store(request.user)
        as_of, mode = _catalogue_as_of(request.query_params.get("as_of"), store.timezone)
        products = Product.objects.filter(store=store).prefetch_related("images", "stock_units")
        search = request.query_params.get("search", "").strip()
        category = request.query_params.get("category", "").strip()
        if search:
            products = products.filter(Q(name__icontains=search) | Q(sku__icontains=search))
        if category:
            products = products.filter(category__iexact=category)
        if request.query_params.get("is_active") in {"true", "false"}:
            products = products.filter(is_active=request.query_params.get("is_active") == "true")
        ordering = request.query_params.get("ordering", "name")
        if ordering not in {"name", "-name", "sku", "-sku", "-created_at", "created_at"}:
            raise ValidationError({"ordering": ["Use name, sku, or created_at ordering."]})
        products = products.order_by(ordering)

        seed_window_ok = _store_has_verified_seed_window(store=store, as_of=as_of)
        manifest = getattr(settings, "TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS", {})
        history_product_ids = set(
            OrderStatusEvent.objects.filter(
                order__store=store,
                order__external_order_reference__startswith="RUP-SYN-ORD-",
                order__items__product_id__in=list(products.values_list("pk", flat=True)),
                to_status=SalesOrder.Status.DELIVERED,
            ).values_list("order__items__product_id", flat=True).distinct()
        )
        trusted_ids = {
            product.pk for product in products
            if seed_window_ok and product.sku and manifest.get(product.sku.upper()) == str(product.pk) and product.pk in history_product_ids
        }
        rows = [_catalogue_row(store=store, product=product, as_of=as_of, trusted_synthetic=product.pk in trusted_ids) for product in products]
        availability = request.query_params.get("availability")
        if availability not in {None, "available", "unavailable", "attention"}:
            raise ValidationError({"availability": ["Use available, unavailable, or attention."]})
        if availability == "available":
            rows = [row for row in rows if row["result_state"] == "available"]
        elif availability == "unavailable":
            rows = [row for row in rows if row["result_state"] == "unavailable"]
        elif availability == "attention":
            rows = [row for row in rows if row["stock_on_hand"] <= 0]

        total_rows = len(rows)
        summary = {
            "total_products": total_rows,
            "eligible_products": sum(row["eligibility"]["eligible"] for row in rows),
            "available_forecasts": sum(row["result_state"] == "available" for row in rows),
            "nonzero_forecasts": sum(row["seven_day_total"] > 0 for row in rows),
            "genuine_zero_forecasts": sum(row["result_state"] == "available" and row["seven_day_total"] == 0 for row in rows),
            "unavailable_forecasts": sum(row["result_state"] == "unavailable" for row in rows),
            "stock_attention_products": sum(row["stock_on_hand"] <= 0 for row in rows),
        }
        paginator = StandardPagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        return Response({
            "count": total_rows,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "results": page,
            "summary": summary,
            "as_of": as_of.isoformat(),
            "mode": mode,
            "horizon_days": HORIZON_DAYS,
            "forecast_window": {"start_date": (as_of + timedelta(days=1)).isoformat(), "end_date": (as_of + timedelta(days=HORIZON_DAYS)).isoformat()},
            "limitations": ["Forecasts are deterministic research planning estimates; no automated inventory action is taken.", "Unavailable products remain visible with their eligibility reason."],
        })
