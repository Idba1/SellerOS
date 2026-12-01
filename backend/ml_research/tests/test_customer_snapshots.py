from datetime import date
from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from ml_research.customer_snapshots import (
    ResearchDeliveryOrder,
    StatusEvidence,
    StoreObservationCoverage,
    SyntheticCustomerResearchDataset,
    build_customer_snapshots,
    build_purged_customer_split,
)


class CustomerSnapshotTests(TestCase):
    def dataset(self, *, complete=True, include_history_status=True):
        store_id, customer_id = uuid4(), uuid4()
        cutoff = date(2026, 1, 1)
        history_statuses = (StatusEvidence(date(2025, 12, 10), "DELIVERED"), StatusEvidence(date(2026, 1, 2), "RETURNED")) if include_history_status else ()
        orders = (
            ResearchDeliveryOrder(store_id, customer_id, uuid4(), date(2025, 12, 10), Decimal("50.00"), history_statuses),
            ResearchDeliveryOrder(store_id, customer_id, uuid4(), date(2026, 1, 5), Decimal("100.00"), (StatusEvidence(date(2026, 1, 5), "DELIVERED"),)),
            ResearchDeliveryOrder(store_id, customer_id, uuid4(), date(2026, 1, 10), Decimal("200.00"), (StatusEvidence(date(2026, 1, 10), "DELIVERED"), StatusEvidence(date(2026, 2, 1), "RETURNED"))),
        )
        coverage = StoreObservationCoverage(store_id, date(2025, 1, 1), date(2026, 4, 1), complete)
        return SyntheticCustomerResearchDataset("synthetic", orders, (coverage,)), cutoff

    def test_point_in_time_statuses_and_fixed_horizon_labels_are_correct(self):
        dataset, cutoff = self.dataset()
        result = build_customer_snapshots(dataset=dataset, cutoff_dates=(cutoff,))

        self.assertEqual(len(result.snapshots), 1)
        snapshot = result.snapshots[0]
        self.assertEqual(snapshot.prior_purchase_count, 1)  # Jan 2 return is future at this cutoff.
        self.assertEqual(snapshot.prior_delivered_revenue_bdt, Decimal("50.00"))
        self.assertTrue(snapshot.repeat_purchase_within_30_days)
        self.assertFalse(snapshot.inactivity_risk_within_90_days)
        self.assertEqual(snapshot.fixed_horizon_delivered_revenue_90_days_bdt, Decimal("100.00"))

    def test_missing_coverage_or_status_history_excludes_snapshot(self):
        incomplete, cutoff = self.dataset(complete=False)
        status_missing, _ = self.dataset(include_history_status=False)

        incomplete_result = build_customer_snapshots(dataset=incomplete, cutoff_dates=(cutoff,))
        missing_status_result = build_customer_snapshots(dataset=status_missing, cutoff_dates=(cutoff,))

        self.assertIn("feature_or_outcome_coverage_unverified", incomplete_result.excluded[0].reason_codes)
        self.assertIn("historical_status_not_reconstructable", missing_status_result.excluded[0].reason_codes)

    def test_purged_split_prevents_90_day_outcome_overlap(self):
        split = build_purged_customer_split(
            cutoff_dates=(date(2026, 1, 1), date(2026, 3, 1), date(2026, 4, 15), date(2026, 5, 1), date(2026, 8, 1)),
            validation_start=date(2026, 4, 15),
            test_start=date(2026, 8, 1),
        )

        self.assertEqual(split.train_cutoffs, (date(2026, 1, 1),))
        self.assertEqual(split.validation_cutoffs, (date(2026, 4, 15), date(2026, 5, 1)))
        self.assertEqual(split.test_cutoffs, (date(2026, 8, 1),))
        self.assertEqual(split.purged_cutoffs, (date(2026, 3, 1),))
