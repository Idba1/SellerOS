"""Customer representations with server-owned store context."""
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from django.db.models import Q

from apps.accounts.models import Store
from apps.customers.models import Customer
from apps.customers.services import CustomerPurchaseHistory, CustomerPurchaseHistoryDetail


class StrictCustomerPayloadSerializer(serializers.ModelSerializer):
    """Reject client fields outside the customer write contract."""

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


class CustomerSerializer(serializers.ModelSerializer):
    """Seller-visible profile data; store ownership is implicit."""

    class Meta:
        model = Customer
        fields = (
            "id",
            "display_name",
            "phone",
            "email",
            "acquisition_channel",
            "duplicate_contact_warning",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    duplicate_contact_warning = serializers.SerializerMethodField()

    def get_duplicate_contact_warning(self, customer):
        if not customer.phone and not customer.email:
            return False
        matches = Customer.objects.filter(store_id=customer.store_id).exclude(pk=customer.pk)
        conditions = Q()
        if customer.phone:
            conditions |= Q(phone=customer.phone)
        if customer.email:
            conditions |= Q(email__iexact=customer.email)
        return matches.filter(conditions).exists()


class CustomerWriteSerializer(StrictCustomerPayloadSerializer):
    """Validate only seller-editable customer fields."""

    phone = serializers.CharField(
        max_length=32, required=False, allow_blank=True, allow_null=True
    )
    email = serializers.EmailField(
        max_length=254, required=False, allow_blank=True, allow_null=True
    )
    acquisition_channel = serializers.ChoiceField(choices=Customer.Channel.choices, required=False)

    class Meta:
        model = Customer
        fields = ("display_name", "phone", "email", "acquisition_channel")

    def validate_display_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("A customer name is required.")
        return value

    def validate_phone(self, value):
        if value is None:
            return None
        return value.strip() or None

    def validate_email(self, value):
        if value is None:
            return None
        return value.strip() or None

    def create(self, validated_data):
        store = self.context.get("store")
        if not isinstance(store, Store):
            raise serializers.ValidationError(
                {"non_field_errors": ["Server store context is required."]}
            )
        try:
            return Customer.objects.create(store=store, **validated_data)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.message_dict) from error

    def update(self, instance, validated_data):
        for attribute, value in validated_data.items():
            setattr(instance, attribute, value)
        try:
            instance.save()
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.message_dict) from error
        return instance


class CustomerPurchaseHistorySerializer(serializers.Serializer):
    """Stable read-only representation of derived purchase facts."""

    purchase_count = serializers.IntegerField(read_only=True)
    last_purchase_at = serializers.DateTimeField(read_only=True, allow_null=True)
    total_spend = serializers.SerializerMethodField()

    def get_total_spend(self, history: CustomerPurchaseHistory):
        return f"{history.total_spend:.2f}"


class CustomerPurchaseHistoryDetailSerializer(serializers.Serializer):
    """Detailed snapshot-derived history for the dedicated customer page."""

    purchase_count = serializers.IntegerField(source="summary.purchase_count", read_only=True)
    last_purchase_at = serializers.DateTimeField(source="summary.last_purchase_at", read_only=True, allow_null=True)
    total_spend = serializers.SerializerMethodField()
    products = serializers.SerializerMethodField()
    orders = serializers.SerializerMethodField()

    def get_total_spend(self, history: CustomerPurchaseHistoryDetail):
        return f"{history.summary.total_spend:.2f}"

    def get_products(self, history: CustomerPurchaseHistoryDetail):
        return [
            {
                "product_id": item.product_id,
                "product_name": item.product_name,
                "sku": item.sku,
                "quantity": item.quantity,
                "merchandise_spend": f"{item.merchandise_spend:.2f}",
            }
            for item in history.products
        ]

    def get_orders(self, history: CustomerPurchaseHistoryDetail):
        return [
            {
                "order_id": order.order_id,
                "status": order.status,
                "delivered_at": order.delivered_at,
                "merchandise_spend": f"{order.merchandise_spend:.2f}",
                "items": self.get_products(type("History", (), {"products": order.items})()),
            }
            for order in history.orders
        ]
