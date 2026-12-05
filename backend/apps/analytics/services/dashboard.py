"""Bounded, store-scoped dashboard visual aggregates.

The dashboard consumes these aggregates instead of loading raw orders into the
browser.  All sales values are derived from immutable delivered-event and item
snapshots; no synthetic values are generated here.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db.models import Count, Sum

from apps.catalog.models import Product
from apps.customers.models import Customer
from apps.expenses.models import Expense
from apps.inventory.models import StockUnit
from apps.orders.models import OrderStatusEvent, SalesOrder


ZERO = Decimal("0.00")
STATUS_ORDER = (
    SalesOrder.Status.PENDING,
    SalesOrder.Status.CONFIRMED,
    SalesOrder.Status.PROCESSING,
    SalesOrder.Status.SHIPPED,
    SalesOrder.Status.DELIVERED,
    SalesOrder.Status.CANCELLED,
    SalesOrder.Status.RETURNED,
    SalesOrder.Status.REFUNDED,
)


def summarize_dashboard_visuals(*, store, start_date: date, end_date: date) -> dict:
    """Return bounded daily and categorical aggregates for one local-date period."""

    store_tz = ZoneInfo(store.timezone)
    period_start = datetime.combine(start_date, time.min, tzinfo=store_tz)
    period_end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=store_tz)
    day_count = (end_date - start_date).days + 1
    daily = {
        start_date + timedelta(days=index): {
            "date": (start_date + timedelta(days=index)).isoformat(),
            "revenue": ZERO,
            "orders": 0,
            "units": 0,
        }
        for index in range(day_count)
    }
    product_totals: dict[object, dict[str, Decimal | int]] = defaultdict(
        lambda: {"units": 0, "revenue": ZERO}
    )
    delivered_events = list(
        OrderStatusEvent.objects.filter(
            order__store=store,
            to_status=SalesOrder.Status.DELIVERED,
            occurred_at__gte=period_start,
            occurred_at__lt=period_end,
        )
        .select_related("order")
        .prefetch_related("order__items")
        .order_by("occurred_at", "id")
    )
    for event in delivered_events:
        local_day = event.occurred_at.astimezone(store_tz).date()
        bucket = daily[local_day]
        bucket["orders"] += 1
        gross = ZERO
        units = 0
        for item in event.order.items.all():
            line_total = item.selling_price_snapshot * item.quantity
            gross += line_total
            units += item.quantity
            product_totals[item.product_id]["units"] += item.quantity
            product_totals[item.product_id]["revenue"] += line_total
        bucket["units"] += units
        bucket["revenue"] += gross - event.order.order_discount

    product_ids = list(product_totals)
    products = {
        product.pk: product
        for product in Product.objects.filter(store=store, pk__in=product_ids)
    }
    top_products = sorted(
        (
            {
                "product_id": str(product_id),
                "name": products[product_id].name if product_id in products else "Product",
                "category": products[product_id].category or "Uncategorised" if product_id in products else "Uncategorised",
                "delivered_units": int(values["units"]),
                "delivered_gross_sales": f"{(values['revenue']):.2f}",
            }
            for product_id, values in product_totals.items()
        ),
        key=lambda row: (row["delivered_units"], Decimal(row["delivered_gross_sales"])),
        reverse=True,
    )[:10]
    category_totals: dict[str, dict[str, Decimal | int]] = defaultdict(
        lambda: {"units": 0, "revenue": ZERO}
    )
    for product_id, values in product_totals.items():
        category = products[product_id].category if product_id in products else None
        bucket = category_totals[category or "Uncategorised"]
        bucket["units"] += int(values["units"])
        bucket["revenue"] += values["revenue"]

    status_counts = {
        status: 0 for status in STATUS_ORDER
    }
    for row in (
        SalesOrder.objects.filter(
            store=store,
            created_at__gte=period_start,
            created_at__lt=period_end,
        )
        .values("status")
        .annotate(count=Count("id"))
    ):
        if row["status"] in status_counts:
            status_counts[row["status"]] = row["count"]

    expense_rows = list(
        Expense.objects.filter(
            store=store,
            incurred_on__gte=start_date,
            incurred_on__lte=end_date,
        )
        .values("category")
        .annotate(amount=Sum("amount"))
        .order_by("category")
    )
    expense_total = sum((row["amount"] or ZERO for row in expense_rows), ZERO)
    expenses = [
        {
            "category": row["category"],
            "amount": f"{(row['amount'] or ZERO):.2f}",
            "share_percent": f"{((row['amount'] or ZERO) / expense_total * 100 if expense_total else ZERO):.2f}",
        }
        for row in expense_rows
    ]

    customer_ids = {event.order.customer_id for event in delivered_events if event.order.customer_id}
    # A customer is a first-time purchaser only when no eligible delivery
    # exists before the selected period.  Counting only in-period events
    # incorrectly labels returning customers who happened to buy once here.
    prior_customer_ids = set(
        OrderStatusEvent.objects.filter(
            order__store=store,
            to_status=SalesOrder.Status.DELIVERED,
            occurred_at__lt=period_start,
            order__customer_id__in=customer_ids,
        ).values_list("order__customer_id", flat=True)
    )
    customer_growth = {
        "new_customers": Customer.objects.filter(
            store=store, created_at__gte=period_start, created_at__lt=period_end
        ).count(),
        "first_time_purchasers": sum(1 for customer_id in customer_ids if customer_id not in prior_customer_ids),
        "repeat_purchasers": sum(1 for customer_id in customer_ids if customer_id in prior_customer_ids),
        "purchasing_customers": len(customer_ids),
    }

    health = {"healthy": 0, "low_stock": 0, "out_of_stock": 0, "unconfigured": 0}
    for stock in StockUnit.objects.filter(store=store).only("quantity_on_hand", "low_stock_threshold"):
        # Zero stock is the operationally stronger state even when the seller
        # has not configured a threshold; keep the categories mutually exclusive.
        if stock.quantity_on_hand == 0:
            health["out_of_stock"] += 1
        elif stock.low_stock_threshold is None:
            health["unconfigured"] += 1
        elif stock.quantity_on_hand <= stock.low_stock_threshold:
            health["low_stock"] += 1
        else:
            health["healthy"] += 1

    return {
        "daily_trend": [
            {**bucket, "revenue": f"{bucket['revenue']:.2f}"}
            for bucket in daily.values()
        ],
        "status_distribution": [
            {"status": status, "count": count}
            for status, count in status_counts.items()
        ],
        "top_products": top_products,
        "category_performance": [
            {
                "category": category,
                "delivered_units": int(values["units"]),
                "delivered_gross_sales": f"{values['revenue']:.2f}",
            }
            for category, values in sorted(category_totals.items())
        ],
        "expense_breakdown": expenses,
        "customer_growth": customer_growth,
        "inventory_health": health,
    }
