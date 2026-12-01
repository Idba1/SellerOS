from datetime import date
from dataclasses import replace
from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from ml_research.customer_snapshots import CustomerSnapshot, CustomerSnapshotDataset, PurgedCustomerSplit
from ml_research.customer_value_training import CustomerValueTrainingConfig, _predict, run_fixed_horizon_value_research


class CustomerValueTrainingTests(TestCase):
    def split(self):
        return PurgedCustomerSplit((date(2025, 1, 1), date(2025, 3, 1), date(2025, 5, 1), date(2025, 7, 1)), (date(2026, 1, 1), date(2026, 2, 1)), (date(2026, 6, 1), date(2026, 7, 1)), (date(2025, 10, 1),))

    def dataset(self, *, nonfinite=False):
        records = []
        store_id = uuid4()
        for customer_number in range(8):
            customer_id, repeat = uuid4(), customer_number % 2 == 0
            for cutoff in self.split().train_cutoffs + self.split().validation_cutoffs + self.split().test_cutoffs:
                records.append(CustomerSnapshot(store_id, customer_id, cutoff, (customer_number % 5) + 1, Decimal((customer_number + 1) * 100), 2 if repeat else 30, repeat, not repeat, Decimal("NaN") if nonfinite else (Decimal("100.00") if repeat else Decimal("0.00"))))
        return CustomerSnapshotDataset(tuple(records), (), ("synthetic_research_only",))

    def test_fixed_horizon_regression_retains_zero_targets_and_reports_bdt_metrics(self):
        report = run_fixed_horizon_value_research(snapshot_dataset=self.dataset(), temporal_split=self.split(), code_revision="6ea62da", config=CustomerValueTrainingConfig(minimum_training_rows=12))
        result = report.stores[0]
        self.assertEqual((result.training_row_count, result.validation_row_count, result.test_row_count), (32, 16, 16))
        self.assertEqual(report.currency_code, "BDT")
        self.assertEqual(report.horizon_days, 90)
        self.assertEqual(len(result.candidates), 4)
        self.assertEqual(result.final_holdout_metrics.zero_target_count, 8)
        self.assertGreaterEqual(result.final_holdout_metrics.mae_bdt, 0)
        self.assertEqual(len(result.final_errors_by_cohort), 2)

    def test_nonfinite_target_and_overlapping_target_window_fail_closed(self):
        with self.assertRaises(ValueError):
            run_fixed_horizon_value_research(snapshot_dataset=self.dataset(nonfinite=True), temporal_split=self.split(), code_revision="6ea62da", config=CustomerValueTrainingConfig(minimum_training_rows=12))
        overlapping = PurgedCustomerSplit((date(2025, 1, 1),), (date(2025, 1, 31),), (date(2026, 6, 1),), ())
        with self.assertRaises(ValueError):
            run_fixed_horizon_value_research(snapshot_dataset=self.dataset(), temporal_split=overlapping, code_revision="6ea62da", config=CustomerValueTrainingConfig(minimum_training_rows=12))

    def test_other_future_labels_are_not_value_features_and_negative_predictions_are_clamped(self):
        original = self.dataset()
        perturbed = CustomerSnapshotDataset(tuple(replace(item, repeat_purchase_within_30_days=not item.repeat_purchase_within_30_days, inactivity_risk_within_90_days=not item.inactivity_risk_within_90_days) for item in original.snapshots), (), original.limitations)
        config = CustomerValueTrainingConfig(minimum_training_rows=12)
        first = run_fixed_horizon_value_research(snapshot_dataset=original, temporal_split=self.split(), code_revision="6ea62da", config=config)
        second = run_fixed_horizon_value_research(snapshot_dataset=perturbed, temporal_split=self.split(), code_revision="6ea62da", config=config)
        self.assertEqual(first.stores[0].final_holdout_metrics, second.stores[0].final_holdout_metrics)

        class NegativeModel:
            def predict(self, values): return [-10.0] * len(values)

        self.assertEqual(_predict(NegativeModel(), [[1.0, 2.0, 3.0]]).tolist(), [0.0])
