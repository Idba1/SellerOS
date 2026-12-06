"""Catalogue serializers with strict client payloads and server-owned relations."""
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.models import Store
from apps.inventory.models import StockUnit

from .models import Product, ProductImage, ProductVariant


class StrictPayloadModelSerializer(serializers.ModelSerializer):
    """Reject ownership/relationship fields that are not part of a write contract."""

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


class ProductSerializer(serializers.ModelSerializer):
    """Read-only product representation; store ownership stays implicit in the API."""

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "sku",
            "category",
            "description",
            "brand",
            "supplier_name",
            "selling_price",
            "unit_cost",
            "has_variants",
            "is_active",
            "created_at",
            "updated_at",
            "images",
        )
        read_only_fields = fields

    images = serializers.SerializerMethodField()

    def get_images(self, product):
        return ProductImageSerializer(product.images.all(), many=True).data


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ("id", "mime_type", "size_bytes", "width", "height", "alt_text", "is_primary", "display_order", "created_at", "updated_at")
        read_only_fields = ("id", "mime_type", "size_bytes", "width", "height", "created_at", "updated_at")

    def validate_alt_text(self, value):
        return value.strip()


class ProductWriteSerializer(StrictPayloadModelSerializer):
    """Validate client-editable product fields without accepting a store selector."""

    category = serializers.CharField(
        max_length=80, required=False, allow_blank=True, allow_null=True
    )
    sku = serializers.CharField(max_length=64, required=False, allow_blank=True, allow_null=True)
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    brand = serializers.CharField(max_length=80, required=False, allow_blank=True)
    supplier_name = serializers.CharField(max_length=120, required=False, allow_blank=True)

    class Meta:
        model = Product
        fields = (
            "name",
            "sku",
            "category",
            "description",
            "brand",
            "supplier_name",
            "selling_price",
            "unit_cost",
            "has_variants",
            "is_active",
        )

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("A product name is required.")
        return value

    def validate_category(self, value):
        if value is None:
            return None
        return value.strip() or None

    def validate_sku(self, value):
        return value.strip().upper() or None

    def validate_selling_price(self, value):
        if value <= Decimal("0.00"):
            raise serializers.ValidationError("Use a selling price greater than 0.00.")
        return value

    def validate_unit_cost(self, value):
        if value is not None and value < Decimal("0.00"):
            raise serializers.ValidationError("Use a nonnegative unit cost or omit it.")
        return value

    def validate(self, attrs):
        sku = attrs.get("sku", self.instance.sku if self.instance is not None else None)
        store = self.context.get("store") or (self.instance.store if self.instance is not None else None)
        if sku and isinstance(store, Store):
            duplicate_product = Product.objects.filter(store=store, sku=sku).exclude(pk=self.instance.pk if self.instance else None).exists()
            duplicate_variant = ProductVariant.objects.filter(product__store=store, sku=sku).exists()
            if duplicate_product or duplicate_variant:
                raise serializers.ValidationError({"sku": ["This SKU is already used in the store."]})
        if (
            self.instance is not None
            and attrs.get("has_variants") is False
            and self.instance.variants.exists()
        ):
            raise serializers.ValidationError(
                {"has_variants": [
                    "A product with variants cannot be made standalone."
                ]}
            )
        return attrs

    def create(self, validated_data):
        store = self.context.get("store")
        if not isinstance(store, Store):
            raise serializers.ValidationError(
                {"non_field_errors": ["Server store context is required."]}
            )
        try:
            return Product.objects.create(store=store, **validated_data)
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


class ProductVariantSerializer(serializers.ModelSerializer):
    """Read-only variant representation with its parent product identifier."""

    product_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = ProductVariant
        fields = ("id", "product_id", "name", "sku", "is_active", "created_at", "updated_at")
        read_only_fields = fields


class ProductDetailSerializer(ProductSerializer):
    """A product read with only its own store-inherited variants."""

    variants = ProductVariantSerializer(many=True, read_only=True)

    class Meta(ProductSerializer.Meta):
        fields = ProductSerializer.Meta.fields + ("variants",)
        read_only_fields = fields


class OrderStockOptionSerializer(serializers.ModelSerializer):
    """A server-filtered stock option that can safely be sold in a new order."""

    variant_id = serializers.UUIDField(read_only=True, allow_null=True)
    variant_name = serializers.CharField(source="variant.name", read_only=True, allow_null=True)
    variant_sku = serializers.CharField(source="variant.sku", read_only=True, allow_null=True)
    available_quantity = serializers.IntegerField(source="quantity_on_hand", read_only=True)

    class Meta:
        model = StockUnit
        fields = ("id", "variant_id", "variant_name", "variant_sku", "available_quantity")
        read_only_fields = fields


class OrderProductOptionSerializer(serializers.ModelSerializer):
    """Only active products with positive sellable stock for order creation."""

    images = ProductImageSerializer(many=True, read_only=True)
    stock_options = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ("id", "name", "sku", "selling_price", "has_variants", "images", "stock_options")
        read_only_fields = fields

    def get_stock_options(self, product):
        return OrderStockOptionSerializer(
            getattr(product, "order_stock_units", product.stock_units.all()), many=True
        ).data


class ProductVariantWriteSerializer(StrictPayloadModelSerializer):
    """Validate named variants against a server-resolved variant-based product."""

    class Meta:
        model = ProductVariant
        fields = ("name", "sku", "is_active")

    sku = serializers.CharField(max_length=64, required=False, allow_blank=True, allow_null=True)

    def get_product(self):
        product = self.context.get("product")
        if self.instance is not None and product is None:
            product = self.instance.product
        return product

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("A variant name is required.")

        product = self.get_product()
        if isinstance(product, Product):
            duplicates = ProductVariant.objects.filter(
                product=product, name__iexact=value
            )
            if self.instance is not None:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError(
                    "A variant with this name already exists for the product."
                )
        return value

    def validate_sku(self, value):
        return value.strip().upper() or None

    def validate(self, attrs):
        product = self.get_product()
        if not isinstance(product, Product):
            raise serializers.ValidationError(
                {"non_field_errors": ["Server product context is required."]}
            )
        if self.instance is not None and product.pk != self.instance.product_id:
            raise serializers.ValidationError(
                {"product": ["A variant cannot be moved to another product."]}
            )
        if not product.has_variants:
            raise serializers.ValidationError(
                {"product": ["Variants require has_variants=True."]}
            )
        sku = attrs.get("sku", self.instance.sku if self.instance is not None else None)
        if sku:
            product_duplicate = Product.objects.filter(store=product.store, sku=sku).exists()
            variant_duplicate = ProductVariant.objects.filter(product__store=product.store, sku=sku).exclude(pk=self.instance.pk if self.instance else None).exists()
            if product_duplicate or variant_duplicate:
                raise serializers.ValidationError({"sku": ["This SKU is already used in the store."]})
        return attrs

    def create(self, validated_data):
        product = self.get_product()
        try:
            return ProductVariant.objects.create(product=product, **validated_data)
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
