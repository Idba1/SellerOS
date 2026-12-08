from decimal import Decimal

from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.catalog.models import Product
from apps.inventory.models import StockUnit
from apps.orders.models import OrderCorrection, OrderItem, SalesOrder
from tests.factories import FactoryContext, create_store_graph


class FinalOrderWorkflowTests(APITestCase):
    def setUp(self):
        self.graph = create_store_graph(FactoryContext(namespace="final-order-workflows"))
        self.product = Product.objects.create(
            store=self.graph.store,
            name="Workflow Product",
            sku="WF-1",
            selling_price=Decimal("1200.00"),
            unit_cost=Decimal("600.00"),
        )
        self.product_b = Product.objects.create(
            store=self.graph.store,
            name="Workflow Product B",
            sku="WF-2",
            selling_price=Decimal("500.00"),
            unit_cost=Decimal("250.00"),
        )
        StockUnit.objects.create(store=self.graph.store, product=self.product, quantity_on_hand=5)
        StockUnit.objects.create(store=self.graph.store, product=self.product_b, quantity_on_hand=5)
        token = Token.objects.create(user=self.graph.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_create_totals_invoice_and_pdf_are_server_derived(self):
        response = self.client.post(
            reverse("order-list"),
            {
                "items": [
                    {"product_id": str(self.product.pk), "quantity": 2},
                    {"product_id": str(self.product_b.pk), "quantity": 1},
                ],
                "order_discount": "100.00",
                "customer_delivery_charge": "80.00",
                "seller_delivery_cost": "60.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["merchandise_subtotal"], "2900.00")
        self.assertEqual(response.data["net_merchandise"], "2800.00")
        self.assertEqual(response.data["customer_payable"], "2880.00")
        order_id = response.data["id"]

        invoice = self.client.get(reverse("order-invoice", args=[order_id]))
        self.assertEqual(invoice.status_code, 200)
        self.assertEqual(invoice.data["totals"]["customer_payable"], "2880.00")
        self.assertNotIn("seller_delivery_cost", invoice.data["totals"])
        self.assertEqual(sum(Decimal(item["line_total"]) for item in invoice.data["items"]), Decimal("2800.00"))
        self.assertEqual(StockUnit.objects.get(product=self.product).quantity_on_hand, 3)
        self.assertEqual(StockUnit.objects.get(product=self.product_b).quantity_on_hand, 4)

        pdf = self.client.get(reverse("order-invoice-pdf", args=[order_id]))
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-1.4"))
        self.assertIn(b"INVOICE", pdf.content)
        self.assertIn(b"AMOUNT DUE", pdf.content)
        self.assertIn(b"BDT 2,880.00", pdf.content)
        negotiated_pdf = self.client.get(
            reverse("order-invoice-pdf", args=[order_id]),
            HTTP_ACCEPT="application/pdf",
        )
        self.assertEqual(negotiated_pdf.status_code, 200)
        self.assertTrue(negotiated_pdf.content.startswith(b"%PDF-1.4"))

    def test_confirmed_quantity_correction_reconciles_stock_and_audit(self):
        order = SalesOrder.objects.create(store=self.graph.store, status=SalesOrder.Status.CONFIRMED)
        item = OrderItem.objects.create(
            order=order,
            product=self.product,
            product_name_snapshot=self.product.name,
            quantity=2,
            selling_price_snapshot=self.product.selling_price,
            unit_cost_snapshot=self.product.unit_cost,
        )
        stock = StockUnit.objects.get(product=self.product)
        stock.quantity_on_hand = 3
        stock.save(update_fields=["quantity_on_hand", "updated_at"])
        response = self.client.post(
            reverse("order-correction", args=[order.pk]),
            {"reason": "Customer reduced quantity", "items": [{"order_item_id": str(item.pk), "quantity": 1}]},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        item.refresh_from_db()
        stock.refresh_from_db()
        self.assertEqual(item.quantity, 1)
        self.assertEqual(stock.quantity_on_hand, 4)
        self.assertEqual(OrderCorrection.objects.filter(order=order).count(), 1)
