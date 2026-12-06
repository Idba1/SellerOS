"""Read-only deterministic advisor summary for the authorized store."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Sum

from apps.advisor.context import AdvisorContextError, build_advisor_context
from apps.advisor.service import generate_deterministic_advisor_response
from apps.advisor.recommendations import build_advisor_recommendations
from apps.catalog.models import Product
from apps.expenses.models import Expense
from apps.inventory.models import StockUnit
from apps.analytics.services.sales import SalesAggregationError
from apps.profit.api.periods import parse_profit_period
from apps.profit.services.order_profit import OrderProfitCalculationError
from apps.profit.services.period_profit import PeriodProfitAggregationError
from core.api.query import validate_query_parameters


ADVISOR_QUERY_PARAMETERS = {"start_date", "end_date", "product_id"}


class AdvisorSummaryView(APIView):
    """Return reviewed deterministic templates; never invoke an LLM/provider."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, ADVISOR_QUERY_PARAMETERS)
        start_date, end_date = parse_profit_period(
            start_value=request.query_params.get("start_date"),
            end_value=request.query_params.get("end_date"),
        )
        product_id = _parse_optional_uuid(request.query_params.get("product_id"))
        try:
            context = build_advisor_context(
                request.user,
                start_date=start_date,
                end_date=end_date,
                product_id=product_id,
            )
        except AdvisorContextError as error:
            raise NotFound("Advisor evidence is unavailable.") from error
        except (
            SalesAggregationError,
            PeriodProfitAggregationError,
            OrderProfitCalculationError,
        ):
            return Response(_unavailable_payload(start_date, end_date))

        result = generate_deterministic_advisor_response(context)
        warnings = list(result.warnings)
        if product_id is not None and context.product is None:
            warnings.append("product_has_no_eligible_delivery_evidence")
        return Response(
            {
                "state": "grounded",
                "method": "deterministic_evidence_templates_v1",
                "provider_state": "disabled",
                "period": {
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                    "store_timezone": context.store_timezone,
                },
                "explanation": result.explanation,
                "evidence": [
                    {
                        "source_endpoint": item.source_endpoint,
                        "metric_fields": list(item.metric_fields),
                        "scope": item.scope,
                        "period_kind": item.period_kind,
                        "period_start": item.period_start,
                        "period_end": item.period_end,
                        "timezone": item.timezone,
                    }
                    for item in result.evidence
                ],
                "warnings": list(dict.fromkeys(warnings)),
                "limitations": [
                    "No LLM or external provider generated this summary.",
                    "Recommendations are deterministic seller-review prompts; no autonomous action or outreach is performed.",
                ],
                "recommendations": build_advisor_recommendations(context),
                **_insight_payload(request.user, context, start_date, end_date),
            }
        )


def _parse_optional_uuid(value: str | None) -> UUID | None:
    if value is None:
        return None
    try:
        return UUID(value)
    except (TypeError, ValueError, AttributeError) as error:
        raise ValidationError({"product_id": ["Use a UUID."]}) from error


def _unavailable_payload(start_date, end_date) -> dict:
    return {
        "state": "unavailable",
        "method": "deterministic_evidence_templates_v1",
        "provider_state": "disabled",
        "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "explanation": None,
        "evidence": [],
        "warnings": ["advisor_context_unavailable"],
        "limitations": [
            "No numeric advisor claim is returned when required deterministic evidence is unavailable.",
            "No LLM or external provider was called; no autonomous action or outreach is performed.",
        ],
    }


def _money(value):
    return None if value is None else format(Decimal(value), ".2f")


def _insight_payload(account, context, start_date, end_date):
    """Serialize additional seller-facing evidence without changing core arithmetic."""
    profit = context.profit
    metrics = {
        "revenue_bdt": _money(profit.net_revenue),
        "expenses_bdt": _money(profit.recorded_operating_cost),
        "estimated_profit_bdt": _money(profit.estimated_operational_profit),
        "margin_percent": _money(profit.estimated_profit_margin_percent),
        "delivered_orders": context.sales.delivered_order_count,
        "delivered_units": context.sales.delivered_units,
    }
    from core.permissions import require_authorized_store
    from apps.profit.services.period_profit import summarize_period_profit
    store = require_authorized_store(account)
    profit_detail = summarize_period_profit(store=store, start_date=start_date, end_date=end_date)
    products = list(
        context_product_rows(store=store, start_date=start_date, end_date=end_date)
    )
    expense_categories = [
        {"category": row["category"], "amount_bdt": _money(row["amount"])}
        for row in Expense.objects.filter(store=store, incurred_on__range=(start_date, end_date))
        .values("category").annotate(amount=Sum("amount")).order_by("-amount", "category")
    ]
    inventory = list(
        StockUnit.objects.filter(store=store, low_stock_threshold__isnull=False, quantity_on_hand__lte=0)
        .select_related("product").values("product__name", "quantity_on_hand")[:8]
    )
    comparison = _period_comparison(store, start_date, end_date, profit)
    explanation = _executive_summary(context, comparison)
    return {
        "executive_summary": explanation,
        "metrics": metrics,
        "comparison": comparison,
        "charts": _chart_series(profit_detail),
        "expense_categories": expense_categories,
        "product_findings": products,
        "inventory_findings": [
            {"product_name": row["product__name"], "quantity_on_hand": row["quantity_on_hand"]}
            for row in inventory
        ],
        "diagnostics": {
            "methodology": "Delivered order snapshots plus recorded operating expenses; no causal inference.",
            "coverage": profit.completeness_status,
            "return_accounting": context.sales.return_adjustment_status,
            "provider": "deterministic_evidence_templates_v1",
            "missing_product_cost_order_count": profit.missing_product_cost_order_count,
            "missing_product_cost_item_count": profit.missing_product_cost_item_count,
            "missing_delivery_cost_order_count": profit.missing_delivery_cost_order_count,
        },
    }


def context_product_rows(*, store, start_date, end_date):
    from apps.analytics.services.products import summarize_product_performance
    from apps.profit.services.period_profit import summarize_period_profit
    summary = summarize_period_profit(store=store, start_date=start_date, end_date=end_date)
    performance = summarize_product_performance(store=store, period_start=summary.period_start, period_end=summary.period_end)
    names = dict(Product.objects.filter(store=store, pk__in=[row.product_id for row in performance.products]).values_list("pk", "name"))
    return [
        {"product_id": str(row.product_id), "product_name": names.get(row.product_id, "Product"), "units": row.delivered_units, "gross_sales_bdt": _money(row.delivered_gross_sales)}
        for row in sorted(performance.products, key=lambda row: row.delivered_gross_sales, reverse=True)[:8]
    ]


def _period_comparison(store, start_date, end_date, current):
    duration = (end_date - start_date).days + 1
    previous_end = start_date - timedelta(days=1)
    previous_start = previous_end - timedelta(days=duration - 1)
    try:
        from apps.profit.services.period_profit import summarize_period_profit
        previous = summarize_period_profit(store=store, start_date=previous_start, end_date=previous_end)
    except Exception:
        return {"available": False, "previous_start_date": previous_start.isoformat(), "previous_end_date": previous_end.isoformat()}
    def delta(now, before):
        return _money(None if now is None or before is None else now - before)
    return {
        "available": True,
        "previous_start_date": previous_start.isoformat(),
        "previous_end_date": previous_end.isoformat(),
        "revenue_delta_bdt": delta(current.net_revenue, previous.net_revenue),
        "expense_delta_bdt": delta(current.recorded_operating_cost, previous.recorded_operating_cost),
        "profit_delta_bdt": delta(current.estimated_operational_profit, previous.estimated_operational_profit),
    }


def _chart_series(profit):
    buckets = defaultdict(lambda: {"revenue": Decimal("0"), "expenses": Decimal("0")})
    for row in profit.order_contributions:
        key = row.occurred_at.date().isoformat()
        buckets[key]["revenue"] += row.contribution.net_revenue_contribution
    for row in profit.expense_contributions:
        key = row.incurred_on.isoformat()
        buckets[key]["expenses"] += row.amount
    rows = []
    for key in sorted(buckets):
        revenue = buckets[key]["revenue"]
        expenses = buckets[key]["expenses"]
        rows.append({"date": key, "revenue_bdt": _money(revenue), "expenses_bdt": _money(expenses), "estimated_profit_bdt": _money(revenue - expenses)})
    return rows


def _executive_summary(context, comparison):
    revenue = _money(context.profit.net_revenue) or "unavailable"
    profit = _money(context.profit.estimated_operational_profit) or "unavailable"
    expenses = _money(context.profit.recorded_operating_cost) or "unavailable"
    text = f"Delivered net sales were BDT {revenue} from {context.sales.delivered_order_count} orders. Estimated operational profit was BDT {profit} after BDT {expenses} in recorded operating expenses."
    if comparison.get("available") and comparison.get("profit_delta_bdt") is not None:
        text += f" Compared with the previous equal-length period, estimated profit changed by BDT {comparison['profit_delta_bdt']}; the evidence shows metric differences but does not establish causation."
    return text
