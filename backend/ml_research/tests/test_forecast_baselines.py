from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import UUID

from apps.forecast.core import (
    DailyDemandPoint,
    DailyDemandSeries,
    assess_eligibility,
    seasonal_naive_seven_day_forecast,
    trailing_seven_day_mean_forecast,
)
from apps.forecast.synthetic import (
    SyntheticDatasetConfig,
    generate_synthetic_historical_sales,
    write_synthetic_dataset,
)
from ml_research.dataset_adapters import load_synthetic_historical_sales
from ml_research.forecast_baselines import (
    ForecastBaselineError,
    adapt_normalized_synthetic_dataset,
    calculate_baseline_metrics,
    default_baseline_evaluation_config,
    evaluate_synthetic_baselines,
)
from ml_research.temporal_evaluation import TemporalEvaluationConfig


class ForecastBaselineTests(TestCase):
    @staticmethod
    def series(units, *, coverage_complete=True) -> DailyDemandSeries:
        start = date(2026, 1, 1)
        return DailyDemandSeries(
            store_id=UUID("00000000-0000-0000-0000-000000000001"),
            product_id=UUID("00000000-0000-0000-0000-000000000002"),
            start_date=start,
            end_date=start + timedelta(days=len(units) - 1),
            points=tuple(
                DailyDemandPoint(start + timedelta(days=index), value)
                for index, value in enumerate(units)
            ),
            coverage_complete=coverage_complete,
            duplicate_delivery_order_count=0,
            return_affected_order_count=0,
        )

    def synthetic_dataset(self):
        temporary_directory = TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        dataset = generate_synthetic_historical_sales(
            SyntheticDatasetConfig(
                start_date=date(2026, 1, 1),
                day_count=100,
                store_count=1,
                products_per_store=4,
                seed=23,
            )
        )
        target = Path(temporary_directory.name) / "forecast-baselines.json"
        return load_synthetic_historical_sales(
            write_synthetic_dataset(dataset=dataset, output_path=target)
        )

    def test_exact_eligibility_boundaries_preserve_the_existing_contract(self):
        eligible_units = [1 if index % 4 == 0 else 0 for index in range(56)]

        self.assertTrue(assess_eligibility(self.series(eligible_units)).eligible)
        self.assertIn(
            "fewer_than_56_complete_days",
            assess_eligibility(self.series(eligible_units[:-1])).reasons,
        )
        self.assertIn(
            "fewer_than_14_nonzero_days",
            assess_eligibility(self.series([1] * 13 + [0] * 43)).reasons,
        )
        self.assertIn(
            "history_coverage_unknown",
            assess_eligibility(self.series(eligible_units, coverage_complete=False)).reasons,
        )
        self.assertIn(
            "fewer_than_14_nonzero_days",
            assess_eligibility(self.series([0] * 56)).reasons,
        )

    def test_seven_day_baselines_use_training_history_only(self):
        history = [1, 2, 3, 4, 5, 6, 7]

        self.assertEqual(trailing_seven_day_mean_forecast(history), [4] * 7)
        self.assertEqual(seasonal_naive_seven_day_forecast(history), [float(value) for value in history])

    def test_hand_calculated_metrics_include_bias_mase_and_wape(self):
        metrics = calculate_baseline_metrics(
            actual_values=[0, 2, 0, 2, 0, 2, 0],
            predicted_values=[0, 4, 0, 4, 0, 4, 0],
            mase_scales=[2],
        )

        self.assertEqual(metrics.regression.mae, 6 / 7)
        self.assertEqual(metrics.regression.mape_percent, 100.0)
        self.assertEqual(metrics.bias, 6 / 7)
        self.assertEqual(metrics.mase, 3 / 7)
        self.assertEqual(metrics.wape_percent, 100.0)
        self.assertIn("mape_excludes_zero_actuals", metrics.convention_codes)

    def test_synthetic_adapter_evaluates_only_eligible_series_and_stratifies(self):
        dataset = self.synthetic_dataset()
        adapted = adapt_normalized_synthetic_dataset(dataset)
        report = evaluate_synthetic_baselines(
            dataset=dataset,
            code_revision="b4f54c0",
        )

        self.assertEqual(len(adapted), 4)
        self.assertEqual(len(report.series), 4)
        self.assertEqual([summary.demand_stratum for summary in report.strata], ["sparse", "dense"])
        self.assertGreater(report.strata[1].evaluated_series_count, 0)
        self.assertTrue(
            all(
                item.selected_method in {"trailing_7_day_mean", "seasonal_naive_7_day", None}
                for item in report.series
            )
        )
        self.assertIn("final_holdout_reserved_for_later_qualification", report.limitations)

    def test_unapproved_horizons_and_missing_mase_scale_are_not_silently_used(self):
        with self.assertRaises(ForecastBaselineError):
            evaluate_synthetic_baselines(
                dataset=self.synthetic_dataset(),
                code_revision="b4f54c0",
                config=TemporalEvaluationConfig(
                    minimum_train_days=56,
                    validation_window_days=14,
                    final_holdout_days=14,
                ),
            )
        metrics = calculate_baseline_metrics(
            actual_values=[1] * 7,
            predicted_values=[1] * 7,
            mase_scales=[None],
        )
        self.assertIsNone(metrics.mase)
        self.assertIn("mase_undefined_zero_or_missing_training_scale", metrics.convention_codes)
        self.assertEqual(default_baseline_evaluation_config().validation_window_days, 7)
