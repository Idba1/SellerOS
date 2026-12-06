from datetime import date, datetime
from decimal import Decimal
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.catalog.models import Product
from apps.expenses.models import Expense
from apps.inventory.models import StockUnit
from apps.orders.models import OrderItem, OrderStatusEvent, SalesOrder
from tests.factories import FactoryContext, create_store_graph


class AdvisorSummaryApiTests(APITestCase):
    def setUp(self):
        self.graph_a = create_store_graph(FactoryContext(namespace="advisor-api-a"))
        self.graph_b = create_store_graph(FactoryContext(namespace="advisor-api-b"))
        self.tz = ZoneInfo("Asia/Dhaka")
        self.url = reverse("advisor-summary")
        self.product_a = Product.objects.create(
            store=self.graph_a.store,
            name="Advisor API Tote",
            selling_price=Decimal("100.00"),
            unit_cost=Decimal("40.00"),
        )
        StockUnit.objects.create(
            store=self.graph_a.store,
            product=self.product_a,
            quantity_on_hand=2,
            low_stock_threshold=2,
        )
        self.product_b = Product.objects.create(
            store=self.graph_b.store,
            name="Foreign Advisor Product",
            selling_price=Decimal("100.00"),
        )
        self._add_delivered_evidence()

    def _add_delivered_evidence(self):
        order = SalesOrder.objects.create(
            store=self.graph_a.store,
            status=SalesOrder.Status.DELIVERED,
            order_discount=Decimal("10.00"),
            seller_delivery_cost=Decimal("15.00"),
            delivered_at=datetime(2026, 1, 10, 9, tzinfo=self.tz),
        )
        OrderItem.objects.create(
            order=order,
            product=self.product_a,
            product_name_snapshot=self.product_a.name,
            quantity=2,
            selling_price_snapshot=Decimal("100.00"),
            unit_cost_snapshot=Decimal("40.00"),
            discount_allocation=Decimal("10.00"),
        )
        event = OrderStatusEvent.objects.create(
            order=order,
            from_status=SalesOrder.Status.SHIPPED,
            to_status=SalesOrder.Status.DELIVERED,
            initiated_by=self.graph_a.owner,
        )
        OrderStatusEvent.objects.filter(pk=event.pk).update(
            occurred_at=datetime(2026, 1, 10, 9, tzinfo=self.tz)
        )
        Expense.objects.create(
            store=self.graph_a.store,
            recorded_by=self.graph_a.owner,
            description="Synthetic packaging",
            category="Packaging",
            amount=Decimal("20.00"),
            incurred_on=date(2026, 1, 15),
        )

    def authenticate(self, account):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=account).key}"
        )

    def test_same_store_summary_is_deterministic_grounded_and_not_a_forecast(self):
        self.authenticate(self.graph_a.owner)
        query = urlencode(
            {
                "start_date": "2026-01-01",
                "end_date": "2026-01-31",
                "product_id": str(self.product_a.pk),
            }
        )

        response = self.client.get(f"{self.url}?{query}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["state"], "grounded")
        self.assertEqual(response.data["provider_state"], "disabled")
        self.assertEqual(response.data["method"], "deterministic_evidence_templates_v1")
        self.assertIn("BDT 190.00", response.data["explanation"])
        self.assertIn("BDT 75.00", response.data["explanation"])
        self.assertNotIn("forecast", response.data["explanation"].casefold())
        self.assertNotIn("Foreign Advisor Product", str(response.data))
        self.assertIn(
            "/api/v1/analytics/sales-summary/",
            [item["source_endpoint"] for item in response.data["evidence"]],
        )
        self.assertEqual(response.data["metrics"]["revenue_bdt"], "190.00")
        self.assertEqual(response.data["metrics"]["expenses_bdt"], "20.00")
        self.assertEqual(response.data["metrics"]["estimated_profit_bdt"], "75.00")
        self.assertEqual(response.data["expense_categories"][0]["category"], "Packaging")
        self.assertEqual(response.data["product_findings"][0]["product_name"], "Advisor API Tote")
        self.assertTrue(response.data["charts"])

    def test_foreign_product_is_not_found_and_bad_queries_are_rejected(self):
        self.authenticate(self.graph_a.owner)
        base = "start_date=2026-01-01&end_date=2026-01-31"
        foreign = self.client.get(f"{self.url}?{base}&product_id={self.product_b.pk}")
        invalid = self.client.get(f"{self.url}?{base}&product_id=bad-id")
        unknown = self.client.get(f"{self.url}?{base}&store_id={self.graph_b.store.pk}")

        self.assertEqual(foreign.status_code, 404)
        self.assertNotIn(str(self.product_b.pk), str(foreign.data))
        self.assertNotIn(self.product_b.name, str(foreign.data))
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("product_id", invalid.data["error"]["details"])
        self.assertEqual(unknown.status_code, 400)
        self.assertIn("store_id", unknown.data["error"]["details"])

    def test_authentication_is_required(self):
        response = self.client.get(
            f"{self.url}?start_date=2026-01-01&end_date=2026-01-31"
        )
        self.assertEqual(response.status_code, 401)
