from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from apps.forecast.synthetic import (
    SyntheticDatasetConfig,
    generate_synthetic_historical_sales,
    write_synthetic_dataset,
)
from ml_research.dataset_adapters import load_synthetic_historical_sales
from ml_research.forecast_training import (
    ProductDemandTrainingConfig,
    run_synthetic_product_demand_training,
)


class ForecastTrainingTests(TestCase):
    def dataset(self):
        temporary_directory = TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        generated = generate_synthetic_historical_sales(
            SyntheticDatasetConfig(
                start_date=date(2026, 1, 1),
                day_count=100,
                store_count=1,
                products_per_store=4,
                seed=23,
            )
        )
        target = Path(temporary_directory.name) / "training.json"
        return load_synthetic_historical_sales(
            write_synthetic_dataset(dataset=generated, output_path=target)
        )

    def config(self):
        return ProductDemandTrainingConfig(tree_max_iterations=20)

    def test_tiny_synthetic_run_is_deterministic_and_nonnegative(self):
        first = run_synthetic_product_demand_training(
            dataset=self.dataset(),
            code_revision="6ae23a7",
            training_config=self.config(),
        )
        second = run_synthetic_product_demand_training(
            dataset=self.dataset(),
            code_revision="6ae23a7",
            training_config=self.config(),
        )

        self.assertEqual(len(first.series), 1)
        result = first.series[0]
        self.assertEqual(len(result.candidates), 4)
        self.assertEqual(result.selected_strategy, second.series[0].selected_strategy)
        self.assertTrue(result.selected_strategy)
        self.assertTrue(all(candidate.folds for candidate in result.candidates))
        self.assertTrue(
            all(
                fold.prediction_minimum >= 0 and fold.prediction_maximum >= fold.prediction_minimum
                for candidate in result.candidates
                for fold in candidate.folds
            )
        )
        self.assertIn("final_holdout_reserved_for_sml_10", first.limitations)
        self.assertIn("unseen_series_unavailable", first.limitations)

    def test_model_rows_remain_store_product_scoped_and_baselines_are_compared(self):
        report = run_synthetic_product_demand_training(
            dataset=self.dataset(),
            code_revision="6ae23a7",
            training_config=self.config(),
        )
        result = report.series[0]

        self.assertEqual(len({(item.store_id, item.product_id) for item in report.series}), 1)
        self.assertEqual([baseline.method for baseline in result.baselines], ["trailing_7_day_mean", "seasonal_naive_7_day"])
        self.assertTrue(all(candidate.validation_metrics.observation_count > 0 for candidate in result.candidates))
        self.assertEqual(report.feature_names[-1], "horizon_day")
