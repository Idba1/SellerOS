from django.test import override_settings
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from tests.factories import FactoryContext, create_store_graph


class CustomerPredictionResearchDemoApiTests(APITestCase):
    def setUp(self):
        self.graph_a = create_store_graph(FactoryContext(namespace="prediction-demo-a"))
        self.graph_b = create_store_graph(FactoryContext(namespace="prediction-demo-b"))
        self.url = reverse("customer-prediction-research-demo")

    def authenticate(self, account):
        token = Token.objects.create(user=account)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_authorized_store_receives_computed_synthetic_research_predictions_only(self):
        self.authenticate(self.graph_a.owner)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["state"], "synthetic_research_demo")
        self.assertEqual(response.data["provenance"], "synthetic_research")
        self.assertNotIn(str(self.graph_a.store.pk), str(response.data))
        self.assertNotIn(self.graph_a.owner.email, str(response.data))
        self.assertEqual(len(response.data["predictions"]), 4)
        first = response.data["predictions"][0]
        self.assertEqual(first["repeat_purchase"]["horizon_days"], 30)
        self.assertEqual(first["inactivity_risk"]["horizon_days"], 90)
        self.assertEqual(first["estimated_90_day_revenue"]["currency_code"], "BDT")
        self.assertEqual(first["estimated_90_day_revenue"]["horizon_days"], 90)
        self.assertGreaterEqual(float(first["estimated_90_day_revenue"]["estimated_revenue_bdt"]), 0)
        self.assertEqual(first["repeat_purchase"]["qualification_state"], "research_unqualified")
        self.assertGreaterEqual(first["repeat_purchase"]["probability"], 0)
        self.assertLessEqual(first["repeat_purchase"]["probability"], 1)
        self.assertIn("synthetic_demo_not_seller_customer_data", response.data["limitations"])
        self.assertEqual(response.data["rfm_clustering"]["assignment_state"], "synthetic_research_unqualified")

    def test_route_requires_authentication_rejects_selector_and_discloses_no_other_store(self):
        unauthenticated = self.client.get(self.url)
        self.assertEqual(unauthenticated.status_code, 401)
        self.authenticate(self.graph_b.owner)
        invalid = self.client.get(f"{self.url}?store_id={self.graph_a.store.pk}")
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("store_id", invalid.data["error"]["details"])
        self.assertNotIn(str(self.graph_a.store.pk), str(invalid.data))

    @override_settings(CUSTOMER_PREDICTION_RESEARCH_DEMO_ENABLED=False)
    def test_disabled_research_demo_fails_closed(self):
        self.authenticate(self.graph_a.owner)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["error"]["code"], "customer_prediction_research_demo_disabled")
