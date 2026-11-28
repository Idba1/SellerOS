from datetime import date, timedelta
from unittest import TestCase

from ml_research.temporal_evaluation import (
    TemporalEvaluationConfig,
    TemporalEvaluationError,
    build_final_holdout_manifest,
    build_rolling_origin_manifests,
    create_experiment_metadata,
    deterministic_random,
    estimate_evaluation_points,
    evaluate_regression_metrics,
    fit_train_standardizer,
)


DATASET_FINGERPRINT = "a" * 64


class TemporalEvaluationTests(TestCase):
    def config(self, **overrides) -> TemporalEvaluationConfig:
        values = {
            "minimum_train_days": 56,
            "validation_window_days": 14,
            "final_holdout_days": 14,
            "label_horizon_days": 7,
            "rolling_origin_count": 3,
            "rolling_step_days": 7,
            "random_seed": 31,
            "max_evaluation_points": 1_000,
        }
        values.update(overrides)
        return TemporalEvaluationConfig(**values)

    @staticmethod
    def dates(day_count: int = 140) -> tuple[date, ...]:
        start = date(2026, 1, 1)
        return tuple(start + timedelta(days=index) for index in range(day_count))

    def manifest(self):
        return build_final_holdout_manifest(
            available_dates=self.dates(),
            dataset_fingerprint=DATASET_FINGERPRINT,
            code_revision="1f455e3",
            feature_schema_version="daily-demand-v1",
            config=self.config(),
        )

    def test_global_chronological_windows_are_disjoint_and_purge_label_overlap(self):
        manifest = self.manifest()

        self.assertEqual(len(manifest.train_dates), 105)
        self.assertEqual(len(manifest.purged_dates), 7)
        self.assertEqual(len(manifest.validation_dates), 14)
        self.assertEqual(len(manifest.final_holdout_dates), 14)
        self.assertLess(manifest.train_dates[-1], manifest.purged_dates[0])
        self.assertLess(manifest.purged_dates[-1], manifest.validation_dates[0])
        self.assertLess(manifest.validation_dates[-1], manifest.final_holdout_dates[0])
        self.assertEqual(manifest, type(manifest).from_dict(manifest.to_dict()))

    def test_rolling_origins_are_bounded_and_ordered_before_final_holdout(self):
        manifests = build_rolling_origin_manifests(
            available_dates=self.dates(),
            dataset_fingerprint=DATASET_FINGERPRINT,
            code_revision="1f455e3",
            feature_schema_version="daily-demand-v1",
            config=self.config(),
        )

        self.assertEqual(len(manifests), 3)
        self.assertEqual([len(item.final_holdout_dates) for item in manifests], [0, 0, 0])
        self.assertEqual(
            [item.validation_dates[-1] for item in manifests],
            sorted(item.validation_dates[-1] for item in manifests),
        )
        final_holdout_start = self.manifest().final_holdout_dates[0]
        self.assertTrue(all(item.validation_dates[-1] < final_holdout_start for item in manifests))

    def test_train_standardizer_and_rng_are_deterministic_and_train_only(self):
        standardizer = fit_train_standardizer([0, 2])

        self.assertEqual(standardizer.train_count, 2)
        self.assertEqual(standardizer.mean, 1.0)
        self.assertEqual(standardizer.transform([100]), (99.0,))
        first_rng = deterministic_random(self.config())
        second_rng = deterministic_random(self.config())
        self.assertEqual(
            [first_rng.randint(0, 99) for _ in range(4)],
            [second_rng.randint(0, 99) for _ in range(4)],
        )

    def test_metrics_define_empty_and_zero_actual_conventions(self):
        empty = evaluate_regression_metrics([], [])
        mixed = evaluate_regression_metrics([0, 2], [0, 4])
        zero_only = evaluate_regression_metrics([0, 0], [0, 1])

        self.assertEqual(empty.convention_codes, ("empty_evaluation",))
        self.assertIsNone(empty.mae)
        self.assertEqual(mixed.mae, 1.0)
        self.assertEqual(mixed.mape_percent, 100.0)
        self.assertIn("mape_excludes_zero_actuals", mixed.convention_codes)
        self.assertIsNone(zero_only.mape_percent)
        self.assertIn("mape_undefined_all_actuals_zero", zero_only.convention_codes)

    def test_metadata_is_reproducible_and_compute_budget_is_bounded(self):
        manifest = self.manifest()
        metrics = evaluate_regression_metrics([1, 2], [1, 3])
        first = create_experiment_metadata(
            manifest=manifest,
            status="completed",
            runtime_seconds=0.25,
            metrics=metrics,
        )
        second = create_experiment_metadata(
            manifest=manifest,
            status="completed",
            runtime_seconds=0.25,
            metrics=metrics,
        )

        self.assertEqual(first.to_dict(), second.to_dict())
        self.assertEqual(estimate_evaluation_points(series_count=5, config=self.config()), 210)
        with self.assertRaises(TemporalEvaluationError):
            estimate_evaluation_points(
                series_count=100,
                config=self.config(max_evaluation_points=100),
            )

    def test_duplicate_dates_and_empty_or_mismatched_metrics_are_rejected(self):
        with self.assertRaises(TemporalEvaluationError):
            build_final_holdout_manifest(
                available_dates=(self.dates()[0], self.dates()[0]),
                dataset_fingerprint=DATASET_FINGERPRINT,
                code_revision="1f455e3",
                feature_schema_version="daily-demand-v1",
                config=self.config(),
            )
        with self.assertRaises(TemporalEvaluationError):
            evaluate_regression_metrics([1], [])
