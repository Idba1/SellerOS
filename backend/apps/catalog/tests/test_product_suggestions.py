from datetime import datetime, timezone
from decimal import Decimal

from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.catalog.models import Product
from apps.inventory.models import StockUnit
from apps.orders.models import OrderItem, SalesOrder
from tests.factories import FactoryContext, create_store_graph


class ProductSuggestionsApiTests(APITestCase):
    def setUp(self):
        self.graph_a = create_store_graph(FactoryContext(namespace="suggestion-a"))
        self.graph_b = create_store_graph(FactoryContext(namespace="suggestion-b"))
        self.graph_empty = create_store_graph(FactoryContext(namespace="suggestion-empty"))
        self.url = reverse("product-suggestions")
        self.alpha = self.create_product(self.graph_a.store, "Alpha")
        self.beta = self.create_product(self.graph_a.store, "Beta")
        self.hidden = self.create_product(self.graph_a.store, "Hidden", active=False)
        self.out = self.create_product(self.graph_a.store, "Out")
        self.foreign = self.create_product(self.graph_b.store, "Foreign")
        self.set_stock(self.alpha, 6)
        self.set_stock(self.beta, 4)
        self.set_stock(self.hidden, 9)
        self.set_stock(self.out, 0)
        self.set_stock(self.foreign, 10)
        self.add_delivered_line(self.graph_a.store, self.alpha, quantity=3)
        self.add_delivered_line(self.graph_a.store, self.beta, quantity=3)
        self.add_delivered_line(self.graph_a.store, self.hidden, quantity=9)
        self.add_delivered_line(self.graph_a.store, self.out, quantity=8)
        self.add_delivered_line(self.graph_b.store, self.foreign, quantity=99)

    @staticmethod
    def create_product(store, name, active=True):
        return Product.objects.create(
            store=store,
            name=name,
            selling_price=Decimal("100.00"),
            is_active=active,
        )

    @staticmethod
    def set_stock(product, quantity):
        StockUnit.objects.create(
            store=product.store, product=product, quantity_on_hand=quantity
        )

    @staticmethod
    def add_delivered_line(store, product, quantity):
        order = SalesOrder.objects.create(
            store=store,
            status=SalesOrder.Status.DELIVERED,
            delivered_at=datetime(2026, 6, 1, tzinfo=timezone.utc),
        )
        return OrderItem.objects.create(
            order=order,
            product=product,
            product_name_snapshot=product.name,
            quantity=quantity,
            selling_price_snapshot=Decimal("100.00"),
        )

    def authenticate(self, account):
        token = Token.objects.create(user=account)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_suggestions_are_store_scoped_available_and_deterministically_tied(self):
        self.authenticate(self.graph_a.owner)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["result_state"], "available")
        self.assertEqual(response.data["method"], "delivered_product_popularity_baseline_v1")
        self.assertEqual(response.data["model_state"], "no_qualified_in_domain_artifact")
        self.assertEqual(
            [row["product_name"] for row in response.data["suggestions"]],
            ["Alpha", "Beta"],
        )
        self.assertEqual([row["rank"] for row in response.data["suggestions"]], [1, 2])
        self.assertNotIn("Hidden", str(response.data))
        self.assertNotIn("Out", str(response.data))
        self.assertNotIn("Foreign", str(response.data))

    def test_no_eligible_history_is_explicit_and_request_creates_no_records(self):
        self.authenticate(self.graph_empty.owner)
        before = {
            "products": Product.objects.count(),
            "stock": StockUnit.objects.count(),
            "lines": OrderItem.objects.count(),
            "orders": SalesOrder.objects.count(),
        }
        response = self.client.get(self.url)
        after = {
            "products": Product.objects.count(),
            "stock": StockUnit.objects.count(),
            "lines": OrderItem.objects.count(),
            "orders": SalesOrder.objects.count(),
        }
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["result_state"], "unavailable")
        self.assertEqual(response.data["unavailable_reason"], "no_eligible_delivered_order_evidence")
        self.assertEqual(response.data["suggestions"], [])
        self.assertEqual(before, after)

    def test_unauthenticated_and_unknown_query_are_rejected(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.authenticate(self.graph_a.staff)
        response = self.client.get(f"{self.url}?store_id={self.graph_b.store.id}")
        self.assertEqual(response.status_code, 400)
        self.assertIn("store_id", response.data["error"]["details"])
