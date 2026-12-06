from datetime import date, datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Product
from apps.forecast.core import DailyDemandPoint, DailyDemandSeries
from apps.forecast.api.views import build_store_product_series
from apps.orders.models import OrderItem, OrderStatusEvent, SalesOrder
from tests.factories import FactoryContext, create_store_graph


class ProductForecastApiTests(TestCase):
    def setUp(self):
        self.graph = create_store_graph(FactoryContext(namespace="forecast-api-owner"))
        self.foreign = create_store_graph(FactoryContext(namespace="forecast-api-foreign"))
        self.product = Product.objects.create(store=self.graph.store, name="Forecast API product", selling_price=10)
        self.foreign_product = Product.objects.create(store=self.foreign.store, name="Foreign forecast product", selling_price=10)
        self.client = APIClient()
        self.client.force_authenticate(self.graph.owner)
        self.as_of = timezone.localdate(timezone=timezone.get_current_timezone()) - timedelta(days=1)

    def path(self, product_id=None, as_of=None):
        identifier = product_id or self.product.pk
        return f"/api/v1/forecasts/products/{identifier}/?as_of={(as_of or self.as_of).isoformat()}"

    def synthetic_series(self, count=70, coverage_complete=True):
        start = self.as_of - timedelta(days=count - 1)
        return DailyDemandSeries(
            store_id=self.graph.store.pk,
            product_id=self.product.pk,
            start_date=start,
            end_date=self.as_of,
            points=tuple(DailyDemandPoint(start + timedelta(days=index), (index % 5) + 1) for index in range(count)),
            coverage_complete=coverage_complete,
            duplicate_delivery_order_count=0,
            return_affected_order_count=0,
        )

    @override_settings(FORECAST_BASELINE_API_ENABLED=True)
    @patch("apps.forecast.api.views.build_store_product_series")
    def test_eligible_isolated_synthetic_history_returns_baseline_response(self, builder):
        builder.return_value = self.synthetic_series()

        response = self.client.get(self.path())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["result_state"], "available")
        self.assertEqual(response.data["source"]["kind"], "deterministic_baseline")
        self.assertEqual(len(response.data["estimates"]), 7)
        self.assertTrue(response.data["eligibility"]["eligible"])
        self.assertEqual(response.data["model"]["ml_artifact_state"], "unavailable_synthetic_research_only")

    def test_real_order_ledger_coverage_remains_unknown_and_returns_no_numbers(self):
        response = self.client.get(self.path())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["result_state"], "unavailable")
        self.assertEqual(response.data["estimates"], [])
        self.assertEqual(response.data["observed_history"]["coverage_state"], "unknown")

    def test_lookalike_synthetic_identity_and_out_of_manifest_date_remain_unavailable(self):
        self.graph.store.name = "Rupkotha"
        self.graph.store.save(update_fields=["name"])
        self.product.sku = "RUP-SYN-P-LOOKALIKE"
        self.product.save(update_fields=["sku"])
        lookalike = self.client.get(self.path())
        self.assertEqual(lookalike.status_code, 200)
        self.assertEqual(lookalike.data["result_state"], "unavailable")
        self.assertEqual(lookalike.data["observed_history"]["coverage_state"], "unknown")

        with self.settings(TRUSTED_SYNTHETIC_DEMO_OWNER_EMAIL=self.graph.owner.email, TRUSTED_SYNTHETIC_HISTORY_END=self.as_of - timedelta(days=1)):
            out_of_window = self.client.get(self.path())
        self.assertEqual(out_of_window.status_code, 200)
        self.assertEqual(out_of_window.data["result_state"], "unavailable")
        self.assertEqual(out_of_window.data["observed_history"]["coverage_state"], "unknown")

    @override_settings(
        TRUSTED_SYNTHETIC_DEMO_OWNER_EMAIL="forecast-api-owner-001@example.test",
        TRUSTED_SYNTHETIC_DEMO_STORE_ID="",
        TRUSTED_SYNTHETIC_HISTORY_END=date(2030, 1, 1),
    )
    def test_synthetic_history_anchors_to_delivered_evidence_when_catalogue_timestamp_is_late(self):
        from apps.accounts.models import Account

        Account.objects.filter(pk=self.graph.owner.pk).update(email="forecast-api-owner-001@example.test")
        self.graph.owner.email = "forecast-api-owner-001@example.test"
        self.graph.store.name = "Rupkotha"
        self.graph.store.save(update_fields=["name"])
        product = Product.objects.create(
            store=self.graph.store,
            name="Synthetic forecast product",
            sku="RUP-SYN-P-001",
            selling_price=10,
        )
        occurred_at = datetime.combine(self.as_of - timedelta(days=10), datetime.min.time(), tzinfo=dt_timezone.utc)
        Product.objects.filter(pk=product.pk).update(created_at=occurred_at + timedelta(days=30))
        order = SalesOrder.objects.create(store=self.graph.store, status=SalesOrder.Status.DELIVERED, delivered_at=occurred_at, external_order_reference="RUP-SYN-ORD-0001")
        OrderItem.objects.create(
            order=order,
            product=product,
            product_name_snapshot=product.name,
            quantity=2,
            selling_price_snapshot=10,
        )
        event = OrderStatusEvent.objects.create(
            order=order,
            from_status=SalesOrder.Status.SHIPPED,
            to_status=SalesOrder.Status.DELIVERED,
            initiated_by=self.graph.owner,
        )
        OrderStatusEvent.objects.filter(pk=event.pk).update(occurred_at=occurred_at)
        latest_order = SalesOrder.objects.create(store=self.graph.store, status=SalesOrder.Status.DELIVERED, delivered_at=datetime.combine(self.as_of, datetime.min.time(), tzinfo=dt_timezone.utc), external_order_reference="RUP-SYN-ORD-0002")
        OrderItem.objects.create(order=latest_order, product=product, product_name_snapshot=product.name, quantity=1, selling_price_snapshot=10)
        latest_event = OrderStatusEvent.objects.create(order=latest_order, from_status=SalesOrder.Status.SHIPPED, to_status=SalesOrder.Status.DELIVERED, initiated_by=self.graph.owner)
        OrderStatusEvent.objects.filter(pk=latest_event.pk).update(occurred_at=datetime.combine(self.as_of, datetime.min.time(), tzinfo=dt_timezone.utc))

        with self.settings(
            TRUSTED_SYNTHETIC_DEMO_OWNER_EMAIL="forecast-api-owner-001@example.test",
            TRUSTED_SYNTHETIC_DEMO_STORE_ID=str(self.graph.store.pk),
            TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS={"RUP-SYN-P-001": str(product.pk)},
            TRUSTED_SYNTHETIC_DEMO_PRODUCT_SKUS=frozenset({"RUP-SYN-P-001"}),
            TRUSTED_SYNTHETIC_HISTORY_START=self.as_of - timedelta(days=17),
            TRUSTED_SYNTHETIC_HISTORY_END=self.as_of,
        ), patch("apps.forecast.provenance._store_has_verified_seed_window", return_value=True):
            from apps.forecast.provenance import is_trusted_synthetic_product
            self.assertTrue(is_trusted_synthetic_product(store=self.graph.store, product=product, as_of=self.as_of))
            series = build_store_product_series(store=self.graph.store, product=product, as_of=self.as_of)

        self.assertIsNotNone(series)
        self.assertTrue(series.coverage_complete)
        self.assertEqual(series.start_date, (self.as_of - timedelta(days=10)))

    def test_manifest_identity_requires_protected_store_and_evidenced_product(self):
        self.graph.store.name = "Rupkotha"
        self.graph.store.save(update_fields=["name"])
        self.product.sku = "RUP-SYN-P-001"
        self.product.save(update_fields=["sku"])
        with self.settings(
            TRUSTED_SYNTHETIC_DEMO_STORE_ID=str(self.graph.store.pk),
            TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS={"RUP-SYN-P-001": str(self.product.pk)},
            TRUSTED_SYNTHETIC_HISTORY_START=self.as_of - timedelta(days=120),
            TRUSTED_SYNTHETIC_HISTORY_END=self.as_of,
        ):
            self.assertFalse(
                __import__("apps.forecast.provenance", fromlist=["is_trusted_synthetic_product"])
                .is_trusted_synthetic_product(store=self.graph.store, product=self.product, as_of=self.as_of)
            )

    def test_manifest_rejects_sku_outside_exact_seed_set(self):
        self.graph.store.name = "Rupkotha"
        self.graph.store.save(update_fields=["name"])
        self.product.sku = "RUP-SYN-P-081"
        self.product.save(update_fields=["sku"])
        with self.settings(TRUSTED_SYNTHETIC_DEMO_STORE_ID=str(self.graph.store.pk)):
            response = self.client.get(self.path())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["result_state"], "unavailable")

    def test_unavailable_synthetic_reason_identifies_provenance_configuration(self):
        self.product.sku = "RUP-SYN-P-001"
        self.product.save(update_fields=["sku"])
        with self.settings(TRUSTED_SYNTHETIC_DEMO_STORE_ID=str(self.graph.store.pk), TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS={}):
            response = self.client.get(self.path())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["result_state"], "unavailable")
        self.assertIn("trusted_provenance_unconfigured", response.data["eligibility"]["reasons"])

    def test_exact_product_uuid_manifest_rejects_modified_or_lookalike_records(self):
        self.product.sku = "RUP-SYN-P-001"
        self.product.save(update_fields=["sku"])
        with self.settings(
            TRUSTED_SYNTHETIC_DEMO_STORE_ID=str(self.graph.store.pk),
            TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS={"RUP-SYN-P-001": "00000000-0000-0000-0000-000000000001"},
        ), patch("apps.forecast.provenance._store_has_verified_seed_window", return_value=True):
            self.assertFalse(
                __import__("apps.forecast.provenance", fromlist=["is_trusted_synthetic_product"])
                .is_trusted_synthetic_product(store=self.graph.store, product=self.product, as_of=self.as_of)
            )

    def test_unauthenticated_and_cross_store_product_requests_disclose_no_forecast(self):
        anonymous = APIClient().get(self.path())
        foreign = self.client.get(self.path(product_id=self.foreign_product.pk))

        self.assertEqual(anonymous.status_code, 401)
        self.assertEqual(foreign.status_code, 404)

    def test_catalogue_overview_is_store_scoped_and_paginated(self):
        response = self.client.get(f"/api/v1/forecasts/catalogue/?as_of={self.as_of.isoformat()}&page_size=1")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["product_id"], str(self.product.pk))
        self.assertIn("summary", response.data)
        self.assertEqual(response.data["horizon_days"], 7)

    def test_catalogue_overview_rejects_unknown_filters(self):
        response = self.client.get(f"/api/v1/forecasts/catalogue/?as_of={self.as_of.isoformat()}&unexpected=1")
        self.assertEqual(response.status_code, 400)

    def test_invalid_future_and_repeated_as_of_are_validation_errors(self):
        future = self.client.get(self.path(as_of=self.as_of + timedelta(days=3)))
        missing = self.client.get(f"/api/v1/forecasts/products/{self.product.pk}/")
        repeated = self.client.get(f"/api/v1/forecasts/products/{self.product.pk}/?as_of={self.as_of.isoformat()}&as_of={self.as_of.isoformat()}")

        self.assertEqual(future.status_code, 400)
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(repeated.status_code, 400)

    @patch("apps.forecast.api.views.build_store_product_series")
    def test_insufficient_history_and_disabled_baseline_return_unavailable(self, builder):
        builder.return_value = self.synthetic_series(count=10)

        response = self.client.get(self.path())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["result_state"], "unavailable")
        self.assertEqual(response.data["estimates"], [])
        self.assertIn("fewer_than_56_complete_days", response.data["eligibility"]["reasons"])
