"""Store-scoped public analytics endpoints using deterministic service results."""
from decimal import Decimal, InvalidOperation
from datetime import datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from core.permissions import require_authorized_store
from apps.forecast.api.views import (
    build_store_product_series,
    parse_as_of,
    serialize_product_forecast,
)
from apps.forecast.core import HORIZON_DAYS, POLICY_VERSION
from ml_research.scenario import simulate

from .periods import ANALYTICS_PERIOD_QUERY_PARAMETERS, parse_aware_timestamp
from .serializers import serialize_product_performance, serialize_sales_summary
from apps.analytics.services.dashboard import summarize_dashboard_visuals


SCENARIO_REQUIRED_FIELDS = {"price_bdt", "unit_cost_bdt", "volume"}
SCENARIO_FIELDS = {
    *SCENARIO_REQUIRED_FIELDS,
    "discount_bdt",
    "delivery_cost_bdt",
    "operating_expense_bdt",
}
SCENARIO_FORECAST_FIELDS = {
    "product_id",
    "as_of",
    "policy_version",
    "horizon_days",
}


def _serialize_scenario(result: dict[str, Decimal]) -> dict[str, str]:
    return {field: f"{value:.2f}" for field, value in result.items()}


def _validate_forecast_reference(*, reference, store):
    """Resolve only a fresh, eligible server-side forecast into an editable volume."""

    if not isinstance(reference, dict) or set(reference) != SCENARIO_FORECAST_FIELDS:
        raise ValidationError({"forecast_reference": ["Use the complete approved forecast reference."]})
    if reference["policy_version"] != POLICY_VERSION or reference["horizon_days"] != HORIZON_DAYS:
        raise ValidationError({"forecast_reference": ["Forecast version or horizon is not supported."]})
    try:
        product_id = UUID(str(reference["product_id"]))
    except (TypeError, ValueError, AttributeError) as error:
        raise ValidationError({"forecast_reference": ["Product ID must be a UUID."]}) from error

    product = get_object_or_404(Product.objects.filter(store=store), pk=product_id)
    as_of = parse_as_of(reference["as_of"], store.timezone)
    local_today = timezone.localdate(timezone=ZoneInfo(store.timezone))
    freshness_days = (local_today - as_of).days
    if freshness_days > HORIZON_DAYS:
        return None, ["forecast_reference_stale"]

    forecast = serialize_product_forecast(
        product=product,
        as_of=as_of,
        series=build_store_product_series(store=store, product=product, as_of=as_of),
    )
    if forecast["result_state"] != "available":
        return None, ["forecast_unavailable", *forecast["warnings"]]
    estimates = forecast["estimates"]
    if len(estimates) != HORIZON_DAYS or any(
        row["horizon_day"] != index or row["predicted_units"] < 0
        for index, row in enumerate(estimates, start=1)
    ):
        return None, ["forecast_response_invalid"]

    derived_volume = sum(Decimal(str(row["predicted_units"])) for row in estimates)
    if not derived_volume.is_finite():
        return None, ["forecast_response_invalid"]
    return {
        "product_id": str(product.pk),
        "as_of": forecast["as_of"],
        "policy_version": forecast["model"]["policy_version"],
        "horizon_days": forecast["horizon_days"],
        "source_method": forecast["source"]["method"],
        "freshness_days": freshness_days,
        "derived_volume": f"{derived_volume:.2f}",
    }, []


class ScenarioView(APIView):
    """Calculate a read-only fixed-volume what-if scenario for an authorized store."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        store = require_authorized_store(request.user)
        allowed = {*SCENARIO_FIELDS, "forecast_reference", "forecast_volume_override"}
        unknown_fields = set(request.data) - allowed
        if unknown_fields:
            raise ValidationError(
                {field: ["This field is not allowed."] for field in unknown_fields}
            )
        try:
            if not SCENARIO_REQUIRED_FIELDS.issubset(request.data):
                raise InvalidOperation
            values = {
                field: Decimal(str(request.data.get(field, "0"))) for field in SCENARIO_FIELDS
            }
            manual_result = simulate(
                values["price_bdt"],
                values["unit_cost_bdt"],
                values["volume"],
                values["discount_bdt"],
                values["delivery_cost_bdt"],
                values["operating_expense_bdt"],
            )
        except (InvalidOperation, ValueError) as error:
            raise ValidationError(
                {
                    "non_field_errors": [
                        "Use finite, nonnegative BDT values and a discount no greater than gross revenue."
                    ]
                }
            ) from error
        warning = "Fixed-volume arithmetic, not a demand forecast. No business record was changed."
        response = {
            **_serialize_scenario(manual_result),
            "state": "hypothetical",
            "input_mode": "manual",
            "forecast_assumption": None,
            "warnings": [warning],
            "warning": warning,
        }
        reference = request.data.get("forecast_reference")
        override = request.data.get("forecast_volume_override")
        if reference is None:
            if override is not None:
                raise ValidationError({"forecast_volume_override": ["Requires a forecast reference."]})
            return Response(response)

        assumption, fallback_warnings = _validate_forecast_reference(
            reference=reference,
            store=store,
        )
        if assumption is None:
            response.update(
                input_mode="manual_fallback",
                warnings=[warning, *fallback_warnings],
            )
            return Response(response)

        try:
            assumed_volume = (
                Decimal(str(override)) if override is not None else Decimal(assumption["derived_volume"])
            )
            forecast_result = simulate(
                values["price_bdt"],
                values["unit_cost_bdt"],
                assumed_volume,
                values["discount_bdt"],
                values["delivery_cost_bdt"],
                values["operating_expense_bdt"],
            )
        except (InvalidOperation, ValueError) as error:
            raise ValidationError({"forecast_volume_override": ["Use a finite, nonnegative volume."]}) from error

        assumption.update(
            assumed_volume=f"{assumed_volume:.2f}",
            override_applied=override is not None,
            editable=True,
        )
        response.update(
            **_serialize_scenario(forecast_result),
            input_mode="forecast_assisted",
            forecast_assumption=assumption,
            manual_baseline=_serialize_scenario(manual_result),
            comparison={
                field: f"{forecast_result[field] - manual_result[field]:.2f}"
                for field in forecast_result
            },
            warnings=[warning, "Forecast volume stays fixed when price or cost changes."],
        )
        return Response(response)

from apps.analytics.services.products import summarize_product_performance
from apps.analytics.services.sales import SalesAggregationError, summarize_base_delivered_sales
from apps.inventory.services import summarize_stock_thresholds
from apps.profit.services.period_profit import summarize_period_profit
from core.api.query import validate_query_parameters
from core.permissions import require_authorized_store

class SalesSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(
            request.query_params,
            ANALYTICS_PERIOD_QUERY_PARAMETERS,
        )
        store = require_authorized_store(request.user)
        period_start = parse_aware_timestamp(
            request.query_params.get("period_start"),
            "period_start",
        )
        period_end = parse_aware_timestamp(
            request.query_params.get("period_end"),
            "period_end",
        )
        try:
            summary = summarize_base_delivered_sales(
                store=store,
                period_start=period_start,
                period_end=period_end,
            )
        except SalesAggregationError as error:
            raise ValidationError({"non_field_errors": [str(error)]}) from error
        return Response(serialize_sales_summary(summary, store_timezone=store.timezone))


class ProductPerformanceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(
            request.query_params,
            ANALYTICS_PERIOD_QUERY_PARAMETERS,
        )
        store = require_authorized_store(request.user)
        period_start = parse_aware_timestamp(
            request.query_params.get("period_start"),
            "period_start",
        )
        period_end = parse_aware_timestamp(
            request.query_params.get("period_end"),
            "period_end",
        )
        try:
            summary = summarize_product_performance(
                store=store,
                period_start=period_start,
                period_end=period_end,
            )
        except SalesAggregationError as error:
            raise ValidationError({"non_field_errors": [str(error)]}) from error
        return Response(
            serialize_product_performance(summary, store_timezone=store.timezone)
        )


class DashboardSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, {"start_date", "end_date"})
        from apps.profit.api.periods import parse_profit_period

        start_date, end_date = parse_profit_period(
            start_value=request.query_params.get("start_date"),
            end_value=request.query_params.get("end_date"),
        )
        store = require_authorized_store(request.user)
        timezone = ZoneInfo(store.timezone)
        period_start = datetime.combine(start_date, time.min, tzinfo=timezone)
        period_end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone)
        try:
            sales = summarize_base_delivered_sales(store=store, period_start=period_start, period_end=period_end)
            products = summarize_product_performance(store=store, period_start=period_start, period_end=period_end)
            profit = summarize_period_profit(store=store, start_date=start_date, end_date=end_date)
        except SalesAggregationError as error:
            raise ValidationError({"non_field_errors": [str(error)]}) from error
        stock_thresholds = summarize_stock_thresholds(store=store)
        return Response({
            "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat(), "store_timezone": store.timezone},
            "sales": serialize_sales_summary(sales, store_timezone=store.timezone),
            "products": serialize_product_performance(products, store_timezone=store.timezone),
            "profit": {
                "gross_revenue_before_reversals": f"{sum((row.contribution.gross_revenue for row in profit.order_contributions if row.contribution.contribution_type.value == 'delivery'), Decimal('0.00')):.2f}",
                "net_revenue_before_reversals": f"{sum((row.contribution.net_revenue_contribution for row in profit.order_contributions if row.contribution.contribution_type.value == 'delivery'), Decimal('0.00')):.2f}",
                "net_revenue": f"{profit.net_revenue:.2f}",
                "estimated_operational_profit": None if profit.estimated_operational_profit is None else f"{profit.estimated_operational_profit:.2f}",
                "completeness_status": profit.completeness_status,
                "completeness": {
                    "missing_product_cost_order_count": len(profit.missing_product_cost_order_ids),
                    "missing_product_cost_item_count": len(profit.missing_product_cost_item_ids),
                    "missing_delivery_cost_order_count": len(profit.missing_delivery_cost_order_ids),
                    "affected_order_count": len(set(profit.missing_product_cost_order_ids) | set(profit.missing_delivery_cost_order_ids)),
                },
            },
            "inventory": {
                "low_stock_count": stock_thresholds.low_stock_count,
                "configured_threshold_count": stock_thresholds.configured_threshold_count,
            },
            "visuals": summarize_dashboard_visuals(
                store=store,
                start_date=start_date,
                end_date=end_date,
            ),
        })
