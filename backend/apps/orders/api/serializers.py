"""Read-only order representations for seller review."""
from rest_framework import serializers

from decimal import Decimal

from apps.orders.models import OrderCorrection, OrderItem, OrderStatusEvent, SalesOrder


def merchandise_subtotal(order):
    return sum(
        (item.quantity * item.selling_price_snapshot for item in order.items.all()),
        Decimal("0.00"),
    )


class OrderItemReadSerializer(serializers.ModelSerializer):
    product_id = serializers.UUIDField(read_only=True)
    variant_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "product_id",
            "variant_id",
            "product_name_snapshot",
            "variant_name_snapshot",
            "quantity",
            "selling_price_snapshot",
            "unit_cost_snapshot",
            "discount_allocation",
            "created_at",
        )
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    customer_id = serializers.UUIDField(read_only=True, allow_null=True)
    customer_display_name = serializers.CharField(
        source="customer.display_name", read_only=True, allow_null=True
    )

    class Meta:
        model = SalesOrder
        fields = (
            "id",
            "customer_id",
            "customer_display_name",
            "status",
            "currency_code",
            "order_discount",
            "customer_delivery_charge",
            "seller_delivery_cost",
            "order_channel",
            "external_order_reference",
            "order_internal_note",
            "courier_name",
            "tracking_reference",
            "payment_method",
            "payment_status",
            "payment_reference",
            "confirmed_at",
            "delivered_at",
            "cancelled_at",
            "return_requested_at",
            "returned_at",
            "refunded_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class OrderDetailSerializer(OrderSerializer):
    items = OrderItemReadSerializer(many=True, read_only=True)
    merchandise_subtotal = serializers.SerializerMethodField()
    net_merchandise = serializers.SerializerMethodField()
    customer_payable = serializers.SerializerMethodField()
    invoice_number = serializers.SerializerMethodField()

    def get_merchandise_subtotal(self, order):
        return f"{merchandise_subtotal(order):.2f}"

    def get_net_merchandise(self, order):
        return f"{merchandise_subtotal(order) - order.order_discount:.2f}"

    def get_customer_payable(self, order):
        value = merchandise_subtotal(order) - order.order_discount
        if order.customer_delivery_charge is not None:
            value += order.customer_delivery_charge
        return f"{value:.2f}"

    def get_invoice_number(self, order):
        return f"INV-{str(order.pk).replace('-', '')[:12].upper()}"

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + (
            "items",
            "merchandise_subtotal",
            "net_merchandise",
            "customer_payable",
            "invoice_number",
        )
        read_only_fields = fields


class OrderStatusUpdateSerializer(serializers.Serializer):
    """Validate the single explicit input accepted by the status endpoint."""

    status = serializers.ChoiceField(choices=SalesOrder.Status.choices)

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unexpected = set(data.keys()) - set(self.fields)
            if unexpected:
                raise serializers.ValidationError(
                    {
                        field: ["This field is not allowed."]
                        for field in sorted(unexpected)
                    }
                )
        return super().to_internal_value(data)


class OrderStatusEventSerializer(serializers.ModelSerializer):
    initiated_by_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = OrderStatusEvent
        fields = (
            "id",
            "from_status",
            "to_status",
            "initiated_by_id",
            "occurred_at",
        )
        read_only_fields = fields


class OrderCorrectionSerializer(serializers.ModelSerializer):
    corrected_by_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = OrderCorrection
        fields = ("id", "corrected_by_id", "reason", "previous_snapshot", "updated_snapshot", "inventory_effects", "created_at")
        read_only_fields = fields
