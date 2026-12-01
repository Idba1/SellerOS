from datetime import date
from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from ml_research.customer_snapshots import CustomerSnapshot, CustomerSnapshotDataset, PurgedCustomerSplit
from ml_research.rfm_clustering import RfmClusteringConfig, run_rfm_clustering_research


class RfmClusteringTests(TestCase):
    split = PurgedCustomerSplit((date(2025, 1, 1), date(2025, 3, 1)), (date(2026, 1, 1),), (date(2026, 6, 1),), (date(2025, 7, 1),))
    def dataset(self, constant=False):
        store, rows = uuid4(), []
        for number in range(12):
            for cutoff in self.split.train_cutoffs + self.split.validation_cutoffs + self.split.test_cutoffs:
                rows.append(CustomerSnapshot(store, uuid4(), cutoff, 1 if constant else (number % 4) + 1, Decimal("100.00") if constant else Decimal((number + 1) * 100), 5 if constant else (number % 3) * 15 + 1, False, False, Decimal("0.00")))
        return CustomerSnapshotDataset(tuple(rows), (), ("synthetic_research_only",))

    def test_compares_approved_k_values_with_profiles_and_stable_neutral_ids(self):
        result = run_rfm_clustering_research(snapshot_dataset=self.dataset(), temporal_split=self.split)[0]
        self.assertEqual([item.k for item in result.candidates], [2, 3, 4])
        self.assertTrue(result.selected_k in {2, 3, 4})
        self.assertTrue(all(profile.cluster_id.startswith("cluster_") for item in result.candidates for profile in item.profiles))
        self.assertTrue(all(item.seed_stability_ari is not None for item in result.candidates))

    def test_constant_features_fail_closed(self):
        result = run_rfm_clustering_research(snapshot_dataset=self.dataset(constant=True), temporal_split=self.split)[0]
        self.assertEqual(result.failure_reasons, ("constant_rfm_feature",))
