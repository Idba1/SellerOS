"""Atomic submitted-order confirmation and inventory deduction."""
import uuid
from collections import defaultdict
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.inventory.models import InventoryMovement, StockUnit
from apps.inventory.services import apply_stock_adjustment
from core.permissions import has_store_access

from .models import OrderCorrection, OrderStatusEvent, SalesOrder
from .serializers import allocate_discount


class OrderConfirmationError(ValidationError):
    """Raised when a submitted order cannot atomically become confirmed."""


class OrderTransitionError(ValidationError):
    """Raised when a requested status transition is not safe to apply."""


SAFE_NO_EFFECT_TRANSITIONS = {
    (SalesOrder.Status.DRAFT, SalesOrder.Status.PENDING),
    (SalesOrder.Status.DRAFT, SalesOrder.Status.CANCELLED),
    (SalesOrder.Status.PENDING, SalesOrder.Status.CANCELLED),
    (SalesOrder.Status.CONFIRMED, SalesOrder.Status.PROCESSING),
    (SalesOrder.Status.PROCESSING, SalesOrder.Status.SHIPPED),
    (SalesOrder.Status.SHIPPED, SalesOrder.Status.DELIVERED),
    (SalesOrder.Status.DELIVERED, SalesOrder.Status.RETURN_REQUESTED),
}


def create_and_confirm_order(*, serializer, created_by):
    """Persist a valid submitted order and its confirmation effects atomically."""

    with transaction.atomic():
        order = serializer.save()
        return confirm_pending_order(order_id=order.pk, created_by=created_by)


def confirm_pending_order(*, order_id, created_by, return_event=False):
    """Confirm one pending order after locking and validating all stock demand.

    ``return_event`` keeps the original order-only service result stable for
    existing callers while allowing the status endpoint to return its audit
    evidence without a second, race-prone lookup.
    """

    with transaction.atomic():
        try:
            order = SalesOrder.objects.select_for_update().get(pk=order_id)
        except SalesOrder.DoesNotExist as error:
            raise OrderConfirmationError(
                {"order": ["Order was not found."]}
            ) from error
        if order.status != SalesOrder.Status.PENDING:
            raise OrderConfirmationError(
                {"status": ["Only pending orders can be confirmed."]}
            )
        if not has_store_access(created_by, order.store):
            raise OrderConfirmationError(
                {"initiated_by": ["Actor does not have order-store access."]}
            )

        items = list(
            order.items.select_related("product", "variant").order_by("id")
        )
        if not items:
            raise OrderConfirmationError(
                {"items": ["A pending order requires at least one item."]}
            )

        stock_for_item = _lock_stock_for_items(order, items)
        demand_by_stock = defaultdict(int)
        for item in items:
            demand_by_stock[stock_for_item[item.pk].pk] += item.quantity
        for stock in stock_for_item.values():
            if stock.quantity_on_hand < demand_by_stock[stock.pk]:
                raise OrderConfirmationError(
                    {"items": ["Insufficient stock to confirm this order."]}
                )

        for item in items:
            item.unit_cost_snapshot = item.product.unit_cost
            item.save()

        for item in items:
            stock = stock_for_item[item.pk]
            apply_stock_adjustment(
                stock_unit_id=stock.pk,
                movement_type=InventoryMovement.MovementType.ORDER_CONFIRMATION_DEDUCTION,
                quantity_delta=-item.quantity,
                created_by=created_by,
                operation_id=_confirmation_operation_id(order, item),
                order_item=item,
            )

        order.status = SalesOrder.Status.CONFIRMED
        order.confirmed_at = timezone.now()
        order.save(update_fields={"status", "confirmed_at", "updated_at"})
        event = _record_status_event(
            order=order,
            from_status=SalesOrder.Status.PENDING,
            to_status=SalesOrder.Status.CONFIRMED,
            initiated_by=created_by,
        )
    if return_event:
        return order, event
    return order


def transition_order_status(*, order_id, to_status, initiated_by):
    """Apply one supported status transition and append immutable evidence."""

    with transaction.atomic():
        try:
            order = SalesOrder.objects.select_for_update().select_related("store").get(
                pk=order_id
            )
        except SalesOrder.DoesNotExist as error:
            raise OrderTransitionError({"order": ["Order was not found."]}) from error
        if not has_store_access(initiated_by, order.store):
            raise OrderTransitionError(
                {"initiated_by": ["Actor does not have order-store access."]}
            )
        if to_status not in {choice for choice, _ in SalesOrder.Status.choices}:
            raise OrderTransitionError({"status": ["Unsupported order status."]})
        if order.status == to_status:
            raise OrderTransitionError({"status": ["Order is already in this status."]})

        if (order.status, to_status) == (
            SalesOrder.Status.PENDING,
            SalesOrder.Status.CONFIRMED,
        ):
            return confirm_pending_order(
                order_id=order.pk,
                created_by=initiated_by,
                return_event=True,
            )
        if (order.status, to_status) not in SAFE_NO_EFFECT_TRANSITIONS:
            raise OrderTransitionError(
                {"status": ["This transition requires a later approved side-effect workflow."]}
            )
        if to_status == SalesOrder.Status.PENDING and not order.items.exists():
            raise OrderTransitionError(
                {"items": ["A pending order requires at least one item."]}
            )

        from_status = order.status
        order.status = to_status
        _apply_transition_timestamp(order, to_status)
        order.save()
        event = _record_status_event(
            order=order,
            from_status=from_status,
            to_status=to_status,
            initiated_by=initiated_by,
        )
    return order, event


def correct_order(*, order_id, item_quantities, order_discount=None, customer_delivery_charge=None, seller_delivery_cost=None, reason, corrected_by):
    """Apply a locked, pre-shipment quantity/financial correction with net stock deltas."""
    with transaction.atomic():
        try:
            order = SalesOrder.objects.select_for_update().select_related("store").get(pk=order_id)
        except SalesOrder.DoesNotExist as error:
            raise OrderTransitionError({"order": ["Order was not found."]}) from error
        if not has_store_access(corrected_by, order.store):
            raise OrderTransitionError({"corrected_by": ["Actor does not have order-store access."]})
        if order.status not in {SalesOrder.Status.CONFIRMED, SalesOrder.Status.PROCESSING}:
            raise OrderTransitionError({"status": ["Only confirmed or processing orders can be corrected before shipment."]})
        items = list(order.items.select_related("product", "variant").order_by("id"))
        requested = {str(key): int(value) for key, value in item_quantities.items()}
        if set(requested) != {str(item.pk) for item in items}:
            raise OrderTransitionError({"items": ["Corrections may change quantities of existing order lines only."]})
        if any(value < 1 for value in requested.values()):
            raise OrderTransitionError({"items": ["Corrected quantities must be positive whole numbers."]})
        previous_snapshot = {
            "status": order.status,
            "order_discount": f"{order.order_discount:.2f}",
            "customer_delivery_charge": f"{order.customer_delivery_charge:.2f}" if order.customer_delivery_charge is not None else None,
            "seller_delivery_cost": f"{order.seller_delivery_cost:.2f}" if order.seller_delivery_cost is not None else None,
            "items": [{"id": str(item.pk), "quantity": item.quantity} for item in items],
        }
        next_discount = order.order_discount if order_discount is None else order_discount
        next_customer_charge = order.customer_delivery_charge if customer_delivery_charge is None else customer_delivery_charge
        next_seller_cost = order.seller_delivery_cost if seller_delivery_cost is None else seller_delivery_cost
        # Corrections preserve the immutable historical selling-price snapshots;
        # catalogue price changes must never alter a saved order's accounting.
        line_grosses = [item.selling_price_snapshot * requested[str(item.pk)] for item in items]
        gross = sum(line_grosses, Decimal("0.00"))
        if next_discount < 0 or next_discount > gross:
            raise OrderTransitionError({"order_discount": ["Discount must be non-negative and cannot exceed corrected merchandise gross."]})
        discount_allocations = allocate_discount(line_grosses, next_discount)
        correction = OrderCorrection.objects.create(
            order=order,
            corrected_by=corrected_by,
            reason=reason,
            previous_snapshot=previous_snapshot,
            updated_snapshot={"pending": True},
            inventory_effects=[{"pending": True}],
        )
        effects = []
        for item, discount_allocation in zip(items, discount_allocations):
            delta = requested[str(item.pk)] - item.quantity
            movement = None
            if delta:
                stock = _lock_stock_for_items(order, [item])[item.pk]
                movement = apply_stock_adjustment(
                    stock_unit_id=stock.pk,
                    movement_type=InventoryMovement.MovementType.MANUAL_ADJUSTMENT,
                    quantity_delta=-delta,
                    created_by=corrected_by,
                    operation_id=uuid.uuid5(uuid.NAMESPACE_URL, f"selleros:order-correction:{correction.pk}:{item.pk}"),
                    reason=f"Order correction {str(order.pk)[:8]}: {reason}",
                )
            item.quantity = requested[str(item.pk)]
            item.discount_allocation = discount_allocation
            item.save(update_fields={"quantity", "discount_allocation"})
            if movement is not None:
                effects.append({"order_item_id": str(item.pk), "quantity_delta": -delta, "movement_id": str(movement.pk)})
        order.order_discount = next_discount
        order.customer_delivery_charge = next_customer_charge
        order.seller_delivery_cost = next_seller_cost
        order.save(update_fields={"order_discount", "customer_delivery_charge", "seller_delivery_cost", "updated_at"})
        correction.updated_snapshot = {
            "status": order.status,
            "order_discount": f"{order.order_discount:.2f}",
            "customer_delivery_charge": f"{order.customer_delivery_charge:.2f}" if order.customer_delivery_charge is not None else None,
            "seller_delivery_cost": f"{order.seller_delivery_cost:.2f}" if order.seller_delivery_cost is not None else None,
            "items": [{"id": str(item.pk), "quantity": item.quantity} for item in items],
        }
        correction.inventory_effects = effects
        correction._finalizing = True
        correction.save(update_fields={"updated_snapshot", "inventory_effects", "updated_at"})
    return order, correction


def _apply_transition_timestamp(order, to_status):
    if to_status == SalesOrder.Status.CANCELLED:
        order.cancelled_at = timezone.now()
    elif to_status == SalesOrder.Status.DELIVERED:
        order.delivered_at = timezone.now()
    elif to_status == SalesOrder.Status.RETURN_REQUESTED:
        order.return_requested_at = timezone.now()


def _record_status_event(*, order, from_status, to_status, initiated_by):
    event = OrderStatusEvent.objects.create(
        order=order,
        from_status=from_status,
        to_status=to_status,
        initiated_by=initiated_by,
    )
    from apps.notifications.services import emit_event

    emit_event(
        store=order.store,
        event_type="ORDER_LIFECYCLE",
        severity="INFO" if to_status != SalesOrder.Status.CANCELLED else "WARNING",
        title="Order status updated",
        message=f"Order {str(order.pk)[:8]} moved from {from_status.replace('_', ' ').lower()} to {to_status.replace('_', ' ').lower()}.",
        event_key=f"order-status:{event.pk}",
        resource_type="order",
        resource_id=order.pk,
    )
    return event


def _lock_stock_for_items(order, items):
    """Acquire stock locks in a deterministic product/variant order."""

    items_by_key = defaultdict(list)
    for item in items:
        items_by_key[(item.product_id, item.variant_id)].append(item)

    stock_for_item = {}
    for product_id, variant_id in sorted(
        items_by_key, key=lambda key: (str(key[0]), str(key[1] or ""))
    ):
        try:
            stock = StockUnit.objects.select_for_update().get(
                store_id=order.store_id,
                product_id=product_id,
                variant_id=variant_id,
            )
        except StockUnit.DoesNotExist as error:
            raise OrderConfirmationError(
                {"items": ["Stock is not configured for an order item."]}
            ) from error
        for item in items_by_key[(product_id, variant_id)]:
            stock_for_item[item.pk] = stock
    return stock_for_item


def _confirmation_operation_id(order, item):
    return uuid.uuid5(
        uuid.NAMESPACE_URL,
        f"selleros:order-confirmation:{order.pk}:{item.pk}",
    )
