from io import BytesIO
from decimal import Decimal
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, override_settings
from PIL import Image

from apps.accounts.models import Account, Store
from apps.catalog.models import Product, ProductImage
from apps.catalog.synthetic_catalogue import (
    CATEGORY_BY_PRODUCT,
    category_for_product,
    render_representative_png,
)
from core.management.commands.seed_rupkotha_data import CATEGORIES, PRODUCT_NAMES


def png_bytes(color):
    stream = BytesIO()
    Image.new("RGB", (720, 480), color).save(stream, format="PNG")
    return stream.getvalue()


@override_settings(DEBUG=True)
class SyntheticCatalogueTests(TestCase):
    def test_family_mapping_and_renderer_are_deterministic_and_semantic(self):
        self.assertEqual(len(CATEGORY_BY_PRODUCT), 20)
        for base in PRODUCT_NAMES:
            self.assertIsNotNone(category_for_product(base))
            self.assertEqual(category_for_product(f"{base} 4"), category_for_product(base))
            first = render_representative_png(base)
            second = render_representative_png(base)
            self.assertEqual(first, second)
            with Image.open(BytesIO(first[0])) as image:
                self.assertEqual(image.size, (960, 640))

    def test_command_requires_exact_local_database(self):
        with patch.dict(connection.settings_dict, {"NAME": "selleros_prod", "HOST": "127.0.0.1"}):
            with self.assertRaisesMessage(CommandError, "selleros_dev"):
                call_command("correct_synthetic_catalogue", "--dry-run")

    def test_apply_updates_only_scoped_rows_and_is_idempotent(self):
        owner = Account.objects.create_user("moniraislam793@gmail.com", "catalog-test-password-123")
        store = Store.objects.create(owner=owner, name="Rupkotha", timezone="Asia/Dhaka", currency_code="BDT")
        for index in range(80):
            base = PRODUCT_NAMES[index % 20]
            suffix = f" {index // 20 + 1}" if index >= 20 else ""
            product = Product.objects.create(
                store=store,
                name=f"{base}{suffix}",
                sku=f"RUP-SYN-P-{index + 1:03d}",
                category=CATEGORIES[index % len(CATEGORIES)],
                selling_price=Decimal("100.00"),
            )
            ProductImage.objects.create(
                product=product,
                image=png_bytes((index, 100, 180)),
                mime_type="image/png",
                size_bytes=len(png_bytes((index, 100, 180))),
                width=720,
                height=480,
                content_hash=__import__("hashlib").sha256(png_bytes((index, 100, 180))).hexdigest(),
                alt_text=product.name,
                is_primary=True,
            )
        aloe = Product.objects.get(store=store, sku="RUP-SYN-P-018")
        user_upload = SimpleUploadedFile("aloe.webp", png_bytes((12, 220, 90)), content_type="image/png")
        from apps.catalog.image_uploads import normalize_product_image
        preserved = normalize_product_image(user_upload)
        ProductImage.objects.create(product=aloe, is_primary=False, display_order=1, alt_text="user upload", **preserved)
        original_user_hash = ProductImage.objects.get(product=aloe, display_order=1).content_hash

        with patch.dict(connection.settings_dict, {"NAME": "selleros_dev", "HOST": "127.0.0.1"}):
            call_command("correct_synthetic_catalogue", "--apply", "--confirm-local", "--rollback-path", "backend/var/catalogue-correction/test-rollback.json")
            call_command("correct_synthetic_catalogue", "--dry-run")

        self.assertEqual(ProductImage.objects.filter(product__store=store).count(), 81)
        self.assertEqual(ProductImage.objects.filter(product__store=store, is_primary=True).count(), 80)
        self.assertEqual(ProductImage.objects.filter(product__store=store).values("content_hash").distinct().count(), 81)
        self.assertEqual(ProductImage.objects.get(product=aloe, display_order=1).content_hash, original_user_hash)
        self.assertEqual(sum(p.category != category_for_product(p.name) for p in Product.objects.filter(store=store)), 0)
