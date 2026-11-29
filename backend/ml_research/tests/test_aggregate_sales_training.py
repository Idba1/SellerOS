from datetime import date, timedelta
from uuid import uuid4

from unittest import TestCase

from ml_research.aggregate_sales_training import aggregate_metrics, evaluate_synthetic_aggregate_sales
from ml_research.dataset_adapters import DatasetQualityReport, NormalizedDailyObservation, NormalizedSyntheticDataset, SeriesQuality


class AggregateSalesTrainingTests(TestCase):
    def dataset(self, *, incomplete_product=False):
        store_id = uuid4()
        start = date(2026, 1, 1)
        observations = []
        quality = []
        for product_index in range(4):
            product_id = uuid4()
            values = [((day + product_index) % 6) + 1 for day in range(105)]
            observations.extend(
                NormalizedDailyObservation(store_id, product_id, start + timedelta(days=day), value)
                for day, value in enumerate(values)
            )
            quality.append(SeriesQuality(
                store_id=store_id,
                product_id=product_id,
                expected_day_count=105,
                observed_day_count=105,
                missing_day_count=0,
                zero_observation_count=0,
                nonzero_observation_count=105,
                coverage_complete=not (incomplete_product and product_index == 3),
                outlier_candidate_count=0,
                issue_codes=("history_coverage_unknown",) if incomplete_product and product_index == 3 else (),
            ))
        report = DatasetQualityReport(
            schema_version="selleros.synthetic-historical-sales.v1",
            provenance="synthetic",
            source_fingerprint="a" * 64,
            series_count=4,
            observation_count=len(observations),
            complete_series_count=3 if incomplete_product else 4,
            incomplete_series_count=1 if incomplete_product else 0,
            issue_counts=(("history_coverage_unknown", 1),) if incomplete_product else (),
            series=tuple(quality),
        )
        return NormalizedSyntheticDataset(report.schema_version, "a" * 64, tuple(observations), report)

    def test_direct_and_complete_bottom_up_methods_share_store_scoped_evaluation(self):
        report = evaluate_synthetic_aggregate_sales(dataset=self.dataset(), code_revision="sml-13-test")

        self.assertEqual(report.horizon_days, 7)
        result = report.store_results[0]
        self.assertEqual(result.result_state, "research_evaluated")
        self.assertEqual(result.included_product_count, 4)
        self.assertEqual(len(result.excluded_products), 0)
        self.assertEqual({method.method for method in result.methods}, {
            "direct_ridge", "direct_trailing_7_day_mean", "direct_seasonal_naive_7_day", "bottom_up_seasonal_naive_7_day",
        })
        self.assertTrue(all(method.metrics.observation_count > 0 for method in result.methods))
        self.assertIn(result.selected_method, {method.method for method in result.methods})

    def test_any_excluded_product_blocks_partial_aggregate(self):
        report = evaluate_synthetic_aggregate_sales(dataset=self.dataset(incomplete_product=True), code_revision="sml-13-test")

        result = report.store_results[0]
        self.assertEqual(result.result_state, "unavailable_incomplete_product_coverage")
        self.assertEqual(result.methods, ())
        self.assertEqual(len(result.excluded_products), 1)
        self.assertIn("partial_bottom_up_sum_prohibited", result.limitations)

    def test_zero_actual_wape_is_explicit(self):
        metrics = aggregate_metrics([0, 0], [0, 1])

        self.assertIsNone(metrics.wape_percent)
        self.assertIn("wape_undefined_zero_actual_total", metrics.convention_codes)
