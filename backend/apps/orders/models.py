"""Minimum recorded-order persistence required for derived customer history."""
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.accounts.models import Store, StoreMembership, UUIDTimeStampedModel
from apps.catalog.models import Product, ProductVariant
from apps.customers.models import Customer


class SalesOrder(UUIDTimeStampedModel):
    """A store sale with lifecycle facts; transitions remain a later workflow."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        PROCESSING = "PROCESSING", "Processing"
        SHIPPED = "SHIPPED", "Shipped"
        DELIVERED = "DELIVERED", "Delivered"
        CANCELLED = "CANCELLED", "Cancelled"
        RETURN_REQUESTED = "RETURN_REQUESTED", "Return requested"
        RETURNED = "RETURNED", "Returned"
        REFUNDED = "REFUNDED", "Refunded"

    class Channel(models.TextChoices):
        FACEBOOK = "FACEBOOK", "Facebook"
        INSTAGRAM = "INSTAGRAM", "Instagram"
        WHATSAPP = "WHATSAPP", "WhatsApp"
        MARKETPLACE = "MARKETPLACE", "Marketplace"
        OTHER = "OTHER", "Other"
        NOT_RECORDED = "NOT_RECORDED", "Not recorded"

    class PaymentMethod(models.TextChoices):
        CASH_ON_DELIVERY = "CASH_ON_DELIVERY", "Cash on delivery"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank transfer"
        MOBILE_WALLET = "MOBILE_WALLET", "Mobile wallet"
        OTHER = "OTHER", "Other"
        NOT_RECORDED = "NOT_RECORDED", "Not recorded"

    class PaymentStatus(models.TextChoices):
        UNPAID = "UNPAID", "Unpaid"
        PAID = "PAID", "Paid"
        NOT_RECORDED = "NOT_RECORDED", "Not recorded"

    store = models.ForeignKey(
        Store,
        on_delete=models.PROTECT,
        related_name="sales_orders",
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="sales_orders",
        null=True,
        blank=True,
        default=None,
    )
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    currency_code = models.CharField(max_length=3, default="BDT")
    order_discount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    customer_delivery_charge = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        default=None,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    seller_delivery_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        default=None,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    order_channel = models.CharField(
        max_length=32, choices=Channel.choices, default=Channel.NOT_RECORDED
    )
    external_order_reference = models.CharField(max_length=80, blank=True, default="")
    order_internal_note = models.CharField(max_length=500, blank=True, default="")
    courier_name = models.CharField(max_length=80, blank=True, default="")
    tracking_reference = models.CharField(max_length=80, blank=True, default="")
    payment_method = models.CharField(
        max_length=32,
        choices=PaymentMethod.choices,
        default=PaymentMethod.NOT_RECORDED,
    )
    payment_status = models.CharField(
        max_length=24,
        choices=PaymentStatus.choices,
        default=PaymentStatus.NOT_RECORDED,
    )
    payment_reference = models.CharField(max_length=120, blank=True, default="")
    confirmed_at = models.DateTimeField(null=True, blank=True, default=None)
    delivered_at = models.DateTimeField(null=True, blank=True, default=None)
    cancelled_at = models.DateTimeField(null=True, blank=True, default=None)
    return_requested_at = models.DateTimeField(null=True, blank=True, default=None)
    returned_at = models.DateTimeField(null=True, blank=True, default=None)
    refunded_at = models.DateTimeField(null=True, blank=True, default=None)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(currency_code="BDT"),
                name="orders_sales_order_currency_bdt",
            ),
            models.CheckConstraint(
                condition=models.Q(order_discount__gte=0),
                name="orders_sales_order_discount_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(customer_delivery_charge__gte=0)
                | models.Q(customer_delivery_charge__isnull=True),
                name="orders_sales_order_customer_charge_nonnegative_or_null",
            ),
            models.CheckConstraint(
                condition=models.Q(seller_delivery_cost__gte=0)
                | models.Q(seller_delivery_cost__isnull=True),
                name="orders_sales_order_delivery_cost_nonnegative_or_null",
            ),
        ]

    def __str__(self):
        return f"{self.status} order {self.pk}"

    def clean(self):
        super().clean()
        if isinstance(self.currency_code, str):
            self.currency_code = self.currency_code.strip().upper()
        for field in (
            "external_order_reference",
            "order_internal_note",
            "courier_name",
            "tracking_reference",
            "payment_reference",
        ):
            value = getattr(self, field, "")
            if isinstance(value, str):
                setattr(self, field, value.strip())
        if isinstance(self.order_channel, str):
            self.order_channel = self.order_channel.strip().upper() or self.Channel.NOT_RECORDED
        if isinstance(self.payment_method, str):
            self.payment_method = self.payment_method.strip().upper() or self.PaymentMethod.NOT_RECORDED
        if isinstance(self.payment_status, str):
            self.payment_status = self.payment_status.strip().upper() or self.PaymentStatus.NOT_RECORDED
        if self.currency_code != "BDT":
            raise ValidationError({"currency_code": "SellerOS uses BDT in this prototype."})
        if self.order_channel not in self.Channel.values:
            raise ValidationError({"order_channel": "Choose a supported order channel."})
        if self.payment_method not in self.PaymentMethod.values:
            raise ValidationError({"payment_method": "Choose a supported payment method."})
        if self.payment_status not in self.PaymentStatus.values:
            raise ValidationError({"payment_status": "Choose a supported payment status."})
        if (
            self.customer_id
            and self.store_id
            and self.customer.store_id != self.store_id
        ):
            raise ValidationError({"customer": "Customer must belong to the order store."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class OrderItem(models.Model):
    """An order line with snapshots preserved from later catalogue changes."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    order = models.ForeignKey(
        SalesOrder,
        on_delete=models.PROTECT,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        related_name="order_items",
        null=True,
        blank=True,
        default=None,
    )
    product_name_snapshot = models.CharField(max_length=160)
    variant_name_snapshot = models.CharField(
        max_length=80,
        null=True,
        blank=True,
        default=None,
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    selling_price_snapshot = models.DecimalField(max_digits=12, decimal_places=2)
    unit_cost_snapshot = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        default=None,
    )
    discount_allocation = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1),
                name="orders_order_item_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(selling_price_snapshot__gt=0),
                name="orders_order_item_selling_price_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost_snapshot__gte=0)
                | models.Q(unit_cost_snapshot__isnull=True),
                name="orders_order_item_cost_nonnegative_or_null",
            ),
            models.CheckConstraint(
                condition=models.Q(discount_allocation__gte=0),
                name="orders_order_item_discount_nonnegative",
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.product_name_snapshot, str):
            self.product_name_snapshot = self.product_name_snapshot.strip()
        if not self.product_name_snapshot:
            raise ValidationError(
                {"product_name_snapshot": "A product name snapshot is required."}
            )
        if isinstance(self.variant_name_snapshot, str):
            self.variant_name_snapshot = self.variant_name_snapshot.strip() or None

        if (
            self.order_id
            and self.product_id
            and self.order.store_id != self.product.store_id
        ):
            raise ValidationError({"product": "Product must belong to the order store."})
        if self.variant_id:
            if not self.product.has_variants:
                raise ValidationError(
                    {"variant": "Standalone products cannot use an order variant."}
                )
            if self.variant.product_id != self.product_id:
                raise ValidationError(
                    {"variant": "Variant must belong to the selected product."}
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class OrderCorrection(UUIDTimeStampedModel):
    """Immutable audit record for an authorized pre-shipment order correction."""

    order = models.ForeignKey(SalesOrder, on_delete=models.PROTECT, related_name="corrections")
    corrected_by = models.ForeignKey(
        "accounts.Account", on_delete=models.PROTECT, related_name="order_corrections"
    )
    reason = models.CharField(max_length=240)
    previous_snapshot = models.JSONField()
    updated_snapshot = models.JSONField()
    inventory_effects = models.JSONField(default=list)

    class Meta:
        ordering = ("-created_at", "-id")

    def clean(self):
        super().clean()
        self.reason = self.reason.strip()
        if not self.reason:
            raise ValidationError({"reason": "A correction reason is required."})
        if self.order_id and self.corrected_by_id and self.order.store.owner_id != self.corrected_by_id:
            from apps.accounts.models import StoreMembership

            if not StoreMembership.objects.filter(
                store_id=self.order.store_id, account_id=self.corrected_by_id, is_active=True
            ).exists():
                raise ValidationError({"corrected_by": "Correction actor must have active order-store access."})

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists() and not getattr(self, "_finalizing", False):
            raise ValidationError({"non_field_errors": ["Order corrections are immutable."]})
        self.full_clean()
        return super().save(*args, **kwargs)


class OrderStatusEvent(UUIDTimeStampedModel):
    """Immutable evidence of one accepted order status transition."""

    order = models.ForeignKey(
        SalesOrder,
        on_delete=models.PROTECT,
        related_name="status_events",
    )
    from_status = models.CharField(max_length=24, choices=SalesOrder.Status.choices)
    to_status = models.CharField(max_length=24, choices=SalesOrder.Status.choices)
    initiated_by = models.ForeignKey(
        "accounts.Account",
        on_delete=models.PROTECT,
        related_name="order_status_events",
    )
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(from_status=models.F("to_status")),
                name="orders_status_event_status_changed",
            )
        ]

    def clean(self):
        super().clean()
        if self.order_id and self.initiated_by_id:
            is_owner = self.order.store.owner_id == self.initiated_by_id
            is_active_staff = StoreMembership.objects.filter(
                store_id=self.order.store_id,
                account_id=self.initiated_by_id,
                is_active=True,
            ).exists()
            if not is_owner and not is_active_staff:
                raise ValidationError(
                    {"initiated_by": "Actor must have active order-store access."}
                )

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                {"non_field_errors": ["Order status events are immutable."]}
            )
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            {"non_field_errors": ["Order status events cannot be deleted."]}
        )
