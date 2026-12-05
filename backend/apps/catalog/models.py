"""Store-owned catalogue records with optional named variants."""
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower

from apps.accounts.models import Store, UUIDTimeStampedModel


class Product(UUIDTimeStampedModel):
    """A store-owned catalogue product with a current seller-entered price/cost."""

    store = models.ForeignKey(
        Store,
        on_delete=models.PROTECT,
        related_name="products",
    )
    name = models.CharField(max_length=160)
    sku = models.CharField(max_length=64, null=True, blank=True, default=None)
    category = models.CharField(max_length=80, null=True, blank=True, default=None)
    description = models.CharField(max_length=2000, blank=True, default="")
    brand = models.CharField(max_length=80, blank=True, default="")
    supplier_name = models.CharField(max_length=120, blank=True, default="")
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    has_variants = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(selling_price__gt=0),
                name="catalog_product_selling_price_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost__gte=0) | models.Q(unit_cost__isnull=True),
                name="catalog_product_unit_cost_nonnegative_or_null",
            ),
            models.UniqueConstraint(
                fields=("store", "sku"),
                condition=models.Q(sku__isnull=False),
                name="catalog_product_store_sku_unique",
            ),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        self.name = self.name.strip()
        if not self.name:
            raise ValidationError({"name": "A product name is required."})

        if self.category is not None:
            self.category = self.category.strip() or None
        self.sku = self.sku.strip().upper() or None if self.sku is not None else None
        self.description = self.description.strip()
        self.brand = self.brand.strip()
        self.supplier_name = self.supplier_name.strip()
        if self.sku:
            if ProductVariant.objects.filter(product__store_id=self.store_id, sku=self.sku).exists():
                raise ValidationError({"sku": "This SKU is already used by a store variant."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class ProductImage(UUIDTimeStampedModel):
    """Store-scoped product media kept in the database for portable demos."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.BinaryField(editable=False)
    mime_type = models.CharField(max_length=32, editable=False)
    size_bytes = models.PositiveIntegerField(editable=False)
    width = models.PositiveIntegerField(editable=False)
    height = models.PositiveIntegerField(editable=False)
    content_hash = models.CharField(max_length=64, editable=False)
    alt_text = models.CharField(max_length=160, blank=True, default="")
    is_primary = models.BooleanField(default=False)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("display_order", "created_at", "id")
        constraints = [
            models.UniqueConstraint(fields=("product", "content_hash"), name="catalog_product_image_hash_unique"),
            models.UniqueConstraint(fields=("product",), condition=models.Q(is_primary=True), name="catalog_product_one_primary_image"),
        ]

    def clean(self):
        super().clean()
        if self.size_bytes != len(self.image or b""):
            raise ValidationError({"size_bytes": "Image size metadata is invalid."})
        if not self.image or self.width < 1 or self.height < 1:
            raise ValidationError("A non-empty image with valid dimensions is required.")
        self.alt_text = self.alt_text.strip()[:160]

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class ProductVariant(UUIDTimeStampedModel):
    """A named option for a variant-based product; product fields remain canonical."""

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="variants",
    )
    name = models.CharField(max_length=80)
    sku = models.CharField(max_length=64, null=True, blank=True, default=None)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                "product",
                name="catalog_variant_product_name_ci_unique",
            )
            ,models.UniqueConstraint(
                fields=("product", "sku"),
                condition=models.Q(sku__isnull=False),
                name="catalog_variant_product_sku_unique",
            )
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        self.name = self.name.strip()
        if not self.name:
            raise ValidationError({"name": "A variant name is required."})
        if self.product_id and not self.product.has_variants:
            raise ValidationError(
                {"product": "Variants require a product with has_variants=True."}
            )
        self.sku = self.sku.strip().upper() or None if self.sku is not None else None
        if self.sku:
            product_sku = Product.objects.filter(store_id=self.product.store_id, sku=self.sku).exclude(pk=self.product_id).exists()
            variant_sku = ProductVariant.objects.filter(product__store_id=self.product.store_id, sku=self.sku).exclude(pk=self.pk).exists()
            if product_sku or variant_sku:
                raise ValidationError({"sku": "This SKU is already used in the store."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
