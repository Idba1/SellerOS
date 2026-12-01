from datetime import date
from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from ml_research.customer_snapshots import CustomerSnapshot, CustomerSnapshotDataset, PurgedCustomerSplit
from ml_research.repeat_purchase_training import (
    FEATURE_NAMES,
    RepeatPurchaseTrainingConfig,
    evaluate_binary_probabilities,
    run_repeat_purchase_research,
)


class RepeatPurchaseTrainingTests(TestCase):
    def split(self):
        return PurgedCustomerSplit(
            train_cutoffs=(date(2025, 1, 1), date(2025, 3, 1), date(2025, 5, 1), date(2025, 7, 1)),
            validation_cutoffs=(date(2026, 1, 1), date(2026, 2, 1)),
            test_cutoffs=(date(2026, 6, 1), date(2026, 7, 1)),
            purged_cutoffs=(date(2025, 10, 1),),
        )

    def snapshots(self, *, stores=1, one_class=False):
        result = []
        for store_number in range(stores):
            store_id = uuid4()
            for customer_number in range(8):
                customer_id = uuid4()
                repeat = True if one_class else customer_number % 2 == 0
                for cutoff in self.split().train_cutoffs + self.split().validation_cutoffs + self.split().test_cutoffs:
                    result.append(CustomerSnapshot(
                        store_id=store_id,
                        customer_id=customer_id,
                        cutoff_date=cutoff,
                        prior_purchase_count=(customer_number % 5) + 1,
                        prior_delivered_revenue_bdt=Decimal((customer_number + 1) * 100),
                        recency_days=2 if repeat else 28,
                        repeat_purchase_within_30_days=repeat,
                        inactivity_risk_within_90_days=not repeat,
                        fixed_horizon_delivered_revenue_90_days_bdt=Decimal("100.00") if repeat else Decimal("0.00"),
                    ))
        return CustomerSnapshotDataset(tuple(result), (), ("synthetic_research_only",))

    def config(self):
        return RepeatPurchaseTrainingConfig(minimum_training_rows=12)

    def test_store_isolated_training_has_valid_probabilities_and_one_final_holdout(self):
        report = run_repeat_purchase_research(snapshot_dataset=self.snapshots(stores=2), temporal_split=self.split(), code_revision="9a2e760", config=self.config())

        self.assertEqual(report.feature_names, FEATURE_NAMES)
        self.assertEqual(len(report.stores), 2)
        for result in report.stores:
            self.assertTrue(result.selected_strategy)
            self.assertEqual(result.training_row_count, 32)
            self.assertEqual(result.validation_row_count, 16)
            self.assertEqual(result.test_row_count, 16)
            self.assertEqual(len(result.candidates), 4)
            self.assertTrue(all(0 <= candidate.validation_score_distribution.minimum <= candidate.validation_score_distribution.maximum <= 1 for candidate in result.candidates))
            self.assertIsNotNone(result.final_holdout_metrics.roc_auc)
            self.assertEqual(result.baseline_final_holdout_metrics.roc_auc, 0.5)
            self.assertEqual(result.final_holdout_metrics.pr_auc, 1.0)
            self.assertAlmostEqual(result.final_holdout_metrics.brier_score, 0.003420029141422762)
            self.assertEqual(result.research_manifest.promotion_state, "research_only_not_persisted")
            self.assertNotIn("customer_id", report.feature_names)

    def test_one_class_cohort_abstains_without_fitting(self):
        report = run_repeat_purchase_research(snapshot_dataset=self.snapshots(one_class=True), temporal_split=self.split(), code_revision="9a2e760", config=self.config())
        result = report.stores[0]

        self.assertIsNone(result.selected_strategy)
        self.assertIn("training_labels_one_class", result.failure_reasons)
        self.assertIsNone(result.final_holdout_metrics)

    def test_overlapping_label_windows_are_rejected(self):
        overlapping = PurgedCustomerSplit(
            train_cutoffs=(date(2025, 1, 1),),
            validation_cutoffs=(date(2025, 1, 31),),
            test_cutoffs=(date(2025, 6, 1),),
            purged_cutoffs=(),
        )

        with self.assertRaises(ValueError):
            run_repeat_purchase_research(snapshot_dataset=self.snapshots(), temporal_split=overlapping, code_revision="9a2e760", config=self.config())

    def test_metrics_are_zero_safe_and_validate_probability_bounds(self):
        metrics = evaluate_binary_probabilities(labels=(0, 0), probabilities=(0.1, 0.2), diagnostic_threshold=None, calibration_bin_count=5)

        self.assertIsNone(metrics.roc_auc)
        self.assertIn("ranking_metrics_undefined_one_class_labels", metrics.convention_codes)
        with self.assertRaises(ValueError):
            evaluate_binary_probabilities(labels=(0, 1), probabilities=(0.1, 1.1), diagnostic_threshold=None, calibration_bin_count=5)
