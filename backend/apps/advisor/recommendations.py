"""Conservative seller-reviewable recommendations from verified metrics."""
from __future__ import annotations

from apps.advisor.context import AdvisorContext


def build_advisor_recommendations(context: AdvisorContext) -> list[dict]:
    recommendations: list[dict] = []
    if context.stock.low_stock_count:
        recommendations.append({
            "title": "Review low-stock products",
            "category": "Inventory",
            "priority": "high",
            "finding": f"{context.stock.low_stock_count} stock units are at or below configured thresholds.",
            "metrics": {"low_stock_count": context.stock.low_stock_count},
            "suggested_action": "Review availability and prioritize replenishment assessment for products with recent delivered sales.",
            "evidence_source": "/api/v1/analytics/dashboard/",
            "limitation": "No reorder quantity or supplier lead time is inferred.",
            "href": "/inventory",
        })
    if context.profit.estimated_operational_profit is None:
        recommendations.append({
            "title": "Complete cost records before using profit signals",
            "category": "Profit",
            "priority": "medium",
            "finding": "Estimated operational profit is incomplete because required cost evidence is missing.",
            "metrics": {"completeness_status": context.profit.completeness_status},
            "suggested_action": "Review product cost and seller delivery-cost fields for delivered orders.",
            "evidence_source": "/api/v1/profit/summary/",
            "limitation": "No profit amount or margin is asserted while costs are incomplete.",
            "href": "/profit",
        })
    elif context.profit.estimated_profit_margin_percent is not None and context.profit.estimated_profit_margin_percent < 10:
        recommendations.append({
            "title": "Review low estimated margin",
            "category": "Profit",
            "priority": "high",
            "finding": f"Estimated operational margin is {context.profit.estimated_profit_margin_percent:.2f}% for the selected period.",
            "metrics": {"estimated_margin_percent": f"{context.profit.estimated_profit_margin_percent:.2f}"},
            "suggested_action": "Review pricing, product costs and delivery costs before changing any seller policy.",
            "evidence_source": "/api/v1/profit/summary/",
            "limitation": "This is an estimate, not accounting profit or cash flow.",
            "href": "/profit",
        })
    if context.sales.delivered_order_count == 0:
        recommendations.append({
            "title": "No eligible delivered sales in this period",
            "category": "Sales",
            "priority": "low",
            "finding": "The selected period contains no delivered-event evidence.",
            "metrics": {"delivered_order_count": 0},
            "suggested_action": "Review the period and order lifecycle records before drawing a growth conclusion.",
            "evidence_source": "/api/v1/analytics/sales-summary/",
            "limitation": "Zero eligible events does not prove complete historical coverage.",
            "href": "/analytics",
        })
    return recommendations
