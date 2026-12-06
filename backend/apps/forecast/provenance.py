"""Server-controlled provenance checks for the synthetic forecast demonstration."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from apps.catalog.models import Product
from apps.orders.models import OrderStatusEvent, SalesOrder


def _store_has_verified_seed_window(*, store, as_of: date) -> bool:
    """Require the complete, server-defined seed evidence before zero-fill."""
    if not settings.TRUSTED_SYNTHETIC_DEMO_STORE_ID:
        return False
    if str(store.pk).lower() != settings.TRUSTED_SYNTHETIC_DEMO_STORE_ID:
        return False
    manifest = getattr(settings, "TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS", {})
    if len(manifest) != settings.TRUSTED_SYNTHETIC_SEED_PRODUCT_COUNT:
        return False
    products = dict(
        Product.objects.filter(store=store, sku__in=manifest)
        .values_list("sku", "pk")
    )
    if len(products) != settings.TRUSTED_SYNTHETIC_SEED_PRODUCT_COUNT or set(products) != set(manifest):
        return False
    if any(str(products.get(sku, "")).lower() != str(product_id).lower() for sku, product_id in manifest.items()):
        return False

    seed_prefix = "RUP-SYN-ORD-"
    references = set(
        SalesOrder.objects.filter(
            store=store,
            external_order_reference__startswith=seed_prefix,
        ).values_list("external_order_reference", flat=True)
    )
    expected_references = {f"{seed_prefix}{index:04d}" for index in range(1, settings.TRUSTED_SYNTHETIC_SEED_ORDER_COUNT + 1)}
    if references != expected_references:
        return False

    events = OrderStatusEvent.objects.filter(
        order__store_id=store.pk,
        order__external_order_reference__startswith=seed_prefix,
        to_status=SalesOrder.Status.DELIVERED,
    ).values_list("occurred_at", flat=True)
    zone = ZoneInfo(store.timezone)
    observed_days = {value.astimezone(zone).date() for value in events if isinstance(value, datetime)}
    expected_start = settings.TRUSTED_SYNTHETIC_HISTORY_START + timedelta(
        days=settings.TRUSTED_SYNTHETIC_SEED_DELIVERY_OFFSET_DAYS
    )
    if not observed_days or min(observed_days) != expected_start:
        return False
    # The requested cutoff must be covered by every observed local calendar
    # day.  We intentionally do not infer completeness from only first/last
    # events, and we allow the recent extension to use a same-day delivery
    # timestamp rather than pretending the original four-day seed offset
    # applied to every newly-created record.
    if as_of < expected_start:
        return False
    observed_through_cutoff = {
        day for day in observed_days if day <= as_of
    }
    expected_through_cutoff = {
        expected_start + timedelta(days=index)
        for index in range((as_of - expected_start).days + 1)
    }
    return expected_through_cutoff.issubset(observed_through_cutoff)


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
    # The protected UUID manifest is authoritative for the exact catalogue
    # identities.  Do not rely on a derived numeric SKU range: the reviewed
    # seed contains one historical SKU with a non-standard suffix, while the
    # UUID binding still prevents lookalike or edited products from qualifying.
    manifest = getattr(settings, "TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS", {})
    if product.store_id != store.pk or sku not in manifest:
        return False
    product_id = manifest.get(sku)
    if not product_id or str(product.pk).lower() != str(product_id).lower():
        return False
    if not settings.TRUSTED_SYNTHETIC_HISTORY_START <= as_of <= settings.TRUSTED_SYNTHETIC_HISTORY_END:
        return False
    if not _store_has_verified_seed_window(store=store, as_of=as_of):
        return False
    product_has_history = OrderStatusEvent.objects.filter(
        order__store_id=store.pk,
        order__external_order_reference__startswith="RUP-SYN-ORD-",
        order__items__product_id=product.pk,
        to_status=SalesOrder.Status.DELIVERED,
    ).exists()
    return product_has_history


def synthetic_provenance_reason(*, store, product, as_of: date) -> str | None:
    """Return a stable, user-safe reason when a synthetic claim cannot qualify."""
    if not settings.TRUSTED_SYNTHETIC_DEMO_STORE_ID or not getattr(
        settings, "TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS", {}
    ):
        return "trusted_provenance_unconfigured"
    if not settings.TRUSTED_SYNTHETIC_HISTORY_START <= as_of <= settings.TRUSTED_SYNTHETIC_HISTORY_END:
        return "outside_verified_history_window"
    if not is_trusted_synthetic_product(store=store, product=product, as_of=as_of):
        return "trusted_provenance_mismatch"
    return None


def synthetic_coverage_window() -> tuple[date, date]:
    return settings.TRUSTED_SYNTHETIC_HISTORY_START, settings.TRUSTED_SYNTHETIC_HISTORY_END
