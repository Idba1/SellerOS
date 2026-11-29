from datetime import timedelta
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.catalog.models import Product
from apps.forecast.core import DailyDemandPoint, DailyDemandSeries, HORIZON_DAYS, POLICY_VERSION
from tests.factories import FactoryContext, create_store_graph


class ScenarioApiTests(APITestCase):
    def setUp(self):
        self.graph = create_store_graph(FactoryContext(namespace="scenario-api"))
        self.foreign = create_store_graph(FactoryContext(namespace="scenario-api-foreign"))
        self.product = Product.objects.create(
            store=self.graph.store,
            name="Scenario forecast product",
            selling_price="100.00",
        )
        self.foreign_product = Product.objects.create(
            store=self.foreign.store,
            name="Foreign scenario forecast product",
            selling_price="100.00",
        )
        self.url = reverse("scenario")
        self.as_of = timezone.localdate() - timedelta(days=1)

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

    def forecast_reference(self, product=None, as_of=None):
        return {
            "product_id": str((product or self.product).pk),
            "as_of": (as_of or self.as_of).isoformat(),
            "policy_version": POLICY_VERSION,
            "horizon_days": HORIZON_DAYS,
        }

    def eligible_series(self):
        start = self.as_of - timedelta(days=69)
        return DailyDemandSeries(
            store_id=self.graph.store.pk,
            product_id=self.product.pk,
            start_date=start,
            end_date=self.as_of,
            points=tuple(DailyDemandPoint(start + timedelta(days=index), 2) for index in range(70)),
            coverage_complete=True,
            duplicate_delivery_order_count=0,
            return_affected_order_count=0,
        )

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

    @override_settings(FORECAST_BASELINE_API_ENABLED=True)
    @patch("apps.analytics.api.views.build_store_product_series")
    def test_verified_forecast_is_an_editable_fixed_volume_assumption(self, builder):
        builder.return_value = self.eligible_series()
        self.authenticate()

        response = self.client.post(
            self.url,
            {
                **self.payload(),
                "forecast_reference": self.forecast_reference(),
                "forecast_volume_override": "7",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["input_mode"], "forecast_assisted")
        self.assertEqual(response.data["forecast_assumption"]["derived_volume"], "14.00")
        self.assertEqual(response.data["forecast_assumption"]["assumed_volume"], "7.00")
        self.assertTrue(response.data["forecast_assumption"]["override_applied"])
        self.assertEqual(response.data["manual_baseline"]["estimated_profit_bdt"], "100.00")
        self.assertEqual(response.data["estimated_profit_bdt"], "400.00")
        self.assertIn("stays fixed", response.data["warnings"][-1])

        changed_price = self.client.post(
            self.url,
            {
                **self.payload(),
                "price_bdt": "150",
                "forecast_reference": self.forecast_reference(),
            },
            format="json",
        )
        self.assertEqual(changed_price.status_code, 200)
        self.assertEqual(changed_price.data["forecast_assumption"]["assumed_volume"], "14.00")

    def test_unavailable_or_stale_forecast_falls_back_without_mutation(self):
        self.authenticate()
        before_products = Product.objects.count()
        unavailable = self.client.post(
            self.url,
            {**self.payload(), "forecast_reference": self.forecast_reference()},
            format="json",
        )
        stale = self.client.post(
            self.url,
            {
                **self.payload(),
                "forecast_reference": self.forecast_reference(as_of=self.as_of - timedelta(days=8)),
            },
            format="json",
        )

        self.assertEqual(unavailable.status_code, 200)
        self.assertEqual(unavailable.data["input_mode"], "manual_fallback")
        self.assertIn("forecast_unavailable", unavailable.data["warnings"])
        self.assertEqual(stale.status_code, 200)
        self.assertEqual(stale.data["input_mode"], "manual_fallback")
        self.assertIn("forecast_reference_stale", stale.data["warnings"])
        self.assertEqual(Product.objects.count(), before_products)

    def test_forecast_reference_rejects_foreign_product_and_invalid_contract(self):
        self.authenticate()
        foreign = self.client.post(
            self.url,
            {**self.payload(), "forecast_reference": self.forecast_reference(product=self.foreign_product)},
            format="json",
        )
        invalid = self.client.post(
            self.url,
            {
                **self.payload(),
                "forecast_reference": {**self.forecast_reference(), "horizon_days": 30},
            },
            format="json",
        )

        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("forecast_reference", invalid.data["error"]["details"])
