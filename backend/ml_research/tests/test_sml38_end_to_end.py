"""Tiny deterministic research path used by SML-38 regression."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
from sklearn.linear_model import Ridge

from apps.forecast.core import DailyDemandPoint, DailyDemandSeries
from apps.forecast.synthetic import SyntheticDatasetConfig, generate_synthetic_historical_sales, write_synthetic_dataset
from ml_research.dataset_adapters import load_synthetic_historical_sales
from ml_research.forecast_artifacts import ArtifactPolicy, ArtifactWriteRequest, ForecastArtifactRepository, ForecastFeatureVector, ForecastInferenceRequest, ForecastInferenceService
from ml_research.forecast_features import FEATURE_SCHEMA_VERSION, build_synthetic_feature_dataset
from ml_research.forecast_training import run_synthetic_product_demand_training


class SML38EndToEndRegressionTests(TestCase):
    def test_synthetic_adapter_features_training_artifact_and_research_inference(self):
        with TemporaryDirectory() as directory, TemporaryDirectory(dir=Path.cwd()) as artifact_directory:
            source = generate_synthetic_historical_sales(SyntheticDatasetConfig(start_date=date(2026, 1, 1), day_count=112, store_count=1, products_per_store=4, seed=3801))
            path = write_synthetic_dataset(dataset=source, output_path=Path(directory) / "fixture.json")
            dataset = load_synthetic_historical_sales(path)
            features = build_synthetic_feature_dataset(dataset=dataset)
            training = run_synthetic_product_demand_training(dataset=dataset, code_revision="sml-38-e2e")
            self.assertEqual(training.source_fingerprint, dataset.source_fingerprint)
            self.assertTrue(training.series)
            series = next(item for item in source.series if item.scenario == "eligible")
            rows = [item for item in features.rows if item.store_id == series.store_id and item.product_id == series.product_id]
            self.assertGreater(len(rows), 20)
            estimator = Ridge().fit(np.asarray([item.feature_values for item in rows]), np.asarray([item.target_units for item in rows]))
            root = (Path(artifact_directory) / "artifacts").resolve()
            repository = ForecastArtifactRepository(ArtifactPolicy(root=root, signing_key=b"e" * 32, inference_enabled=True))
            manifest = repository.persist(ArtifactWriteRequest(store_id=series.store_id, product_id=series.product_id, estimator=estimator, model_version="sml-38-research", feature_schema_version=FEATURE_SCHEMA_VERSION, feature_names=features.feature_names, training_cutoff=series.end_date, dataset_fingerprint=dataset.source_fingerprint, code_revision="sml-38-e2e", evaluation={"promotion_recommendation": "research_only"}))
            repository.activate(store_id=series.store_id, product_id=series.product_id, artifact_id=manifest.artifact_id)
            origin = max(item.origin_date for item in rows)
            vectors = tuple(ForecastFeatureVector(item.horizon_day, features.feature_names, item.feature_values) for item in sorted((item for item in rows if item.origin_date == origin), key=lambda item: item.horizon_day))
            inference_series = DailyDemandSeries(store_id=series.store_id, product_id=series.product_id, start_date=series.start_date, end_date=series.end_date, points=tuple(DailyDemandPoint(item.period_date, item.delivered_units) for item in series.observations), coverage_complete=True, duplicate_delivery_order_count=0, return_affected_order_count=0)
            result = ForecastInferenceService(repository).predict(ForecastInferenceRequest(store_id=series.store_id, product_id=series.product_id, authorized_store_id=series.store_id, series=inference_series, feature_schema_version=FEATURE_SCHEMA_VERSION, feature_rows=vectors, history_as_of=series.end_date, request_date=series.end_date + timedelta(days=1), research_mode=True))
            self.assertEqual(result.state, "research_available")
            self.assertEqual(len(result.estimates), 7)
