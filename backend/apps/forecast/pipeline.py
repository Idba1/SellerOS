"""Deterministic daily-demand preparation, evaluation, and safe forecast output."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from apps.accounts.models import Store
from apps.catalog.models import Product
from apps.forecast.core import (
    BASELINE_WINDOW_DAYS,
    HORIZON_DAYS,
    MIN_COMPLETE_DAYS,
    MIN_NONZERO_DAYS,
    POLICY_VERSION,
    DailyDemandPoint,
    DailyDemandSeries,
    ForecastEligibility,
    ForecastEvaluation,
    ForecastResult,
    assess_eligibility,
    evaluate_chronologically,
    forecast_product_demand,
)
from apps.orders.models import OrderStatusEvent, SalesOrder


def build_daily_product_series(
    *, store: Store, product: Product, start_date: date, end_date: date, coverage_complete: bool
) -> DailyDemandSeries:
    """Aggregate immutable delivery events by local day without future fields.

    ``coverage_complete`` is server-owned metadata. It must never be inferred
    from empty delivery rows; false prevents zero-filled history from being used
    for a forecast.
    """
    if product.store_id != store.pk:
        raise ValueError("Product does not belong to the selected store.")
    if end_date < start_date:
        raise ValueError("End date must not be before start date.")
    zone = ZoneInfo(store.timezone)
    start = datetime.combine(start_date, datetime.min.time(), tzinfo=zone)
    end = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=zone)
    events = list(
        OrderStatusEvent.objects.filter(
            order__store=store,
            to_status=SalesOrder.Status.DELIVERED,
            occurred_at__gte=start,
            occurred_at__lt=end,
            order__items__product=product,
        )
        .select_related("order")
        .prefetch_related("order__items")
        .order_by("occurred_at", "id")
    )
    event_counts: dict[UUID, int] = {}
    for event in events:
        event_counts[event.order_id] = event_counts.get(event.order_id, 0) + 1
    duplicates = {order_id for order_id, count in event_counts.items() if count > 1}
    units_by_day: dict[date, int] = {}
    return_affected_orders: set[UUID] = set()
    for event in events:
        if event.order_id in duplicates:
            continue
        if event.order.status in {SalesOrder.Status.RETURNED, SalesOrder.Status.REFUNDED}:
            return_affected_orders.add(event.order_id)
        local_day = event.occurred_at.astimezone(zone).date()
        units_by_day[local_day] = units_by_day.get(local_day, 0) + sum(
            item.quantity for item in event.order.items.all() if item.product_id == product.pk
        )
    points = []
    cursor = start_date
    while cursor <= end_date:
        points.append(DailyDemandPoint(cursor, units_by_day.get(cursor, 0)))
        cursor += timedelta(days=1)
    return DailyDemandSeries(
        store_id=store.pk,
        product_id=product.pk,
        start_date=start_date,
        end_date=end_date,
        points=tuple(points),
        coverage_complete=coverage_complete,
        duplicate_delivery_order_count=len(duplicates),
        return_affected_order_count=len(return_affected_orders),
    )
