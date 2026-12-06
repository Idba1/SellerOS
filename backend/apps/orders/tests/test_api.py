from datetime import datetime, timezone
from decimal import Decimal

from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.catalog.models import Product, ProductVariant
from apps.customers.models import Customer
from apps.orders.models import OrderItem, SalesOrder
from apps.inventory.models import StockUnit
from tests.factories import FactoryContext, create_store_graph


class OrderReadApiTests(APITestCase):
    def setUp(self):
        self.graph_a = create_store_graph(FactoryContext(namespace="order-api-a"))
        self.graph_b = create_store_graph(FactoryContext(namespace="order-api-b"))
        self.customer_a = Customer.objects.create(
            store=self.graph_a.store, display_name="Synthetic Buyer A"
        )
        self.customer_b = Customer.objects.create(
            store=self.graph_b.store, display_name="Synthetic Buyer B"
        )
        self.product_a = Product.objects.create(
            store=self.graph_a.store,
            name="Order API Product A",
            selling_price=Decimal("100.00"),
            unit_cost=Decimal("20.00"),
        )
        self.product_b = Product.objects.create(
            store=self.graph_b.store,
            name="Order API Product B",
            selling_price=Decimal("100.00"),
            unit_cost=Decimal("20.00"),
        )
        self.pending = self.create_order(
            store=self.graph_a.store,
            customer=self.customer_a,
            product=self.product_a,
            status=SalesOrder.Status.PENDING,
            created_at=datetime(2026, 1, 10, tzinfo=timezone.utc),
        )
        self.delivered = self.create_order(
            store=self.graph_a.store,
            customer=self.customer_a,
            product=self.product_a,
            status=SalesOrder.Status.DELIVERED,
            created_at=datetime(2026, 1, 20, tzinfo=timezone.utc),
            delivered_at=datetime(2026, 1, 21, tzinfo=timezone.utc),
        )
        self.foreign = self.create_order(
            store=self.graph_b.store,
            customer=self.customer_b,
            product=self.product_b,
            status=SalesOrder.Status.DELIVERED,
            created_at=datetime(2026, 1, 25, tzinfo=timezone.utc),
        )
        self.list_url = reverse("order-list")

    @staticmethod
    def create_order(*, store, customer, product, status, created_at, delivered_at=None):
        order = SalesOrder.objects.create(
            store=store,
            customer=customer,
            status=status,
            delivered_at=delivered_at,
            order_discount=Decimal("5.00"),
        )
        OrderItem.objects.create(
            order=order,
            product=product,
            product_name_snapshot=product.name,
            quantity=1,
            selling_price_snapshot=Decimal("100.00"),
            unit_cost_snapshot=Decimal("20.00"),
            discount_allocation=Decimal("5.00"),
        )
        SalesOrder.objects.filter(pk=order.pk).update(created_at=created_at)
        order.refresh_from_db()
        return order

    def authenticate(self, account):
        token = Token.objects.create(user=account)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_list_is_paginated_filtered_by_status_date_and_store(self):
        self.authenticate(self.graph_a.owner)

        response = self.client.get(
            f"{self.list_url}?status=DELIVERED&created_from=2026-01-15&created_to=2026-01-22&page_size=1"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        row = response.data["results"][0]
        self.assertEqual(row["id"], str(self.delivered.pk))
        self.assertEqual(row["customer_display_name"], "Synthetic Buyer A")
        self.assertEqual(row["status"], SalesOrder.Status.DELIVERED)
        self.assertNotIn("store", row)
        self.assertNotIn(str(self.foreign.pk), str(response.data))

    def test_list_search_matches_customer_or_external_reference(self):
        self.pending.external_order_reference = "MARKET-1001"
        self.pending.save(update_fields={"external_order_reference"})
        self.authenticate(self.graph_a.owner)

        customer_response = self.client.get(f"{self.list_url}?search=Buyer A")
        reference_response = self.client.get(f"{self.list_url}?search=MARKET-1001")

        self.assertEqual(customer_response.status_code, 200)
        self.assertEqual(customer_response.data["count"], 2)
        self.assertEqual(
            {row["id"] for row in customer_response.data["results"]},
            {str(self.pending.pk), str(self.delivered.pk)},
        )
        self.assertEqual(reference_response.status_code, 200)
        self.assertEqual(reference_response.data["count"], 1)
        self.assertEqual(reference_response.data["results"][0]["id"], str(self.pending.pk))

    def test_active_staff_can_read_same_store_detail_with_item_snapshots(self):
        self.authenticate(self.graph_a.staff)

        response = self.client.get(reverse("order-detail", args=[self.delivered.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], str(self.delivered.pk))
        self.assertEqual(response.data["items"][0]["product_name_snapshot"], "Order API Product A")
        self.assertEqual(response.data["items"][0]["selling_price_snapshot"], "100.00")
        self.assertNotIn("store", response.data)

    def test_foreign_detail_is_not_found_without_data_disclosure(self):
        self.authenticate(self.graph_a.owner)

        response = self.client.get(reverse("order-detail", args=[self.foreign.pk]))

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "not_found")
        self.assertNotIn(str(self.foreign.pk), str(response.data))
        self.assertNotIn("Synthetic Buyer B", str(response.data))

    def test_query_and_authentication_validation_fail_closed(self):
        unauthenticated = self.client.get(self.list_url)
        self.assertEqual(unauthenticated.status_code, 401)
        self.assertEqual(unauthenticated.data["error"]["code"], "not_authenticated")

        self.authenticate(self.graph_a.owner)
        cases = (
            (f"{self.list_url}?status=UNKNOWN", "status"),
            (f"{self.list_url}?created_from=01-20-2026", "created_from"),
            (
                f"{self.list_url}?created_from=2026-02-01&created_to=2026-01-01",
                "created_to",
            ),
            (f"{self.list_url}?store_id={self.graph_b.store.pk}", "store_id"),
        )
        for url, field in cases:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["error"]["code"], "validation_error")
                self.assertIn(field, response.data["error"]["details"])

    def test_owner_can_create_confirmed_order_and_stock_is_deducted(self):
        StockUnit.objects.create(
            store=self.graph_a.store,
            product=self.product_a,
            quantity_on_hand=3,
        )
        self.authenticate(self.graph_a.owner)

        response = self.client.post(
            self.list_url,
            {
                "customer_id": str(self.customer_a.pk),
                "items": [{"product_id": str(self.product_a.pk), "quantity": 2}],
                "order_discount": "5.00",
                "order_channel": SalesOrder.Channel.WHATSAPP,
                "payment_method": SalesOrder.PaymentMethod.CASH_ON_DELIVERY,
                "payment_status": SalesOrder.PaymentStatus.PAID,
                "external_order_reference": " DEMO-ORDER-1 ",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], SalesOrder.Status.CONFIRMED)
        self.assertEqual(response.data["order_channel"], SalesOrder.Channel.WHATSAPP)
        self.assertEqual(response.data["payment_method"], SalesOrder.PaymentMethod.CASH_ON_DELIVERY)
        self.assertEqual(response.data["payment_status"], SalesOrder.PaymentStatus.PAID)
        self.assertEqual(response.data["external_order_reference"], "DEMO-ORDER-1")
        self.assertEqual(response.data["items"][0]["quantity"], 2)
        stock = StockUnit.objects.get(store=self.graph_a.store, product=self.product_a)
        self.assertEqual(stock.quantity_on_hand, 1)

    def test_order_options_only_include_active_positive_stock_and_store_variants(self):
        StockUnit.objects.create(store=self.graph_a.store, product=self.product_a, quantity_on_hand=3)
        inactive = Product.objects.create(
            store=self.graph_a.store,
            name="Inactive order option",
            selling_price=Decimal("50.00"),
            is_active=False,
        )
        StockUnit.objects.create(store=self.graph_a.store, product=inactive, quantity_on_hand=9)
        out_of_stock = Product.objects.create(
            store=self.graph_a.store,
            name="Out of stock order option",
            selling_price=Decimal("50.00"),
        )
        StockUnit.objects.create(store=self.graph_a.store, product=out_of_stock, quantity_on_hand=0)
        variant_product = Product.objects.create(
            store=self.graph_a.store,
            name="Variant order option",
            selling_price=Decimal("75.00"),
            has_variants=True,
        )
        active_variant = ProductVariant.objects.create(product=variant_product, name="Blue", sku="BLUE-1")
        inactive_variant = ProductVariant.objects.create(product=variant_product, name="Red", sku="RED-1", is_active=False)
        StockUnit.objects.create(store=self.graph_a.store, product=variant_product, variant=active_variant, quantity_on_hand=2)
        StockUnit.objects.create(store=self.graph_a.store, product=variant_product, variant=inactive_variant, quantity_on_hand=8)

        self.authenticate(self.graph_a.owner)
        response = self.client.get(reverse("order-product-options"), {"page_size": 100})

        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["name"] for row in response.data["results"]], ["Order API Product A", "Variant order option"])
        variant_row = response.data["results"][1]
        self.assertEqual(variant_row["stock_options"][0]["variant_name"], "Blue")
        self.assertEqual(variant_row["stock_options"][0]["available_quantity"], 2)
        self.assertNotIn(str(inactive.pk), str(response.data))
        self.assertNotIn(str(out_of_stock.pk), str(response.data))
        self.assertNotIn(str(self.foreign.pk), str(response.data))

        search_response = self.client.get(reverse("order-product-options"), {"search": "blue-1"})
        self.assertEqual(search_response.status_code, 200)
        self.assertEqual(search_response.data["count"], 1)
        self.assertEqual(search_response.data["results"][0]["id"], str(variant_product.pk))
