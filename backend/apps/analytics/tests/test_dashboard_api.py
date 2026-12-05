from datetime import date, datetime, time, timedelta
from decimal import Decimal
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.analytics.services.products import summarize_product_performance
from apps.analytics.services.sales import summarize_base_delivered_sales
from apps.catalog.models import Product
from apps.customers.models import Customer
from apps.expenses.models import Expense
from apps.inventory.models import StockUnit
from apps.orders.models import OrderItem, OrderStatusEvent, SalesOrder
from apps.profit.services.period_profit import summarize_period_profit
from tests.factories import FactoryContext, create_store_graph


class DashboardSummaryApiTests(APITestCase):
    def setUp(self):
        self.graph = create_store_graph(FactoryContext(namespace="dashboard-api"))
        self.tz = ZoneInfo("Asia/Dhaka")
        self.product = Product.objects.create(store=self.graph.store, name="Dashboard Product", selling_price=Decimal("100.00"), unit_cost=Decimal("40.00"))
        StockUnit.objects.create(store=self.graph.store, product=self.product, quantity_on_hand=2, low_stock_threshold=2)
        self.url = reverse("dashboard-summary")

    def test_composed_values_match_component_services(self):
        delivered_at = datetime(2026, 1, 10, 9, tzinfo=self.tz)
        order = SalesOrder.objects.create(store=self.graph.store, status=SalesOrder.Status.DELIVERED, order_discount=Decimal("10.00"), seller_delivery_cost=Decimal("15.00"))
        OrderItem.objects.create(order=order, product=self.product, product_name_snapshot=self.product.name, quantity=2, selling_price_snapshot=Decimal("100.00"), unit_cost_snapshot=Decimal("40.00"), discount_allocation=Decimal("10.00"))
        event = OrderStatusEvent.objects.create(order=order, from_status=SalesOrder.Status.SHIPPED, to_status=SalesOrder.Status.DELIVERED, initiated_by=self.graph.owner)
        OrderStatusEvent.objects.filter(pk=event.pk).update(occurred_at=delivered_at)
        Expense.objects.create(store=self.graph.store, recorded_by=self.graph.owner, description="Dashboard expense", category="Packaging", amount=Decimal("20.00"), incurred_on=date(2026, 1, 15))
        token = Token.objects.create(user=self.graph.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.get(f"{self.url}?{urlencode({'start_date': '2026-01-01', 'end_date': '2026-01-31'})}")
        period_start = datetime.combine(date(2026, 1, 1), time.min, tzinfo=self.tz)
        period_end = datetime.combine(date(2026, 2, 1), time.min, tzinfo=self.tz)
        sales = summarize_base_delivered_sales(store=self.graph.store, period_start=period_start, period_end=period_end)
        products = summarize_product_performance(store=self.graph.store, period_start=period_start, period_end=period_end)
        profit = summarize_period_profit(store=self.graph.store, start_date=date(2026, 1, 1), end_date=date(2026, 1, 31))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["sales"]["totals"]["delivered_net_sales_before_reversals"], f"{sales.delivered_net_sales_before_reversals:.2f}")
        self.assertEqual(response.data["products"]["products"][0]["delivered_gross_sales"], f"{products.products[0].delivered_gross_sales:.2f}")
        self.assertEqual(response.data["profit"]["estimated_operational_profit"], f"{profit.estimated_operational_profit:.2f}")
        self.assertEqual(response.data["inventory"]["low_stock_count"], 1)

    def test_visual_payload_is_period_scoped_and_reconciles_with_sales(self):
        delivered_at = datetime(2026, 1, 12, 9, tzinfo=self.tz)
        order = SalesOrder.objects.create(
            store=self.graph.store,
            status=SalesOrder.Status.DELIVERED,
            order_discount=Decimal("5.00"),
        )
        OrderItem.objects.create(
            order=order,
            product=self.product,
            product_name_snapshot=self.product.name,
            quantity=2,
            selling_price_snapshot=Decimal("100.00"),
            unit_cost_snapshot=Decimal("40.00"),
            discount_allocation=Decimal("5.00"),
        )
        event = OrderStatusEvent.objects.create(
            order=order,
            from_status=SalesOrder.Status.SHIPPED,
            to_status=SalesOrder.Status.DELIVERED,
            initiated_by=self.graph.owner,
        )
        SalesOrder.objects.filter(pk=order.pk).update(created_at=delivered_at)
        OrderStatusEvent.objects.filter(pk=event.pk).update(occurred_at=delivered_at)
        token = Token.objects.create(user=self.graph.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        response = self.client.get(
            f"{self.url}?{urlencode({'start_date': '2026-01-01', 'end_date': '2026-01-31'})}"
        )

        self.assertEqual(response.status_code, 200)
        visuals = response.data["visuals"]
        self.assertEqual(len(visuals["daily_trend"]), 31)
        self.assertEqual(visuals["daily_trend"][11]["date"], "2026-01-12")
        self.assertEqual(visuals["daily_trend"][11]["revenue"], "195.00")
        self.assertEqual(visuals["status_distribution"][4], {"status": "DELIVERED", "count": 1})
        self.assertEqual(visuals["top_products"][0]["delivered_units"], 2)

    def test_customer_growth_distinguishes_prior_repeat_buyer_and_zero_stock_without_threshold(self):
        returning = Customer.objects.create(store=self.graph.store, display_name="Returning buyer")
        prior_order = SalesOrder.objects.create(
            store=self.graph.store,
            customer=returning,
            status=SalesOrder.Status.DELIVERED,
        )
        OrderItem.objects.create(
            order=prior_order,
            product=self.product,
            product_name_snapshot=self.product.name,
            quantity=1,
            selling_price_snapshot=Decimal("100.00"),
        )
        prior_event = OrderStatusEvent.objects.create(
            order=prior_order,
            from_status=SalesOrder.Status.SHIPPED,
            to_status=SalesOrder.Status.DELIVERED,
            initiated_by=self.graph.owner,
        )
        OrderStatusEvent.objects.filter(pk=prior_event.pk).update(
            occurred_at=datetime(2025, 12, 31, 9, tzinfo=self.tz)
        )
        current_order = SalesOrder.objects.create(
            store=self.graph.store,
            customer=returning,
            status=SalesOrder.Status.DELIVERED,
        )
        OrderItem.objects.create(
            order=current_order,
            product=self.product,
            product_name_snapshot=self.product.name,
            quantity=1,
            selling_price_snapshot=Decimal("100.00"),
        )
        current_event = OrderStatusEvent.objects.create(
            order=current_order,
            from_status=SalesOrder.Status.SHIPPED,
            to_status=SalesOrder.Status.DELIVERED,
            initiated_by=self.graph.owner,
        )
        OrderStatusEvent.objects.filter(pk=current_event.pk).update(
            occurred_at=datetime(2026, 1, 10, 9, tzinfo=self.tz)
        )
        StockUnit.objects.create(
            store=self.graph.store,
            product=Product.objects.create(
                store=self.graph.store,
                name="Unconfigured empty",
                selling_price=Decimal("40.00"),
            ),
            quantity_on_hand=0,
            low_stock_threshold=None,
        )
        token = Token.objects.create(user=self.graph.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        response = self.client.get(
            f"{self.url}?{urlencode({'start_date': '2026-01-01', 'end_date': '2026-01-31'})}"
        )

        self.assertEqual(response.status_code, 200)
        growth = response.data["visuals"]["customer_growth"]
        self.assertEqual(growth["first_time_purchasers"], 0)
        self.assertEqual(growth["repeat_purchasers"], 1)
        health = response.data["visuals"]["inventory_health"]
        self.assertEqual(health["out_of_stock"], 1)
        self.assertEqual(health["unconfigured"], 0)
