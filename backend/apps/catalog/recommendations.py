"""Read-only, store-scoped product suggestion candidates."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.db.models import Count, Max, Sum
from django.db.models.functions import Lower

from apps.accounts.models import Store
from apps.inventory.models import StockUnit
from apps.orders.models import OrderItem, SalesOrder


BASELINE_METHOD = "delivered_product_popularity_baseline_v1"
EVIDENCE_TYPE = "store_delivered_order_items"


@dataclass(frozen=True)
class ProductSuggestion:
    """One active, in-stock product ranked from store-delivered evidence."""

    product_id: object
    product_name: str
    category: str | None
    rank: int
    delivered_units: int
    delivered_order_count: int

    def as_dict(self) -> dict[str, object]:
        return {
            "product_id": str(self.product_id),
            "product_name": self.product_name,
            "category": self.category,
            "rank": self.rank,
            "delivered_units": self.delivered_units,
            "delivered_order_count": self.delivered_order_count,
            "availability": "in_stock",
        }


@dataclass(frozen=True)
class ProductSuggestionsResult:
    """Stable payload for seller-review-only suggestions."""

    state: str
    evidence_as_of: datetime | None
    suggestions: tuple[ProductSuggestion, ...]
    unavailable_reason: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "result_state": self.state,
            "method": BASELINE_METHOD,
            "model_state": "no_qualified_in_domain_artifact",
            "evidence_type": EVIDENCE_TYPE,
            "evidence_as_of": self.evidence_as_of.isoformat() if self.evidence_as_of else None,
            "suggestions": [suggestion.as_dict() for suggestion in self.suggestions],
            "limitations": [
                "Rank is a delivered-product popularity fallback, not a purchase-intent prediction.",
                "Only active catalogue products with positive recorded stock are shown.",
                "Suggestions are for seller review only and do not modify carts, messages, prices, or discounts.",
            ],
            "unavailable_reason": self.unavailable_reason,
        }


def build_product_suggestions(*, store: Store, limit: int = 5) -> ProductSuggestionsResult:
    """Rank current candidates for one server-authorized store without writes."""

    if not isinstance(store, Store):
        raise ValueError("A server-resolved Store is required.")
    if not isinstance(limit, int) or not 1 <= limit <= 20:
        raise ValueError("limit must be an integer from 1 through 20.")

    delivered_lines = OrderItem.objects.filter(
        order__store=store,
        order__status=SalesOrder.Status.DELIVERED,
    )
    evidence_as_of = delivered_lines.aggregate(value=Max("order__delivered_at"))["value"]
    if evidence_as_of is None:
        return ProductSuggestionsResult(
            state="unavailable",
            evidence_as_of=None,
            suggestions=(),
            unavailable_reason="no_eligible_delivered_order_evidence",
        )

    in_stock_product_ids = StockUnit.objects.filter(
        store=store,
        quantity_on_hand__gt=0,
        product__is_active=True,
    ).values("product_id")
    ranked_rows = (
        delivered_lines.filter(
            product__store=store,
            product__is_active=True,
            product_id__in=in_stock_product_ids,
        )
        .values("product_id", "product__name", "product__category")
        .annotate(
            delivered_units=Sum("quantity"),
            delivered_order_count=Count("order_id", distinct=True),
        )
        .order_by(
            "-delivered_units",
            "-delivered_order_count",
            Lower("product__name").asc(),
            "product_id",
        )[:limit]
    )
    suggestions = tuple(
        ProductSuggestion(
            product_id=row["product_id"],
            product_name=row["product__name"],
            category=row["product__category"],
            rank=index,
            delivered_units=int(row["delivered_units"]),
            delivered_order_count=int(row["delivered_order_count"]),
        )
        for index, row in enumerate(ranked_rows, start=1)
    )
    if not suggestions:
        return ProductSuggestionsResult(
            state="unavailable",
            evidence_as_of=evidence_as_of,
            suggestions=(),
            unavailable_reason="no_active_in_stock_catalog_match_for_delivered_evidence",
        )
    return ProductSuggestionsResult(
        state="available", evidence_as_of=evidence_as_of, suggestions=suggestions
    )
