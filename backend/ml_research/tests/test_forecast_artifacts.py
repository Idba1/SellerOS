from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import numpy as np
from sklearn.linear_model import Ridge

from apps.forecast.core import DailyDemandPoint, DailyDemandSeries
from ml_research.forecast_artifacts import (
    ArtifactPolicy,
    ArtifactWriteRequest,
    ForecastArtifactError,
    ForecastArtifactRepository,
    ForecastFeatureVector,
    ForecastInferenceRequest,
    ForecastInferenceService,
)
from ml_research.forecast_features import FEATURE_SCHEMA_VERSION


class ForecastArtifactTests(TestCase):
    def setUp(self):
        # Keep paths short on Windows; joblib uses the supplied path directly.
        self.temporary_directory = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(self.temporary_directory.cleanup)
        self.store_id = uuid4()
        self.product_id = uuid4()
        self.signing_key = b"s" * 32
        self.root = (Path(self.temporary_directory.name) / "ml-artifacts").resolve()
        self.policy = ArtifactPolicy(root=self.root, signing_key=self.signing_key, inference_enabled=True)
        self.repository = ForecastArtifactRepository(self.policy)
        self.series = DailyDemandSeries(
            store_id=self.store_id,
            product_id=self.product_id,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 11),
            points=tuple(
                DailyDemandPoint(date(2026, 1, 1) + timedelta(days=index), (index % 7) + 1)
                for index in range(70)
            ),
            coverage_complete=True,
            duplicate_delivery_order_count=0,
            return_affected_order_count=0,
        )
        self.manifest = self._persist("v1")
        self.repository.activate(store_id=self.store_id, product_id=self.product_id, artifact_id=self.manifest.artifact_id)

    def _persist(self, model_version):
        estimator = Ridge().fit(np.asarray([[1, 1], [2, 2], [3, 3], [4, 4]], dtype=float), np.asarray([2, 3, 4, 5], dtype=float))
        return self.repository.persist(
            ArtifactWriteRequest(
                store_id=self.store_id,
                product_id=self.product_id,
                estimator=estimator,
                model_version=model_version,
                feature_schema_version=FEATURE_SCHEMA_VERSION,
                feature_names=("lag_1", "horizon_day"),
                training_cutoff=self.series.end_date,
                dataset_fingerprint="a" * 64,
                code_revision="sml-11-test",
                evaluation={"holdout_mae": 0.5, "promotion_recommendation": "research_only"},
            )
        )

    def _request(self, **changes):
        request = ForecastInferenceRequest(
            store_id=self.store_id,
            product_id=self.product_id,
            authorized_store_id=self.store_id,
            series=self.series,
            feature_schema_version=FEATURE_SCHEMA_VERSION,
            feature_rows=tuple(
                ForecastFeatureVector(index, ("lag_1", "horizon_day"), (float(index), float(index)))
                for index in range(1, 8)
            ),
            history_as_of=self.series.end_date,
            request_date=self.series.end_date + timedelta(days=1),
            research_mode=True,
        )
        return replace(request, **changes)

    def test_signed_active_artifact_returns_finite_research_predictions(self):
        result = ForecastInferenceService(self.repository).predict(self._request())

        self.assertEqual(result.state, "research_available")
        self.assertEqual(result.artifact_id, self.manifest.artifact_id)
        self.assertEqual(len(result.estimates), 7)
        self.assertTrue(all(np.isfinite(value) and value >= 0 for value in result.estimates))

    def test_disabled_flag_fails_closed_without_baseline_execution(self):
        disabled = ForecastArtifactRepository(
            ArtifactPolicy(root=self.root, signing_key=self.signing_key, inference_enabled=False)
        )

        result = ForecastInferenceService(disabled).predict(self._request())

        self.assertEqual(result.state, "unavailable")
        self.assertEqual(result.warnings, ("forecast_ml_inference_disabled",))

    def test_tampered_or_missing_artifacts_fall_back_only_to_existing_baseline(self):
        self.repository._artifact_path(self.store_id, self.product_id, self.manifest.artifact_id).write_bytes(b"tampered")
        tampered = ForecastInferenceService(self.repository).predict(self._request())
        self.assertEqual(tampered.state, "baseline_fallback")
        self.assertEqual(len(tampered.estimates), 7)

        self.repository._manifest_path(self.store_id, self.product_id, self.manifest.artifact_id).unlink()
        missing = ForecastInferenceService(self.repository).predict(self._request())
        self.assertEqual(missing.state, "baseline_fallback")

    def test_wrong_store_stale_history_and_live_mode_are_never_served(self):
        service = ForecastInferenceService(self.repository)
        wrong_store = service.predict(self._request(authorized_store_id=uuid4()))
        stale = service.predict(self._request(request_date=self.series.end_date + timedelta(days=2)))
        live_mode = service.predict(self._request(research_mode=False))

        self.assertEqual(wrong_store.warnings, ("denied_store_access",))
        self.assertEqual(stale.warnings, ("history_is_stale",))
        self.assertEqual(live_mode.warnings, ("synthetic_research_artifact_not_for_live_inference",))

    def test_incompatible_or_missing_feature_contract_uses_baseline_fallback(self):
        service = ForecastInferenceService(self.repository)
        incompatible = service.predict(self._request(feature_schema_version="selleros.unknown"))
        missing = service.predict(
            self._request(
                feature_rows=tuple(
                    ForecastFeatureVector(index, ("lag_1",), (float(index),)) for index in range(1, 8)
                )
            )
        )

        self.assertEqual(incompatible.state, "baseline_fallback")
        self.assertEqual(missing.state, "baseline_fallback")

    def test_expired_or_dependency_incompatible_artifact_falls_back(self):
        expiry_clock = lambda: datetime.now(timezone.utc) + timedelta(days=31)
        expired_repository = ForecastArtifactRepository(self.policy, now=expiry_clock)
        expired = ForecastInferenceService(expired_repository).predict(self._request())
        self.assertEqual(expired.state, "baseline_fallback")

        with patch("ml_research.forecast_artifacts.current_dependency_versions", return_value={"joblib": "wrong"}):
            incompatible = ForecastInferenceService(self.repository).predict(self._request())
        self.assertEqual(incompatible.state, "baseline_fallback")

    def test_manual_rollback_and_delete_protect_the_active_artifact(self):
        second = self._persist("v2")
        self.repository.rollback(store_id=self.store_id, product_id=self.product_id, artifact_id=second.artifact_id)
        active_manifest, _ = self.repository.load_active_model(
            store_id=self.store_id,
            product_id=self.product_id,
            feature_schema_version=FEATURE_SCHEMA_VERSION,
        )
        self.assertEqual(active_manifest.artifact_id, second.artifact_id)
        with self.assertRaises(ForecastArtifactError):
            self.repository.delete(store_id=self.store_id, product_id=self.product_id, artifact_id=second.artifact_id)

        self.repository.activate(store_id=self.store_id, product_id=self.product_id, artifact_id=self.manifest.artifact_id)
        self.repository.delete(store_id=self.store_id, product_id=self.product_id, artifact_id=second.artifact_id)
        self.assertFalse(self.repository._artifact_path(self.store_id, self.product_id, second.artifact_id).exists())
