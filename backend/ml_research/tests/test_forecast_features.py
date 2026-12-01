from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import UUID

from apps.forecast.core import DailyDemandPoint, DailyDemandSeries
from apps.forecast.synthetic import (
    SyntheticDatasetConfig,
    generate_synthetic_historical_sales,
    write_synthetic_dataset,
)
from ml_research.dataset_adapters import load_synthetic_historical_sales
from ml_research.forecast_baselines import AdaptedDemandSeries
from ml_research.forecast_features import (
    FeatureBuildError,
    ProductDemandFeatureConfig,
    build_features_for_series,
    build_synthetic_feature_dataset,
)


class ForecastFeatureTests(TestCase):
    @staticmethod
    def adapted(units, *, coverage_complete=True, omit_index=None) -> AdaptedDemandSeries:
        start = date(2026, 1, 1)
        points = tuple(
            DailyDemandPoint(start + timedelta(days=index), unit)
            for index, unit in enumerate(units)
            if index != omit_index
        )
        return AdaptedDemandSeries(
            demand_series=DailyDemandSeries(
                store_id=UUID("00000000-0000-0000-0000-000000000001"),
                product_id=UUID("00000000-0000-0000-0000-000000000002"),
                start_date=start,
                end_date=start + timedelta(days=len(units) - 1),
                points=points,
                coverage_complete=coverage_complete,
                duplicate_delivery_order_count=0,
                return_affected_order_count=0,
            ),
            demand_stratum="dense",
            quality_issue_codes=(),
        )

    @staticmethod
    def synthetic_dataset():
        temporary_directory = TemporaryDirectory()
        dataset = generate_synthetic_historical_sales(
            SyntheticDatasetConfig(
                start_date=date(2026, 1, 1),
                day_count=100,
                store_count=1,
                products_per_store=4,
                seed=23,
            )
        )
        target = Path(temporary_directory.name) / "features.json"
        normalized = load_synthetic_historical_sales(
            write_synthetic_dataset(dataset=dataset, output_path=target)
        )
        temporary_directory.cleanup()
        return normalized

    def test_hand_calculated_lags_rollings_and_target_alignment(self):
        units = [1 if index % 4 == 0 else 0 for index in range(70)]
        config = ProductDemandFeatureConfig()
        rows = build_features_for_series(adapted=self.adapted(units), config=config)
        first = rows[0]
        mapping = first.as_feature_mapping(config)

        self.assertEqual(first.origin_date, "2026-01-29")
        self.assertEqual(first.target_date, "2026-01-29")
        self.assertEqual(first.horizon_day, 1)
        self.assertEqual(first.target_units, units[28])
        self.assertEqual(mapping["lag_1"], float(units[27]))
        self.assertEqual(mapping["lag_7"], float(units[21]))
        self.assertEqual(mapping["rolling_mean_7"], sum(units[21:28]) / 7)
        self.assertEqual(len(rows), (70 - 28 - 7 + 1) * 7)

    def test_future_perturbation_does_not_change_earlier_origin_features(self):
        units = [1 if index % 4 == 0 else 0 for index in range(70)]
        changed = list(units)
        changed[60] = 99

        original_rows = build_features_for_series(adapted=self.adapted(units))
        changed_rows = build_features_for_series(adapted=self.adapted(changed))

        self.assertEqual(original_rows[:7], changed_rows[:7])

    def test_unknown_coverage_gap_and_cold_start_are_rejected(self):
        units = [1 if index % 4 == 0 else 0 for index in range(56)]
        with self.assertRaisesRegex(FeatureBuildError, "history_coverage_unknown"):
            build_features_for_series(adapted=self.adapted(units, coverage_complete=False))
        with self.assertRaisesRegex(FeatureBuildError, "date_gap_in_complete_series"):
            build_features_for_series(adapted=self.adapted(units, omit_index=30))
        with self.assertRaisesRegex(FeatureBuildError, "fewer_than_56_complete_days"):
            build_features_for_series(adapted=self.adapted(units[:55]))

    def test_synthetic_dataset_rows_are_store_product_isolated_and_schema_stable(self):
        dataset = self.synthetic_dataset()
        first = build_synthetic_feature_dataset(dataset=dataset)
        second = build_synthetic_feature_dataset(dataset=dataset)

        self.assertEqual(first.feature_names, second.feature_names)
        self.assertEqual(first.rows, second.rows)
        self.assertGreater(len(first.rows), 0)
        self.assertEqual(len(first.series_row_counts), 1)
        self.assertTrue(all(row.store_id == first.rows[0].store_id for row in first.rows))
        self.assertTrue(all(row.product_id == first.rows[0].product_id for row in first.rows))
        self.assertEqual(len(first.skipped_series), 3)

    def test_unapproved_horizon_is_rejected(self):
        with self.assertRaises(FeatureBuildError):
            ProductDemandFeatureConfig(forecast_horizon_days=14).validate()
