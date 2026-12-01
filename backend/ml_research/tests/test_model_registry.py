from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

import numpy as np
from sklearn.linear_model import Ridge

from ml_research.forecast_artifacts import (
    ArtifactPolicy,
    ArtifactWriteRequest,
    ForecastArtifactError,
    ForecastArtifactRepository,
)
from ml_research.forecast_features import FEATURE_SCHEMA_VERSION
from ml_research.model_registry import (
    ModelRegistry,
    ModelRegistryError,
    ModelRegistryPolicy,
)


class ModelRegistryTests(TestCase):
    def setUp(self):
        self.temporary_directory = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(self.temporary_directory.cleanup)
        self.store_id = uuid4()
        self.product_id = uuid4()
        self.key = b"r" * 32
        self.root = (Path(self.temporary_directory.name) / "ml-artifacts").resolve()
        self.repository = ForecastArtifactRepository(
            ArtifactPolicy(root=self.root, signing_key=self.key)
        )
        self.registry = ModelRegistry(
            self.repository,
            ModelRegistryPolicy(root=self.root, signing_key=self.key),
            operator_authorizer=lambda operator_id: operator_id == "reviewed-operator",
        )
        self.first = self._persist("registry-v1")
        self.second = self._persist("registry-v2")

    def _persist(self, version):
        return self.repository.persist(self._request(version))

    def _request(self, version):
        estimator = Ridge().fit(
            np.asarray([[1, 1], [2, 2], [3, 3], [4, 4]], dtype=float),
            np.asarray([2, 3, 4, 5], dtype=float),
        )
        return ArtifactWriteRequest(
            store_id=self.store_id,
            product_id=self.product_id,
            estimator=estimator,
            model_version=version,
            feature_schema_version=FEATURE_SCHEMA_VERSION,
            feature_names=("lag_1", "horizon_day"),
            training_cutoff=date(2026, 3, 11),
            dataset_fingerprint="a" * 64,
            code_revision="sml-36-test",
            evaluation={"promotion_recommendation": "research_only"},
        )

    def test_verified_research_record_has_safe_metadata_and_is_idempotent(self):
        first = self.registry.register_forecast_artifact(
            store_id=self.store_id,
            product_id=self.product_id,
            artifact_id=self.first.artifact_id,
        )
        repeated = self.registry.register_forecast_artifact(
            store_id=self.store_id,
            product_id=self.product_id,
            artifact_id=self.first.artifact_id,
        )

        self.assertEqual(first, repeated)
        self.assertEqual(first.qualification_state, "research_only")
        self.assertEqual(first.tenant_applicability, "single_store_product")
        self.assertEqual(first.feature_schema_version, FEATURE_SCHEMA_VERSION)
        self.assertNotIn("evaluation", first.to_payload())
        self.registry._registry_path().write_text("{}", encoding="utf-8")
        with self.assertRaises(ModelRegistryError):
            self.registry.activate_research(
                store_id=self.store_id,
                product_id=self.product_id,
                artifact_id=self.first.artifact_id,
                operator_id="reviewed-operator",
            )

    def test_unauthorized_activation_is_denied_and_operator_can_rollback_or_deactivate(self):
        for artifact in (self.first, self.second):
            self.registry.register_forecast_artifact(
                store_id=self.store_id,
                product_id=self.product_id,
                artifact_id=artifact.artifact_id,
            )
        with self.assertRaises(ModelRegistryError):
            self.registry.activate_research(
                store_id=self.store_id,
                product_id=self.product_id,
                artifact_id=self.first.artifact_id,
                operator_id="unapproved",
            )

        self.registry.activate_research(
            store_id=self.store_id,
            product_id=self.product_id,
            artifact_id=self.first.artifact_id,
            operator_id="reviewed-operator",
        )
        self.registry.rollback_research(
            store_id=self.store_id,
            product_id=self.product_id,
            artifact_id=self.second.artifact_id,
            operator_id="reviewed-operator",
        )
        active = self.registry.active_research_record(
            store_id=self.store_id, product_id=self.product_id
        )
        self.assertEqual(active.artifact_id, self.second.artifact_id)
        self.registry.deactivate_research(
            store_id=self.store_id,
            product_id=self.product_id,
            operator_id="reviewed-operator",
        )
        self.assertIsNone(
            self.registry.active_research_record(
                store_id=self.store_id, product_id=self.product_id
            )
        )

    def test_tampered_expired_and_incompatible_artifacts_are_not_registered(self):
        self.repository._artifact_path(
            self.store_id, self.product_id, self.first.artifact_id
        ).write_bytes(b"tampered")
        with self.assertRaises(ForecastArtifactError):
            self.registry.register_forecast_artifact(
                store_id=self.store_id,
                product_id=self.product_id,
                artifact_id=self.first.artifact_id,
            )

        expired_repository = ForecastArtifactRepository(
            ArtifactPolicy(root=self.root, signing_key=self.key),
            now=lambda: datetime.now(timezone.utc) + timedelta(days=31),
        )
        expired_registry = ModelRegistry(
            expired_repository,
            ModelRegistryPolicy(root=self.root, signing_key=self.key),
        )
        with self.assertRaises(ForecastArtifactError):
            expired_registry.register_forecast_artifact(
                store_id=self.store_id,
                product_id=self.product_id,
                artifact_id=self.second.artifact_id,
            )
        with self.assertRaises(ModelRegistryError):
            self.registry.register_forecast_artifact(
                store_id=self.store_id,
                product_id=self.product_id,
                artifact_id=self.second.artifact_id,
                expected_feature_schema="selleros.unknown",
            )
        with self.assertRaises(ForecastArtifactError):
            self.repository.persist(
                replace(self._request("unapproved-provenance"), provenance="seller_export")
            )
    def test_live_resolution_remains_disabled_without_a_qualified_artifact(self):
        disabled = self.registry.resolve_live_release(
            store_id=self.store_id, product_id=self.product_id
        )
        enabled_policy = ModelRegistry(
            self.repository,
            ModelRegistryPolicy(
                root=self.root, signing_key=self.key, live_release_enabled=True
            ),
        ).resolve_live_release(store_id=self.store_id, product_id=self.product_id)

        self.assertEqual(disabled.warnings, ("model_registry_live_release_disabled",))
        self.assertEqual(enabled_policy.warnings, ("no_qualified_live_model_for_store_product",))
