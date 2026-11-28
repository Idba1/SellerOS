from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from apps.forecast.synthetic import SyntheticDatasetConfig, generate_synthetic_historical_sales, write_synthetic_dataset
from ml_research.dataset_adapters import load_synthetic_historical_sales
from ml_research.forecast_qualification import calculate_qualification_metrics, qualify_synthetic_product_demand_models
from ml_research.forecast_training import ProductDemandTrainingConfig


class ForecastQualificationTests(TestCase):
    def dataset(self):
        temporary_directory = TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        generated = generate_synthetic_historical_sales(
            SyntheticDatasetConfig(start_date=date(2026, 1, 1), day_count=140, store_count=1, products_per_store=4, seed=23)
        )
        target = Path(temporary_directory.name) / "qualification.json"
        return load_synthetic_historical_sales(write_synthetic_dataset(dataset=generated, output_path=target))

    def test_qualification_scores_frozen_selection_on_one_final_holdout(self):
        report = qualify_synthetic_product_demand_models(
            dataset=self.dataset(),
            code_revision="a98d510",
            training_config=ProductDemandTrainingConfig(tree_max_iterations=20),
        )

        self.assertEqual(len(report.qualified_series), 1)
        qualification = report.qualified_series[0]
        self.assertEqual(qualification.holdout_row_count, 49)
        self.assertEqual(len(qualification.errors_by_horizon), 7)
        self.assertTrue(all(item.observation_count == 7 for item in qualification.errors_by_horizon))
        self.assertEqual(len(qualification.baseline_metrics), 2)
        self.assertEqual(len(qualification.baseline_deltas), 2)
        self.assertEqual(report.promotion_recommendation, "research_only_threshold_not_approved")
        self.assertIn("acceptance_threshold_ml_dr_07_unresolved", report.limitations)
        summary = report.aggregate_summary()
        self.assertEqual(summary["code_revision"], "a98d510")
        self.assertEqual(summary["qualified_series_count"], 1)
        self.assertEqual(summary["excluded_series_count"], 3)

    def test_zero_denominator_metrics_are_explicit(self):
        metrics = calculate_qualification_metrics([0, 0], [0, 1], None)

        self.assertIsNone(metrics.wape_percent)
        self.assertIsNone(metrics.mase)
        self.assertIn("wape_undefined_zero_actual_total", metrics.convention_codes)
        self.assertIn("mase_undefined_zero_or_missing_training_scale", metrics.convention_codes)
