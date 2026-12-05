from io import BytesIO
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.catalog.models import Product, ProductImage
from tests.factories import FactoryContext, create_store_graph


def image_file(name="product.png", color=(40, 120, 200)):
    stream = BytesIO(); Image.new("RGB", (32, 24), color).save(stream, format="PNG")
    return SimpleUploadedFile(name, stream.getvalue(), content_type="image/png")


class ProductImageApiTests(APITestCase):
    def setUp(self):
        self.graph = create_store_graph(FactoryContext(namespace="product-image"))
        self.foreign_graph = create_store_graph(FactoryContext(namespace="product-image-foreign"))
        self.product = Product.objects.create(store=self.graph.store, name="Pouch", selling_price=Decimal("100.00"))
        self.foreign = Product.objects.create(store=self.foreign_graph.store, name="Other", selling_price=Decimal("100.00"))
        token = Token.objects.create(user=self.graph.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_upload_content_and_metadata_are_store_scoped(self):
        response = self.client.post(reverse("product-image-list", args=[self.product.id]), {"image": image_file()}, format="multipart")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["is_primary"])
        image_id = response.data["id"]
        content = self.client.get(
            reverse("product-image-content", args=[self.product.id, image_id]),
            HTTP_ACCEPT="image/webp,image/*;q=0.8",
        )
        self.assertEqual(content.status_code, 200)
        self.assertEqual(content["Content-Type"], "image/webp")
        foreign = self.client.get(reverse("product-image-content", args=[self.foreign.id, image_id]))
        self.assertEqual(foreign.status_code, 404)

    def test_five_image_limit_is_enforced(self):
        for index in range(5):
            response = self.client.post(reverse("product-image-list", args=[self.product.id]), {"image": image_file(f"{index}.png", (index * 20, 100, 120))}, format="multipart")
            self.assertEqual(response.status_code, 201)
        response = self.client.post(reverse("product-image-list", args=[self.product.id]), {"image": image_file("six.png", (200, 10, 20))}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ProductImage.objects.filter(product=self.product).count(), 5)

    def test_duplicate_upload_is_idempotent_even_when_gallery_is_full(self):
        for index in range(5):
            response = self.client.post(
                reverse("product-image-list", args=[self.product.id]),
                {"image": image_file(f"full-{index}.png", (index * 20, 100, 120))},
                format="multipart",
            )
            self.assertEqual(response.status_code, 201)
        duplicate = self.client.post(
            reverse("product-image-list", args=[self.product.id]),
            {"image": image_file("full-duplicate.png", (0, 100, 120))},
            format="multipart",
        )
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(ProductImage.objects.filter(product=self.product).count(), 5)

    def test_primary_switch_delete_and_duplicate_upload_preserve_gallery_invariants(self):
        first = self.client.post(
            reverse("product-image-list", args=[self.product.id]),
            {"image": image_file("first.png", (20, 40, 60))},
            format="multipart",
        )
        second = self.client.post(
            reverse("product-image-list", args=[self.product.id]),
            {"image": image_file("second.png", (80, 100, 120))},
            format="multipart",
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        first_id, second_id = first.data["id"], second.data["id"]

        promoted = self.client.patch(
            reverse("product-image-detail", args=[self.product.id, second_id]),
            {"is_primary": True},
            format="json",
        )
        self.assertEqual(promoted.status_code, 200)
        self.assertEqual(ProductImage.objects.filter(product=self.product, is_primary=True).count(), 1)
        self.assertEqual(str(ProductImage.objects.get(product=self.product, is_primary=True).pk), str(second_id))

        duplicate = self.client.post(
            reverse("product-image-list", args=[self.product.id]),
            {"image": image_file("same-bytes.png", (20, 40, 60))},
            format="multipart",
        )
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(ProductImage.objects.filter(product=self.product).count(), 2)

        deleted = self.client.delete(
            reverse("product-image-detail", args=[self.product.id, second_id])
        )
        self.assertEqual(deleted.status_code, 204)
        remaining = ProductImage.objects.get(product=self.product)
        self.assertTrue(remaining.is_primary)
        self.assertEqual(str(remaining.pk), str(first_id))

    def test_primary_image_cannot_be_demoted_without_replacement(self):
        uploaded = self.client.post(
            reverse("product-image-list", args=[self.product.id]),
            {"image": image_file()},
            format="multipart",
        )
        response = self.client.patch(
            reverse("product-image-detail", args=[self.product.id, uploaded.data["id"]]),
            {"is_primary": False},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("is_primary", response.data["error"]["details"])

    def test_replace_is_atomic_and_keeps_primary_slot(self):
        uploaded = self.client.post(
            reverse("product-image-list", args=[self.product.id]),
            {"image": image_file("replace.png", (12, 24, 36))},
            format="multipart",
        )
        image_id = uploaded.data["id"]
        old_hash = ProductImage.objects.get(pk=image_id).content_hash
        replaced = self.client.put(
            reverse("product-image-detail", args=[self.product.id, image_id]),
            {"image": image_file("replacement.png", (200, 100, 40))},
            format="multipart",
        )
        self.assertEqual(replaced.status_code, 200)
        saved = ProductImage.objects.get(pk=image_id)
        self.assertTrue(saved.is_primary)
        self.assertNotEqual(saved.content_hash, old_hash)
        duplicate = self.client.post(
            reverse("product-image-list", args=[self.product.id]),
            {"image": image_file("replacement-copy.png", (200, 100, 40))},
            format="multipart",
        )
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(ProductImage.objects.filter(product=self.product).count(), 1)
