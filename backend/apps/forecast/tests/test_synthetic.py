import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase

from apps.forecast.pipeline import assess_eligibility, forecast_product_demand
from apps.forecast.synthetic import (
    SyntheticDailyObservation,
    SyntheticDatasetConfig,
    SyntheticDatasetError,
    generate_synthetic_historical_sales,
    write_synthetic_dataset,
)


class SyntheticHistoricalSalesDatasetTests(SimpleTestCase):
    def config(self, *, seed=17):
        return SyntheticDatasetConfig(
            start_date=date(2026, 1, 1),
            day_count=70,
            store_count=2,
            products_per_store=2,
            seed=seed,
        )

    def test_same_seed_is_reproducible_and_changed_seed_changes_fingerprint(self):
        first = generate_synthetic_historical_sales(self.config(seed=17))
        second = generate_synthetic_historical_sales(self.config(seed=17))
        changed = generate_synthetic_historical_sales(self.config(seed=18))

        self.assertEqual(first.to_manifest(), second.to_manifest())
        self.assertEqual(first.fingerprint, second.fingerprint)
        self.assertNotEqual(first.fingerprint, changed.fingerprint)

    def test_series_have_unique_tenants_products_dates_and_nonnegative_integer_units(self):
        dataset = generate_synthetic_historical_sales(self.config())

        self.assertEqual(len(dataset.stores), 2)
        self.assertEqual(len(dataset.series), 4)
        self.assertEqual(len({item.product_key for item in dataset.series}), 4)
        stores_by_key = {store.store_key: store for store in dataset.stores}
        for item in dataset.series:
            self.assertIn(item.store_key, stores_by_key)
            self.assertEqual(item.store_id, stores_by_key[item.store_key].store_id)
            self.assertEqual(item.start_date, date(2026, 1, 1))
            self.assertEqual(item.end_date, date(2026, 3, 11))
            self.assertTrue(
                all(
                    isinstance(observation.delivered_units, int)
                    and observation.delivered_units >= 0
                    for observation in item.observations
                )
            )

    def test_unknown_dates_are_not_known_zero_and_pipeline_rejects_them(self):
        dataset = generate_synthetic_historical_sales(self.config())
        unknown = next(item for item in dataset.series if item.scenario == "unknown_coverage")
        zeros = next(item for item in dataset.series if item.scenario == "zero_sales")

        self.assertFalse(unknown.coverage_complete)
        self.assertTrue(unknown.missing_dates)
        self.assertNotIn(unknown.missing_dates[0], {row.period_date for row in unknown.observations})
        self.assertTrue(zeros.coverage_complete)
        self.assertTrue(all(row.delivered_units == 0 for row in zeros.observations))

        pipeline_series = unknown.to_pipeline_series()
        self.assertFalse(assess_eligibility(pipeline_series).eligible)
        self.assertIn("history_coverage_unknown", forecast_product_demand(pipeline_series).limitations)

    def test_eligible_series_is_compatible_with_existing_pipeline(self):
        dataset = generate_synthetic_historical_sales(self.config())
        eligible = next(item for item in dataset.series if item.scenario == "eligible")

        result = forecast_product_demand(eligible.to_pipeline_series())

        self.assertEqual(result.state, "available")
        self.assertEqual(len(result.estimates), 7)

    def test_invalid_configuration_and_duplicate_observations_are_rejected(self):
        with self.assertRaises(SyntheticDatasetError):
            generate_synthetic_historical_sales(
                SyntheticDatasetConfig(store_count=1, products_per_store=3)
            )
        with self.assertRaises(SyntheticDatasetError):
            generate_synthetic_historical_sales(
                SyntheticDatasetConfig(day_count="365")
            )

        dataset = generate_synthetic_historical_sales(self.config())
        item = dataset.series[0]
        duplicate = replace(
            item,
            observations=item.observations
            + (
                SyntheticDailyObservation(
                    period_date=item.observations[0].period_date,
                    delivered_units=1,
                ),
            ),
        )
        with self.assertRaises(SyntheticDatasetError):
            replace(dataset, series=(duplicate,) + dataset.series[1:]).validate()

    def test_writer_records_fingerprint_and_refuses_overwrite(self):
        dataset = generate_synthetic_historical_sales(self.config())
        with TemporaryDirectory() as temporary_directory:
            target = Path(temporary_directory) / "synthetic-history.json"
            write_synthetic_dataset(dataset=dataset, output_path=target)
            manifest = json.loads(target.read_text(encoding="utf-8"))

            self.assertEqual(manifest["fingerprint_sha256"], dataset.fingerprint)
            self.assertEqual(manifest["label"], "SYNTHETIC DATA — NOT SELLER PERFORMANCE")
            with self.assertRaises(SyntheticDatasetError):
                write_synthetic_dataset(dataset=dataset, output_path=target)
        with self.assertRaises(SyntheticDatasetError):
            write_synthetic_dataset(
                dataset=dataset,
                output_path=Path.cwd() / "docs" / "synthetic-history.json",
            )
