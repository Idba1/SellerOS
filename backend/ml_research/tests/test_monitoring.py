from datetime import datetime, timedelta, timezone
from math import isclose
from unittest import TestCase
from uuid import uuid4

from ml_research.monitoring import (
    MLMonitoringError,
    MLMonitoringLedger,
    MonitoringPolicy,
    measure_recording_fixture_latency,
    population_stability_index,
)


class MLMonitoringTests(TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, 12, tzinfo=timezone.utc)
        self.store_one = uuid4()
        self.store_two = uuid4()
        self.policy = MonitoringPolicy(tenant_hmac_key=b"m" * 32)
        self.ledger = MLMonitoringLedger(
            self.policy,
            now=lambda: self.now,
            aggregate_authorizer=lambda operator_id: operator_id == "reviewed-operator",
        )

    def test_store_scope_rates_and_redaction_are_preserved(self):
        for outcome, latency, completeness in (
            ("eligible", 10, 1.0),
            ("eligible", 20, 0.8),
            ("failure", 30, 1.0),
            ("fallback", 40, 1.0),
        ):
            self.ledger.record_inference(
                store_id=self.store_one,
                model_version="forecast-v1",
                outcome=outcome,
                latency_ms=latency,
                data_completeness=completeness,
            )
        self.ledger.record_inference(
            store_id=self.store_two,
            model_version="forecast-v1",
            outcome="eligible",
            latency_ms=5,
            data_completeness=1.0,
        )

        report = self.ledger.diagnostic_report(store_id=self.store_one, model_version="forecast-v1")
        other = self.ledger.diagnostic_report(store_id=self.store_two, model_version="forecast-v1")
        self.assertEqual(report.request_count, 4)
        self.assertEqual(other.request_count, 1)
        self.assertEqual(report.eligibility_rate, 0.5)
        self.assertEqual(report.failure_rate, 0.25)
        self.assertEqual(report.fallback_rate, 0.25)
        self.assertEqual(report.p95_latency_ms, 40.0)
        self.assertAlmostEqual(report.data_completeness or 0, 0.95)
        self.assertNotIn(str(self.store_one), repr(report))
        self.assertNotIn(str(self.store_two), repr(report))

    def test_missing_pending_and_late_labels_are_reported_without_raw_values(self):
        version = "forecast-v1"
        self.ledger.record_delayed_outcome(
            store_id=self.store_one,
            model_version=version,
            predicted_value=None,
            actual_value=None,
            due_at=self.now + timedelta(days=1),
        )
        self.ledger.record_delayed_outcome(
            store_id=self.store_one,
            model_version=version,
            predicted_value=None,
            actual_value=None,
            due_at=self.now - timedelta(days=1),
        )
        self.ledger.record_delayed_outcome(
            store_id=self.store_one,
            model_version=version,
            predicted_value=12,
            actual_value=10,
            due_at=self.now - timedelta(days=2),
            observed_at=self.now,
        )
        report = self.ledger.diagnostic_report(store_id=self.store_one, model_version=version)
        delayed = report.delayed_error
        self.assertEqual(delayed.state, "preliminary")
        self.assertEqual((delayed.pending_label_count, delayed.missing_label_count, delayed.late_label_count), (1, 1, 1))
        self.assertEqual(delayed.mae, 2.0)
        self.assertIn("evaluation_late_labels_recorded", delayed.warning_codes)
        with self.assertRaises(MLMonitoringError):
            self.ledger.record_delayed_outcome(
                store_id=self.store_one,
                model_version=version,
                predicted_value=1,
                actual_value=1,
                due_at=self.now + timedelta(days=1),
            )

    def test_zero_actual_wape_and_unavailable_metrics_are_explicit(self):
        missing = self.ledger.diagnostic_report(store_id=self.store_one, model_version="forecast-v1")
        self.assertFalse(missing.available)
        self.assertEqual(missing.delayed_error.state, "pending")
        self.ledger.record_delayed_outcome(
            store_id=self.store_one,
            model_version="forecast-v1",
            predicted_value=4,
            actual_value=0,
            due_at=self.now,
        )
        delayed = self.ledger.diagnostic_report(
            store_id=self.store_one, model_version="forecast-v1"
        ).delayed_error
        self.assertIsNone(delayed.wape_percent)
        self.assertIn("wape_unavailable_zero_actual_total", delayed.warning_codes)

    def test_drift_math_and_feature_histograms_are_bounded(self):
        psi = population_stability_index((50, 50), (60, 40))
        self.assertTrue(isclose(psi.population_stability_index or 0, 0.0405465, rel_tol=1e-4))
        unavailable = population_stability_index((0, 0), (1, 1))
        self.assertEqual(unavailable.state, "unavailable")
        self.ledger.record_feature_histogram(
            store_id=self.store_one,
            model_version="forecast-v1",
            feature_name="lag_1",
            cohort="baseline",
            bin_counts=(50, 50),
        )
        self.ledger.record_feature_histogram(
            store_id=self.store_one,
            model_version="forecast-v1",
            feature_name="lag_1",
            cohort="current",
            bin_counts=(95, 5),
        )
        drift = self.ledger.diagnostic_report(
            store_id=self.store_one, model_version="forecast-v1"
        ).drift_indicators[0]
        self.assertEqual(drift.feature_name, "lag_1")
        self.assertEqual(drift.state, "review")
        with self.assertRaises(MLMonitoringError):
            self.ledger.record_feature_histogram(
                store_id=self.store_one,
                model_version="forecast-v1",
                feature_name="customer_email",
                cohort="baseline",
                bin_counts=(1, 1),
            )

    def test_model_versions_aggregate_authorization_retention_and_measured_fixture_latency(self):
        self.ledger.record_inference(
            store_id=self.store_one,
            model_version="v1",
            outcome="eligible",
            latency_ms=2,
            data_completeness=1.0,
        )
        self.ledger.record_inference(
            store_id=self.store_one,
            model_version="v2",
            outcome="fallback",
            latency_ms=4,
            data_completeness=1.0,
        )
        self.assertEqual(self.ledger.diagnostic_report(store_id=self.store_one, model_version="v1").request_count, 1)
        with self.assertRaises(MLMonitoringError):
            self.ledger.aggregate_report(operator_id="unapproved")
        self.assertEqual(self.ledger.aggregate_report(operator_id="reviewed-operator").request_count, 2)
        latency = measure_recording_fixture_latency(
            ledger=self.ledger,
            store_id=self.store_one,
            model_version="fixture-v1",
            iterations=40,
        )
        self.assertGreaterEqual(latency, 0.0)
        self.assertTrue(self.ledger.diagnostic_report(store_id=self.store_one, model_version="fixture-v1").p95_latency_ms is not None)
        self.assertEqual(self.ledger.purge_expired(as_of=self.now + timedelta(days=31)), 3)
        self.assertFalse(self.ledger.diagnostic_report(store_id=self.store_one, model_version="v1").available)
