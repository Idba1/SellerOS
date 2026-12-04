"""Read and manual-adjustment serializers for store-scoped inventory."""
from rest_framework import serializers

from apps.inventory.models import InventoryMovement, StockUnit


class StrictPayloadSerializer(serializers.Serializer):
    """Reject fields outside this endpoint's explicit write contract."""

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


class StockUnitSerializer(serializers.ModelSerializer):
    """Current seller-visible balance without a tenant selector."""

    product_id = serializers.UUIDField(read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    variant_id = serializers.UUIDField(read_only=True, allow_null=True)
    variant_name = serializers.CharField(
        source="variant.name", read_only=True, allow_null=True
    )
    product_sku = serializers.CharField(source="product.sku", read_only=True, allow_null=True)
    is_low_stock = serializers.BooleanField(read_only=True)
    last_movement_at = serializers.SerializerMethodField()
    last_movement_type = serializers.SerializerMethodField()

    def get_last_movement_at(self, stock_unit):
        movement = stock_unit.movements.order_by("-occurred_at", "-id").first()
        return movement.occurred_at if movement else None

    def get_last_movement_type(self, stock_unit):
        movement = stock_unit.movements.order_by("-occurred_at", "-id").first()
        return movement.movement_type if movement else None

    class Meta:
        model = StockUnit
        fields = (
            "id",
            "product_id",
            "product_name",
            "product_sku",
            "variant_id",
            "variant_name",
            "quantity_on_hand",
            "low_stock_threshold",
            "is_low_stock",
            "last_movement_at",
            "last_movement_type",
            "updated_at",
        )
        read_only_fields = fields


class InventoryMovementSerializer(serializers.ModelSerializer):
    """Auditable movement history without editable ownership data."""

    stock_unit_id = serializers.UUIDField(read_only=True)
    created_by_id = serializers.UUIDField(read_only=True)
    reversal_of_id = serializers.UUIDField(read_only=True, allow_null=True)
    order_id = serializers.UUIDField(source="order_item.order_id", read_only=True, allow_null=True)

    class Meta:
        model = InventoryMovement
        fields = (
            "id",
            "stock_unit_id",
            "movement_type",
            "quantity_delta",
            "reason",
            "created_by_id",
            "reversal_of_id",
            "order_id",
            "occurred_at",
        )
        read_only_fields = fields


class ManualStockAdjustmentSerializer(StrictPayloadSerializer):
    """The sole client-controlled inventory write payload in INV-03."""

    quantity_delta = serializers.IntegerField()
    reason = serializers.CharField(max_length=240, allow_blank=True, trim_whitespace=True)

    def validate_quantity_delta(self, value):
        if value == 0:
            raise serializers.ValidationError("Use a nonzero quantity adjustment.")
        return value

    def validate_reason(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("A manual adjustment requires a reason.")
        return value


class OpeningBalanceSerializer(StrictPayloadSerializer):
    """Accept the one-time initial positive balance for a new stock unit."""

    quantity = serializers.IntegerField(min_value=1)


class StockUnitSettingsSerializer(StrictPayloadSerializer):
    """Allow a seller to set or clear only their own low-stock threshold."""

    low_stock_threshold = serializers.IntegerField(
        min_value=0, required=False, allow_null=True
    )
