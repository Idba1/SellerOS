"""Server-controlled provenance checks for the synthetic forecast demonstration."""
from __future__ import annotations

from datetime import date

from django.conf import settings


def is_trusted_synthetic_product(*, store, product, as_of: date) -> bool:
    """Return whether this exact configured demo identity may claim coverage.

    Store names and product SKUs are seller-editable fields, so neither is
    accepted alone.  The exception is bound to the server-configured owner,
    store/namespace and a fixed, reviewed historical date window.
    """

    owner_email = getattr(getattr(store, "owner", None), "email", "").strip().lower()
    sku = (product.sku or "").strip().upper()
    if owner_email != settings.TRUSTED_SYNTHETIC_DEMO_OWNER_EMAIL:
        return False
    if store.name != settings.TRUSTED_SYNTHETIC_DEMO_STORE_NAME:
        return False
    if product.store_id != store.pk or not sku.startswith(settings.TRUSTED_SYNTHETIC_DEMO_PRODUCT_PREFIX.upper()):
        return False
    return settings.TRUSTED_SYNTHETIC_HISTORY_START <= as_of <= settings.TRUSTED_SYNTHETIC_HISTORY_END


def synthetic_coverage_window() -> tuple[date, date]:
    return settings.TRUSTED_SYNTHETIC_HISTORY_START, settings.TRUSTED_SYNTHETIC_HISTORY_END
