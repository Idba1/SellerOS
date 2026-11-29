from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase
from django.urls import reverse

from apps.catalog.models import Product
from tests.factories import FactoryContext, create_store_graph


class ScenarioApiTests(APITestCase):
    def setUp(self):
        self.graph = create_store_graph(FactoryContext(namespace="scenario-api"))
        self.url = reverse("scenario")

    def authenticate(self):
        token = Token.objects.create(user=self.graph.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def payload(self):
        return {
            "price_bdt": "100",
            "unit_cost_bdt": "40",
            "volume": "2",
            "discount_bdt": "10",
            "delivery_cost_bdt": "5",
            "operating_expense_bdt": "5",
        }

    def test_authenticated_scenario_is_hypothetical_and_writes_nothing(self):
        self.authenticate()
        before_products = Product.objects.count()

        response = self.client.post(self.url, self.payload(), format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["state"], "hypothetical")
        self.assertEqual(response.data["revenue_bdt"], "190.00")
        self.assertEqual(response.data["cost_bdt"], "90.00")
        self.assertEqual(response.data["estimated_profit_bdt"], "100.00")
        self.assertIn("not a demand forecast", response.data["warning"])
        self.assertEqual(Product.objects.count(), before_products)

    def test_unauthenticated_and_invalid_requests_fail_closed(self):
        self.assertEqual(self.client.post(self.url, self.payload(), format="json").status_code, 401)

        self.authenticate()
        invalid = self.client.post(
            self.url,
            {**self.payload(), "store_id": "another-store"},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.data["error"]["code"], "validation_error")
        self.assertIn("store_id", invalid.data["error"]["details"])

        excessive_discount = self.client.post(
            self.url,
            {**self.payload(), "discount_bdt": "201"},
            format="json",
        )
        self.assertEqual(excessive_discount.status_code, 400)
        self.assertIn("non_field_errors", excessive_discount.data["error"]["details"])
