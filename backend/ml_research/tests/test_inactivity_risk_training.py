from datetime import date
from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from ml_research.customer_snapshots import CustomerSnapshot, CustomerSnapshotDataset, PurgedCustomerSplit
from ml_research.inactivity_risk_training import InactivityRiskTrainingConfig, run_inactivity_risk_research


class InactivityRiskTrainingTests(TestCase):
    def split(self):
        return PurgedCustomerSplit(
            train_cutoffs=(date(2025, 1, 1), date(2025, 3, 1), date(2025, 5, 1), date(2025, 7, 1)),
            validation_cutoffs=(date(2026, 1, 1), date(2026, 2, 1)),
            test_cutoffs=(date(2026, 6, 1), date(2026, 7, 1)),
            purged_cutoffs=(date(2025, 10, 1),),
        )

    def snapshots(self, *, stores=1, one_class=False, future_value=Decimal("0.00")):
        records = []
        for _ in range(stores):
            store_id = uuid4()
            for customer_number in range(8):
                customer_id = uuid4()
                inactive = True if one_class else customer_number % 2 == 1
                for cutoff in self.split().train_cutoffs + self.split().validation_cutoffs + self.split().test_cutoffs:
                    records.append(CustomerSnapshot(
                        store_id=store_id,
                        customer_id=customer_id,
                        cutoff_date=cutoff,
                        prior_purchase_count=(customer_number % 5) + 1,
                        prior_delivered_revenue_bdt=Decimal((customer_number + 1) * 100),
                        recency_days=30 if inactive else 2,
                        repeat_purchase_within_30_days=not inactive,
                        inactivity_risk_within_90_days=inactive,
                        fixed_horizon_delivered_revenue_90_days_bdt=future_value,
                    ))
        return CustomerSnapshotDataset(tuple(records), (), ("synthetic_research_only",))

    def config(self):
        return InactivityRiskTrainingConfig(minimum_training_rows=12)

    def test_store_isolated_models_emit_calibrated_bounded_holdout_scores(self):
        report = run_inactivity_risk_research(snapshot_dataset=self.snapshots(stores=2), temporal_split=self.split(), code_revision="8365b06", config=self.config())

        self.assertEqual(len(report.stores), 2)
        for result in report.stores:
            self.assertEqual((result.training_row_count, result.validation_row_count, result.test_row_count), (32, 16, 16))
            self.assertEqual(len(result.candidates), 4)
            logistic = next(item for item in result.candidates if item.strategy_key == "logistic_regression_c_1")
            self.assertAlmostEqual(logistic.validation_metrics.brier_score, 0.006055899723082219)
            self.assertEqual(result.selected_strategy, "recency_baseline_retained")
            self.assertEqual(result.final_holdout_metrics.pr_auc, 1.0)
            self.assertEqual(result.final_holdout_metrics.roc_auc, 1.0)
            self.assertEqual(result.final_confusion_evidence.true_negative + result.final_confusion_evidence.true_positive, 16)
            self.assertTrue(0 <= result.final_score_distribution.minimum <= result.final_score_distribution.maximum <= 1)
            self.assertEqual(len(result.period_drift), 2)
            self.assertIsNone(result.research_manifest)

    def test_future_outcome_value_is_not_a_feature_or_source_of_leakage(self):
        first = run_inactivity_risk_research(snapshot_dataset=self.snapshots(future_value=Decimal("0.00")), temporal_split=self.split(), code_revision="8365b06", config=self.config())
        changed_future = run_inactivity_risk_research(snapshot_dataset=self.snapshots(future_value=Decimal("999999.00")), temporal_split=self.split(), code_revision="8365b06", config=self.config())

        self.assertEqual(first.feature_names, changed_future.feature_names)
        self.assertEqual(first.stores[0].final_holdout_metrics, changed_future.stores[0].final_holdout_metrics)

    def test_one_class_training_abstains_without_fitting(self):
        result = run_inactivity_risk_research(snapshot_dataset=self.snapshots(one_class=True), temporal_split=self.split(), code_revision="8365b06", config=self.config()).stores[0]

        self.assertIsNone(result.selected_strategy)
        self.assertIn("training_labels_one_class", result.failure_reasons)
