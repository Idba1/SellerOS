"""Server-controlled provenance checks for the synthetic forecast demonstration."""
from __future__ import annotations

from datetime import date, timedelta

from django.conf import settings
from apps.orders.models import OrderStatusEvent, SalesOrder


def _store_has_verified_seed_window(*, store, as_of: date) -> bool:
    """Require immutable delivered-event boundaries before trusting zero-fill."""
    if not settings.TRUSTED_SYNTHETIC_DEMO_STORE_ID:
        return False
    if str(store.pk).lower() != settings.TRUSTED_SYNTHETIC_DEMO_STORE_ID:
        return False
    events = OrderStatusEvent.objects.filter(
        order__store_id=store.pk,
        to_status=SalesOrder.Status.DELIVERED,
    )
    first = events.order_by("occurred_at", "id").values_list("occurred_at", flat=True).first()
    last = events.order_by("-occurred_at", "-id").values_list("occurred_at", flat=True).first()
    if first is None or last is None:
        return False
    # The reviewed seed covers the complete configured period.  A small
    # boundary tolerance accommodates the first order's delivery offset while
    # still rejecting a newly created or partially populated demo store.
    from zoneinfo import ZoneInfo
    zone = ZoneInfo(store.timezone)
    first_day = first.astimezone(zone).date()
    last_day = last.astimezone(zone).date()
    return (
        first_day <= settings.TRUSTED_SYNTHETIC_HISTORY_START + timedelta(days=7)
        and last_day >= as_of
    )


def is_trusted_synthetic_product(*, store, product, as_of: date) -> bool:
    """Return whether this exact configured demo identity may claim coverage.

    Store names and product SKUs are seller-editable fields, so neither is
    accepted alone.  The exception is bound to the protected store UUID, the
    fixed reviewed product manifest, and immutable delivered-event evidence.
    """

    owner_email = getattr(getattr(store, "owner", None), "email", "").strip().lower()
    sku = (product.sku or "").strip().upper()
    if settings.TRUSTED_SYNTHETIC_DEMO_OWNER_EMAIL and owner_email != settings.TRUSTED_SYNTHETIC_DEMO_OWNER_EMAIL:
        return False
    if product.store_id != store.pk or sku not in settings.TRUSTED_SYNTHETIC_DEMO_PRODUCT_SKUS:
        return False
    if not settings.TRUSTED_SYNTHETIC_HISTORY_START <= as_of <= settings.TRUSTED_SYNTHETIC_HISTORY_END:
        return False
    if not _store_has_verified_seed_window(store=store, as_of=as_of):
        return False
    product_has_history = OrderStatusEvent.objects.filter(
        order__store_id=store.pk,
        order__items__product_id=product.pk,
        to_status=SalesOrder.Status.DELIVERED,
    ).exists()
    return product_has_history


def synthetic_coverage_window() -> tuple[date, date]:
    return settings.TRUSTED_SYNTHETIC_HISTORY_START, settings.TRUSTED_SYNTHETIC_HISTORY_END
