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
        content = self.client.get(reverse("product-image-content", args=[self.product.id, image_id]))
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
