"""Read-only customer summaries derived from recorded sales orders."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from apps.customers.models import Customer
from apps.orders.models import SalesOrder


ELIGIBLE_PURCHASE_STATUSES = {
    SalesOrder.Status.DELIVERED,
    SalesOrder.Status.RETURN_REQUESTED,
}


@dataclass(frozen=True)
class CustomerPurchaseHistory:
    """Current recognized purchase facts; no customer-level values are persisted."""

    purchase_count: int
    last_purchase_at: datetime | None
    total_spend: Decimal


@dataclass(frozen=True)
class CustomerPurchaseProduct:
    product_id: str
    product_name: str
    sku: str | None
    quantity: int
    merchandise_spend: Decimal


@dataclass(frozen=True)
class CustomerPurchaseOrder:
    order_id: str
    status: str
    delivered_at: datetime
    merchandise_spend: Decimal
    items: tuple[CustomerPurchaseProduct, ...]


@dataclass(frozen=True)
class CustomerPurchaseHistoryDetail:
    summary: CustomerPurchaseHistory
    products: tuple[CustomerPurchaseProduct, ...]
    orders: tuple[CustomerPurchaseOrder, ...]


def calculate_order_merchandise_spend(order: SalesOrder) -> Decimal:
    """Return the immutable merchandise amount used by customer-derived facts.

    Callers must provide an order scoped by the server and may prefetch ``items``
    to avoid per-order queries. Seller delivery cost, tax, payment state, and
    current catalogue prices are deliberately excluded.
    """

    line_gross = sum(
        (item.quantity * item.selling_price_snapshot for item in order.items.all()),
        Decimal("0.00"),
    )
    return line_gross - order.order_discount


def get_customer_purchase_history(customer: Customer) -> CustomerPurchaseHistory:
    """Calculate recognized customer purchases from the order ledger.

    A delivered sale remains eligible while a return is only requested. A fully
    returned/refunded order is excluded because the approved first-prototype
    rule reverses its completed-sale merchandise value once.
    """

    orders = (
        SalesOrder.objects.filter(
            store_id=customer.store_id,
            customer_id=customer.pk,
            status__in=ELIGIBLE_PURCHASE_STATUSES,
            delivered_at__isnull=False,
        )
        .prefetch_related("items")
        .order_by("delivered_at", "id")
    )

    total_spend = Decimal("0.00")
    purchase_count = 0
    last_purchase_at = None
    for order in orders:
        total_spend += calculate_order_merchandise_spend(order)
        purchase_count += 1
        last_purchase_at = order.delivered_at

    return CustomerPurchaseHistory(
        purchase_count=purchase_count,
        last_purchase_at=last_purchase_at,
        total_spend=total_spend,
    )


def get_customer_purchase_history_detail(customer: Customer) -> CustomerPurchaseHistoryDetail:
    """Return immutable snapshot-based order and product history for one store customer."""
    orders = (
        SalesOrder.objects.filter(
            store_id=customer.store_id,
            customer_id=customer.pk,
            status__in=ELIGIBLE_PURCHASE_STATUSES,
            delivered_at__isnull=False,
        )
        .prefetch_related("items__product")
        .order_by("-delivered_at", "-id")
    )
    product_rows: dict[str, dict[str, object]] = {}
    order_rows: list[CustomerPurchaseOrder] = []
    for order in orders:
        item_rows: list[CustomerPurchaseProduct] = []
        order_total = Decimal("0.00")
        for item in order.items.all():
            line_value = item.quantity * item.selling_price_snapshot - item.discount_allocation
            order_total += line_value
            key = str(item.product_id)
            current = product_rows.setdefault(
                key,
                {
                    "product_id": key,
                    "product_name": item.product_name_snapshot,
                    "sku": item.product.sku,
                    "quantity": 0,
                    "merchandise_spend": Decimal("0.00"),
                },
            )
            current["quantity"] = int(current["quantity"]) + item.quantity
            current["merchandise_spend"] = current["merchandise_spend"] + line_value
            item_rows.append(
                CustomerPurchaseProduct(
                    product_id=key,
                    product_name=item.product_name_snapshot,
                    sku=item.product.sku,
                    quantity=item.quantity,
                    merchandise_spend=line_value,
                )
            )
        order_rows.append(
            CustomerPurchaseOrder(
                order_id=str(order.pk),
                status=order.status,
                delivered_at=order.delivered_at,
                merchandise_spend=order_total,
                items=tuple(item_rows),
            )
        )
    summary = get_customer_purchase_history(customer)
    products = tuple(
        CustomerPurchaseProduct(
            product_id=str(row["product_id"]),
            product_name=str(row["product_name"]),
            sku=row["sku"] if isinstance(row["sku"], str) else None,
            quantity=int(row["quantity"]),
            merchandise_spend=row["merchandise_spend"],
        )
        for row in sorted(product_rows.values(), key=lambda value: str(value["product_name"]).lower())
    )
    return CustomerPurchaseHistoryDetail(summary=summary, products=products, orders=tuple(order_rows))
