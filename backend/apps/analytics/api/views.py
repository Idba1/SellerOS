"""Store-scoped public analytics endpoints using deterministic service results."""
from decimal import Decimal, InvalidOperation
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import require_authorized_store
from ml_research.scenario import simulate

from .periods import ANALYTICS_PERIOD_QUERY_PARAMETERS, parse_aware_timestamp
from .serializers import serialize_product_performance, serialize_sales_summary


class ScenarioView(APIView):
    """Calculate a read-only fixed-volume what-if scenario for an authorized store."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        require_authorized_store(request.user)
        allowed = {
            "price_bdt",
            "unit_cost_bdt",
            "volume",
            "discount_bdt",
            "delivery_cost_bdt",
            "operating_expense_bdt",
        }
        unknown_fields = set(request.data) - allowed
        if unknown_fields:
            raise ValidationError(
                {field: ["This field is not allowed."] for field in unknown_fields}
            )
        try:
            required_fields = {"price_bdt", "unit_cost_bdt", "volume"}
            if not required_fields.issubset(request.data):
                raise InvalidOperation
            values = {
                field: Decimal(str(request.data.get(field, "0"))) for field in allowed
            }
            result = simulate(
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
        return Response(
            {
                **{field: f"{value:.2f}" for field, value in result.items()},
                "state": "hypothetical",
                "warning": (
                    "Fixed-volume arithmetic, not a demand forecast. "
                    "No business record was changed."
                ),
            }
        )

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
            "profit": {"net_revenue": f"{profit.net_revenue:.2f}", "estimated_operational_profit": None if profit.estimated_operational_profit is None else f"{profit.estimated_operational_profit:.2f}", "completeness_status": profit.completeness_status},
            "inventory": {
                "low_stock_count": stock_thresholds.low_stock_count,
                "configured_threshold_count": stock_thresholds.configured_threshold_count,
            },
        })
