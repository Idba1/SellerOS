from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.test import SimpleTestCase
from django.utils import timezone

from apps.forecast.core import ForecastEligibility, ForecastResult, HORIZON_DAYS, POLICY_VERSION
from ml_research.inventory_readiness import InventoryReadinessReport, InventoryResearchSnapshot
from ml_research.stockout_risk import (
    KnownInboundSupply,
    assess_training_eligibility,
    project_stock_coverage,
)


class StockoutRiskTests(SimpleTestCase):
    def setUp(self):
        self.now = timezone.now()
        self.snapshot = InventoryResearchSnapshot(
            stock_unit_id=str(uuid4()), product_id=str(uuid4()), as_of=self.now - timedelta(days=1),
            available_stock=10, availability_state="verified_ledger_reconstruction", stockout_event=False,
            label_maturity_state="future_stock_snapshot_missing", inbound_stock_state="unknown",
            lead_time_state="unknown", lost_demand_state="unknown_stockout_censored_sales",
            source_movement_count=2, reason_codes=(),
        )
        self.forecast = ForecastResult(
            state="available", policy_version=POLICY_VERSION, horizon_days=HORIZON_DAYS,
            method="trailing_7_day_mean", estimates=(3.0,) * HORIZON_DAYS,
            eligibility=ForecastEligibility(True, ()), evaluation=None, limitations=(),
        )

    def test_deterministic_days_of_cover_is_not_a_probability(self):
        result = project_stock_coverage(
            snapshot=self.snapshot, forecast=self.forecast, forecast_as_of=self.now - timedelta(days=1),
            known_inbound=(), lead_time_days=4, now=self.now,
        )

        self.assertEqual(result.state, "available")
        self.assertEqual(result.days_of_cover, 3)
        self.assertEqual(result.projected_stockout_day, 4)
        self.assertEqual(result.risk_state, "stockout_within_known_lead_time")
        self.assertIsNone(result.probability)

    def test_known_inbound_and_zero_stock_are_calculated_transparently(self):
        zero_stock = self.snapshot.__class__(**{**self.snapshot.__dict__, "available_stock": 0, "stockout_event": True})
        zero = project_stock_coverage(
            snapshot=zero_stock, forecast=self.forecast, forecast_as_of=self.now - timedelta(days=1),
            known_inbound=(), lead_time_days=1, now=self.now,
        )
        replenished = project_stock_coverage(
            snapshot=self.snapshot, forecast=self.forecast, forecast_as_of=self.now - timedelta(days=1),
            known_inbound=(KnownInboundSupply(arrival_day=2, quantity=Decimal("10")),), lead_time_days=4, now=self.now,
        )

        self.assertEqual(zero.projected_stockout_day, 1)
        self.assertEqual(zero.days_of_cover, 0)
        self.assertEqual(replenished.projected_stockout_day, 7)
        self.assertIsNone(replenished.probability)

    def test_missing_or_stale_evidence_fails_closed(self):
        for overrides, warning in (
            ({"known_inbound": None}, "known_inbound_stock_missing"),
            ({"lead_time_days": None}, "supplier_lead_time_missing"),
            ({"forecast_as_of": self.now - timedelta(days=8)}, "forecast_stale"),
            ({"forecast": None}, "forecast_unavailable"),
            ({"snapshot": self.snapshot.__class__(**{**self.snapshot.__dict__, "available_stock": None})}, "as_of_stock_unknown"),
        ):
            arguments = {
                "snapshot": self.snapshot, "forecast": self.forecast,
                "forecast_as_of": self.now - timedelta(days=1), "known_inbound": (),
                "lead_time_days": 3, "now": self.now,
            }
            arguments.update(overrides)
            with self.subTest(warning=warning):
                result = project_stock_coverage(**arguments)
                if warning == "supplier_lead_time_missing":
                    self.assertEqual(result.state, "available")
                    self.assertEqual(result.risk_state, "lead_time_unknown")
                else:
                    self.assertEqual(result.state, "unavailable")
                    self.assertIn(warning, result.warnings)

    def test_readiness_blocks_supervised_training_without_mature_labels(self):
        report = InventoryReadinessReport(
            as_of=self.now, horizon_days=7, snapshot_count=1, known_stock_count=1,
            valid_stockout_label_count=0, supervised_training_possible=False,
            source_systems=("inventory.StockUnit",), blockers=("historical_stock_snapshots_missing",),
            snapshots=(self.snapshot,),
        )
        decision = assess_training_eligibility(report)

        self.assertEqual(decision.accepted_method, "deterministic_only")
        self.assertFalse(decision.supervised_training_eligible)
        self.assertIn("no_mature_stockout_labels", decision.reason_codes)
