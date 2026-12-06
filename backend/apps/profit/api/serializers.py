"""Stable JSON representations for estimated-profit summaries and their basis."""
from decimal import Decimal

from apps.catalog.models import Product
from apps.orders.models import SalesOrder
from apps.profit.services.period_profit import PeriodProfitSummary


def serialize_period_profit(summary: PeriodProfitSummary, *, store_timezone: str):
    """Expose deterministic inputs and limitations without a certainty claim."""

    deliveries = [
        row.contribution
        for row in summary.order_contributions
        if row.contribution.contribution_type.value == "delivery"
    ]
    gross_before_reversals = sum(
        (row.gross_revenue for row in deliveries), Decimal("0.00")
    ).quantize(Decimal("0.01"))
    discounts_before_reversals = sum(
        (row.discount_total for row in deliveries), Decimal("0.00")
    ).quantize(Decimal("0.01"))
    units_before_reversals = sum(
        (item.quantity for row in deliveries for item in row.items), 0
    )
    missing_product_order_ids = set(summary.missing_product_cost_order_ids)
    missing_delivery_order_ids = set(summary.missing_delivery_cost_order_ids)
    affected_order_ids = tuple(dict.fromkeys(
        (*summary.missing_product_cost_order_ids,
         *summary.missing_delivery_cost_order_ids)
    ))
    order_rows = {
        row["id"]: row
        for row in SalesOrder.objects.filter(pk__in=affected_order_ids).values(
            "id", "external_order_reference"
        )
    }
    event_by_order = {}
    missing_items_by_order = {}
    missing_products = {}
    for event in summary.order_contributions:
        contribution = event.contribution
        if contribution.order_id not in affected_order_ids:
            continue
        event_by_order.setdefault(contribution.order_id, event.occurred_at)
        for item in contribution.items:
            if item.product_cost_contribution is None:
                missing_items_by_order.setdefault(contribution.order_id, set()).add(
                    item.order_item_id
                )
                missing_products.setdefault(item.product_id, set()).add(
                    item.order_item_id
                )
    product_rows = {
        row["id"]: row
        for row in Product.objects.filter(pk__in=missing_products).values(
            "id", "name", "sku"
        )
    }
    affected_orders = [
        {
            "order_id": str(order_id),
            "reference": order_rows.get(order_id, {}).get(
                "external_order_reference", ""
            ),
            "occurred_at": event_by_order.get(order_id).isoformat()
            if event_by_order.get(order_id)
            else None,
            "missing_product_cost_item_count": len(
                missing_items_by_order.get(order_id, set())
            ),
            "missing_delivery_cost": order_id in missing_delivery_order_ids,
        }
        for order_id in affected_order_ids
    ]
    affected_products = [
        {
            "product_id": str(product_id),
            "name": product_rows.get(product_id, {}).get("name", "Unknown product"),
            "sku": product_rows.get(product_id, {}).get("sku"),
            "missing_item_count": len(item_ids),
        }
        for product_id, item_ids in missing_products.items()
    ]

    return {
        "period": {
            "start_date": summary.start_date.isoformat(),
            "end_date": summary.end_date.isoformat(),
            "start": summary.period_start.isoformat(),
            "end_exclusive": summary.period_end.isoformat(),
            "store_timezone": store_timezone,
        },
        "totals": {
            "gross_revenue_before_reversals": _money(gross_before_reversals),
            "discounts_before_reversals": _money(discounts_before_reversals),
            "net_revenue_before_reversals": _money(
                gross_before_reversals - discounts_before_reversals
            ),
            "net_revenue": _money(summary.net_revenue),
            "product_cost": _money(summary.product_cost),
            "seller_delivery_cost": _money(summary.seller_delivery_cost),
            "recorded_operating_cost": _money(summary.recorded_operating_cost),
            "estimated_operational_profit": _money(
                summary.estimated_operational_profit
            ),
            "estimated_profit_margin_percent": _money(
                summary.estimated_profit_margin_percent
            ),
        },
        "activity": {
            "delivered_order_count": len(deliveries),
            "delivered_units": units_before_reversals,
            "contribution_event_count": len(summary.order_contributions),
        },
        "completeness": {
            "status": summary.completeness_status,
            "profit_available": summary.estimated_operational_profit is not None,
            "missing_product_cost_order_count": len(summary.missing_product_cost_order_ids),
            "missing_product_cost_item_count": len(summary.missing_product_cost_item_ids),
            "missing_delivery_cost_order_count": len(summary.missing_delivery_cost_order_ids),
            "affected_order_count": len(affected_order_ids),
            "affected_order_ids": [str(value) for value in affected_order_ids],
            "affected_orders": affected_orders,
            "affected_products": affected_products,
            "warnings": _warnings(summary),
        },
        "calculation_basis": {
            "formula": (
                "net revenue - product cost - seller delivery cost "
                "- recorded operating cost"
            ),
            "revenue": (
                "Immutable delivery order-line price snapshots less saved "
                "discount allocations."
            ),
            "product_cost": (
                "Immutable order-line unit-cost snapshots; missing snapshots "
                "suppress profit."
            ),
            "delivery_cost": (
                "Stored seller delivery cost once per delivery; full-order "
                "reversals do not reverse it."
            ),
            "return_refund": (
                "The first terminal RETURNED or REFUNDED event reverses "
                "full-order revenue and COGS once in that event's period."
            ),
            "operating_expenses": (
                "Same-store seller-entered expenses incurred in the selected "
                "dates, deducted once at store aggregate level."
            ),
            "rounding": (
                "BDT Decimal values are rounded to two places using ROUND_HALF_UP."
            ),
            "excluded_components": [
                "tax",
                "payment_gateway_fees",
                "customer_paid_shipping",
                "unrecorded_courier_settlements",
                "cash_collection",
                "inventory_shrinkage",
                "unrecorded_return_shipping",
            ],
        },
        "included_records": {
            "order_events": [
                {
                    "event_id": str(row.event_id),
                    "occurred_at": row.occurred_at.isoformat(),
                    "order_id": str(row.contribution.order_id),
                    "contribution_type": row.contribution.contribution_type.value,
                    "net_revenue_contribution": _money(
                        row.contribution.net_revenue_contribution
                    ),
                    "product_cost_contribution": _money(
                        row.contribution.product_cost_contribution
                    ),
                    "seller_delivery_cost_contribution": _money(
                        row.contribution.seller_delivery_cost_contribution
                    ),
                    "estimated_contribution_before_operating_expenses": _money(
                        row.contribution.estimated_contribution_before_operating_expenses
                    ),
                    "completeness_status": row.contribution.completeness_status,
                }
                for row in summary.order_contributions
            ],
            "expenses": [
                {
                    "expense_id": str(row.expense_id),
                    "incurred_on": row.incurred_on.isoformat(),
                    "amount": _money(row.amount),
                    "category": row.category,
                }
                for row in summary.expense_contributions
            ],
        },
    }


def _warnings(summary: PeriodProfitSummary) -> list[str]:
    warnings = [
        "Estimated operational profit is not a tax, cash-flow, or formal "
        "accounting statement."
    ]
    if summary.product_cost is None:
        warnings.append(
            f"{len(summary.missing_product_cost_order_ids)} included delivered order(s) "
            f"contain {len(summary.missing_product_cost_item_ids)} order item(s) without "
            "an immutable product-cost snapshot; profit and margin are unavailable."
        )
    if summary.seller_delivery_cost is None:
        warnings.append(
            f"{len(summary.missing_delivery_cost_order_ids)} included delivery order(s) "
            "have no seller delivery cost; profit and margin are unavailable."
        )
    return warnings


def _money(value: Decimal | None) -> str | None:
    return None if value is None else f"{value:.2f}"
