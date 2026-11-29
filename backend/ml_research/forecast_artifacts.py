"""Governed local artifacts and fail-closed research inference for demand forecasting.

This module is deliberately independent of Django views.  SML-11 permits only
local, signed, synthetic-research artifacts; it does not expose an API or turn
on a live seller feature.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import io
import json
import math
import os
import platform
import tempfile
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path
from typing import Callable, Mapping
from uuid import UUID, uuid4

import joblib
import numpy as np

from apps.forecast.core import HORIZON_DAYS, DailyDemandSeries, assess_eligibility, forecast_product_demand
from ml_research.forecast_features import FEATURE_SCHEMA_VERSION


ARTIFACT_FORMAT_VERSION = "selleros.forecast-artifact.v1"
MODEL_ID = "selleros.product-demand"
SYNTHETIC_RESEARCH_PROVENANCE = "synthetic_research"


class ForecastArtifactError(ValueError):
    """Raised for safe, non-sensitive artifact and inference failures."""


@dataclass(frozen=True)
class ArtifactPolicy:
    root: Path
    signing_key: bytes
    inference_enabled: bool = False
    retention_days: int = 30
    max_history_age_days: int = 1

    def validate(self) -> None:
        if not self.root.is_absolute():
            raise ForecastArtifactError("Artifact root must be an absolute local path.")
        if not isinstance(self.signing_key, bytes) or len(self.signing_key) < 32:
            raise ForecastArtifactError("Artifact signing key must contain at least 32 bytes.")
        if not isinstance(self.inference_enabled, bool):
            raise ForecastArtifactError("Inference flag must be boolean.")
        if not 1 <= self.retention_days <= 365:
            raise ForecastArtifactError("Artifact retention must be between 1 and 365 days.")
        if not 0 <= self.max_history_age_days <= 30:
            raise ForecastArtifactError("Maximum history age must be between 0 and 30 days.")


@dataclass(frozen=True)
class ArtifactWriteRequest:
    store_id: UUID
    product_id: UUID
    estimator: object
    model_version: str
    feature_schema_version: str
    feature_names: tuple[str, ...]
    training_cutoff: date
    dataset_fingerprint: str
    code_revision: str
    evaluation: Mapping[str, object]
    provenance: str = SYNTHETIC_RESEARCH_PROVENANCE


@dataclass(frozen=True)
class ForecastArtifactManifest:
    artifact_format_version: str
    artifact_id: UUID
    model_id: str
    model_version: str
    store_id: UUID
    product_id: UUID
    feature_schema_version: str
    feature_names: tuple[str, ...]
    training_cutoff: str
    provenance: str
    dataset_fingerprint: str
    code_revision: str
    dependency_versions: Mapping[str, str]
    evaluation: Mapping[str, object]
    promotion_state: str
    created_at: str
    expires_at: str
    artifact_sha256: str
    manifest_hmac_sha256: str

    def unsigned_payload(self) -> dict[str, object]:
        return {
            "artifact_format_version": self.artifact_format_version,
            "artifact_id": str(self.artifact_id),
            "model_id": self.model_id,
            "model_version": self.model_version,
            "store_id": str(self.store_id),
            "product_id": str(self.product_id),
            "feature_schema_version": self.feature_schema_version,
            "feature_names": list(self.feature_names),
            "training_cutoff": self.training_cutoff,
            "provenance": self.provenance,
            "dataset_fingerprint": self.dataset_fingerprint,
            "code_revision": self.code_revision,
            "dependency_versions": dict(self.dependency_versions),
            "evaluation": dict(self.evaluation),
            "promotion_state": self.promotion_state,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "artifact_sha256": self.artifact_sha256,
        }

    def to_payload(self) -> dict[str, object]:
        return {**self.unsigned_payload(), "manifest_hmac_sha256": self.manifest_hmac_sha256}

    def validate(self) -> None:
        if self.artifact_format_version != ARTIFACT_FORMAT_VERSION or self.model_id != MODEL_ID:
            raise ForecastArtifactError("Artifact format or model identifier is not allowlisted.")
        _require_nonempty(self.model_version, "model version")
        _require_nonempty(self.feature_schema_version, "feature schema version")
        if not self.feature_names or len(self.feature_names) != len(set(self.feature_names)):
            raise ForecastArtifactError("Artifact feature names must be non-empty and unique.")
        if any(not isinstance(name, str) or not name for name in self.feature_names):
            raise ForecastArtifactError("Artifact feature names are invalid.")
        _parse_iso_date(self.training_cutoff, "training cutoff")
        if self.provenance != SYNTHETIC_RESEARCH_PROVENANCE:
            raise ForecastArtifactError("Artifact provenance is not approved for local research.")
        _require_sha256(self.dataset_fingerprint, "dataset fingerprint")
        _require_nonempty(self.code_revision, "code revision")
        if set(self.dependency_versions) != {"joblib", "numpy", "python", "scikit-learn"}:
            raise ForecastArtifactError("Artifact dependency metadata is incomplete.")
        if any(not isinstance(value, str) or not value for value in self.dependency_versions.values()):
            raise ForecastArtifactError("Artifact dependency metadata is invalid.")
        if not isinstance(self.evaluation, Mapping) or not self.evaluation:
            raise ForecastArtifactError("Artifact evaluation evidence is required.")
        if self.promotion_state != "research_only":
            raise ForecastArtifactError("Only research-only artifacts are allowed.")
        created_at = _parse_utc_timestamp(self.created_at, "created timestamp")
        expires_at = _parse_utc_timestamp(self.expires_at, "expiry timestamp")
        if expires_at <= created_at:
            raise ForecastArtifactError("Artifact expiry must follow creation.")
        _require_sha256(self.artifact_sha256, "artifact hash")
        _require_sha256(self.manifest_hmac_sha256, "manifest signature")

    @classmethod
    def from_payload(cls, payload: object) -> "ForecastArtifactManifest":
        if not isinstance(payload, dict):
            raise ForecastArtifactError("Artifact manifest is invalid.")
        try:
            manifest = cls(
                artifact_format_version=_require_mapping_text(payload, "artifact_format_version"),
                artifact_id=UUID(_require_mapping_text(payload, "artifact_id")),
                model_id=_require_mapping_text(payload, "model_id"),
                model_version=_require_mapping_text(payload, "model_version"),
                store_id=UUID(_require_mapping_text(payload, "store_id")),
                product_id=UUID(_require_mapping_text(payload, "product_id")),
                feature_schema_version=_require_mapping_text(payload, "feature_schema_version"),
                feature_names=_require_text_tuple(payload, "feature_names"),
                training_cutoff=_require_mapping_text(payload, "training_cutoff"),
                provenance=_require_mapping_text(payload, "provenance"),
                dataset_fingerprint=_require_mapping_text(payload, "dataset_fingerprint"),
                code_revision=_require_mapping_text(payload, "code_revision"),
                dependency_versions=_require_text_mapping(payload, "dependency_versions"),
                evaluation=_require_mapping(payload, "evaluation"),
                promotion_state=_require_mapping_text(payload, "promotion_state"),
                created_at=_require_mapping_text(payload, "created_at"),
                expires_at=_require_mapping_text(payload, "expires_at"),
                artifact_sha256=_require_mapping_text(payload, "artifact_sha256"),
                manifest_hmac_sha256=_require_mapping_text(payload, "manifest_hmac_sha256"),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ForecastArtifactError("Artifact manifest is invalid.") from error
        manifest.validate()
        return manifest


@dataclass(frozen=True)
class ActiveArtifactPointer:
    store_id: UUID
    product_id: UUID
    artifact_id: UUID
    activated_at: str
    hmac_sha256: str

    def unsigned_payload(self) -> dict[str, str]:
        return {
            "store_id": str(self.store_id),
            "product_id": str(self.product_id),
            "artifact_id": str(self.artifact_id),
            "activated_at": self.activated_at,
        }

    def to_payload(self) -> dict[str, str]:
        return {**self.unsigned_payload(), "hmac_sha256": self.hmac_sha256}


@dataclass(frozen=True)
class ForecastFeatureVector:
    horizon_day: int
    feature_names: tuple[str, ...]
    feature_values: tuple[float, ...]


@dataclass(frozen=True)
class ForecastInferenceRequest:
    store_id: UUID
    product_id: UUID
    authorized_store_id: UUID
    series: DailyDemandSeries
    feature_schema_version: str
    feature_rows: tuple[ForecastFeatureVector, ...]
    history_as_of: date
    request_date: date
    research_mode: bool


@dataclass(frozen=True)
class ForecastInferenceResult:
    state: str
    method: str | None
    model_version: str | None
    artifact_id: UUID | None
    estimates: tuple[float, ...]
    warnings: tuple[str, ...]


class ForecastArtifactRepository:
    """Local signed artifact store.  Persisting does not activate an artifact."""

    def __init__(self, policy: ArtifactPolicy, now: Callable[[], datetime] | None = None):
        policy.validate()
        self.policy = policy
        self._now = now or (lambda: datetime.now(timezone.utc))
        self.root = policy.root.resolve(strict=False)
        self.root.mkdir(parents=True, exist_ok=True)
        if self.root.is_symlink():
            raise ForecastArtifactError("Artifact root must not be a symbolic link.")

    def persist(self, request: ArtifactWriteRequest) -> ForecastArtifactManifest:
        _validate_write_request(request)
        series_directory = self._series_directory(request.store_id, request.product_id)
        series_directory.mkdir(parents=True, exist_ok=True)
        artifact_id = uuid4()
        artifact_path = self._artifact_path(request.store_id, request.product_id, artifact_id)
        if artifact_path.exists():
            raise ForecastArtifactError("Artifact identifier collision.")
        temporary_path = artifact_path.with_suffix(".writing")
        try:
            joblib.dump({"model": request.estimator}, temporary_path)
            artifact_bytes = self._read_local_file(temporary_path)
            artifact_hash = _sha256_bytes(artifact_bytes)
            os.replace(temporary_path, artifact_path)
            _restrict_permissions(artifact_path)
            created = self._now()
            created_at = _utc_timestamp(created)
            expires_at = _utc_timestamp(created + timedelta(days=self.policy.retention_days))
            unsigned = ForecastArtifactManifest(
                artifact_format_version=ARTIFACT_FORMAT_VERSION,
                artifact_id=artifact_id,
                model_id=MODEL_ID,
                model_version=request.model_version,
                store_id=request.store_id,
                product_id=request.product_id,
                feature_schema_version=request.feature_schema_version,
                feature_names=request.feature_names,
                training_cutoff=request.training_cutoff.isoformat(),
                provenance=request.provenance,
                dataset_fingerprint=request.dataset_fingerprint,
                code_revision=request.code_revision,
                dependency_versions=current_dependency_versions(),
                evaluation=dict(request.evaluation),
                promotion_state="research_only",
                created_at=created_at,
                expires_at=expires_at,
                artifact_sha256=artifact_hash,
                manifest_hmac_sha256="0" * 64,
            )
            signature = self._sign(unsigned.unsigned_payload())
            manifest = ForecastArtifactManifest(**{**asdict(unsigned), "manifest_hmac_sha256": signature})
            manifest.validate()
            self._write_json_atomic(self._manifest_path(request.store_id, request.product_id, artifact_id), manifest.to_payload())
            return manifest
        except Exception:
            temporary_path.unlink(missing_ok=True)
            if artifact_path.exists() and not self._manifest_path(request.store_id, request.product_id, artifact_id).exists():
                artifact_path.unlink()
            raise

    def activate(self, *, store_id: UUID, product_id: UUID, artifact_id: UUID) -> ActiveArtifactPointer:
        manifest = self.load_manifest(store_id=store_id, product_id=product_id, artifact_id=artifact_id)
        self._verified_artifact_bytes(manifest)
        pointer = ActiveArtifactPointer(
            store_id=store_id,
            product_id=product_id,
            artifact_id=manifest.artifact_id,
            activated_at=_utc_timestamp(self._now()),
            hmac_sha256="0" * 64,
        )
        signature = self._sign(pointer.unsigned_payload())
        signed = ActiveArtifactPointer(**{**asdict(pointer), "hmac_sha256": signature})
        self._write_json_atomic(self._active_path(store_id, product_id), signed.to_payload())
        return signed

    def rollback(self, *, store_id: UUID, product_id: UUID, artifact_id: UUID) -> ActiveArtifactPointer:
        """Manually point a series at an already verified historical artifact."""

        return self.activate(store_id=store_id, product_id=product_id, artifact_id=artifact_id)

    def deactivate(self, *, store_id: UUID, product_id: UUID) -> None:
        """Remove only the signed local pointer; keep the verified artifact intact."""

        pointer = self._read_active_optional(store_id, product_id)
        if pointer is None:
            raise ForecastArtifactError("No active artifact is configured for this store product.")
        self._active_path(store_id, product_id).unlink(missing_ok=False)

    def verify_artifact(
        self,
        *,
        store_id: UUID,
        product_id: UUID,
        artifact_id: UUID,
    ) -> ForecastArtifactManifest:
        """Verify metadata, scope, expiry and content hash without deserializing."""

        manifest = self.load_manifest(
            store_id=store_id,
            product_id=product_id,
            artifact_id=artifact_id,
        )
        self._verified_artifact_bytes(manifest)
        return manifest

    def active_manifest(
        self, *, store_id: UUID, product_id: UUID
    ) -> ForecastArtifactManifest | None:
        """Return a verified active manifest without loading its joblib payload."""

        pointer = self._read_active_optional(store_id, product_id)
        if pointer is None:
            return None
        return self.verify_artifact(
            store_id=store_id,
            product_id=product_id,
            artifact_id=pointer.artifact_id,
        )

    def delete(self, *, store_id: UUID, product_id: UUID, artifact_id: UUID) -> None:
        self.load_manifest(store_id=store_id, product_id=product_id, artifact_id=artifact_id, enforce_expiry=False)
        pointer = self._read_active_optional(store_id, product_id)
        if pointer and pointer.artifact_id == artifact_id:
            raise ForecastArtifactError("Deactivate or roll back the active artifact before deletion.")
        self._artifact_path(store_id, product_id, artifact_id).unlink(missing_ok=False)
        self._manifest_path(store_id, product_id, artifact_id).unlink(missing_ok=False)

    def load_manifest(
        self,
        *,
        store_id: UUID,
        product_id: UUID,
        artifact_id: UUID,
        enforce_expiry: bool = True,
    ) -> ForecastArtifactManifest:
        payload = self._read_json(self._manifest_path(store_id, product_id, artifact_id))
        manifest = ForecastArtifactManifest.from_payload(payload)
        if manifest.store_id != store_id or manifest.product_id != product_id or manifest.artifact_id != artifact_id:
            raise ForecastArtifactError("Artifact tenant binding is invalid.")
        if not hmac.compare_digest(manifest.manifest_hmac_sha256, self._sign(manifest.unsigned_payload())):
            raise ForecastArtifactError("Artifact manifest signature is invalid.")
        if enforce_expiry and _parse_utc_timestamp(manifest.expires_at, "expiry timestamp") <= self._now():
            raise ForecastArtifactError("Artifact has expired.")
        if manifest.dependency_versions != current_dependency_versions():
            raise ForecastArtifactError("Artifact dependencies are incompatible with this environment.")
        return manifest

    def load_active_model(
        self,
        *,
        store_id: UUID,
        product_id: UUID,
        feature_schema_version: str,
    ) -> tuple[ForecastArtifactManifest, object]:
        pointer = self._read_active_optional(store_id, product_id)
        if pointer is None:
            raise ForecastArtifactError("No active artifact is configured for this store product.")
        manifest = self.load_manifest(store_id=store_id, product_id=product_id, artifact_id=pointer.artifact_id)
        if manifest.feature_schema_version != feature_schema_version:
            raise ForecastArtifactError("Artifact feature schema is incompatible.")
        artifact_bytes = self._verified_artifact_bytes(manifest)
        # The signature and content hash are both validated before deserialization.
        try:
            payload = joblib.load(io.BytesIO(artifact_bytes))
        except Exception as error:
            raise ForecastArtifactError("Verified artifact could not be loaded.") from error
        if not isinstance(payload, dict) or set(payload) != {"model"} or not hasattr(payload["model"], "predict"):
            raise ForecastArtifactError("Artifact model payload is invalid.")
        return manifest, payload["model"]

    def _verified_artifact_bytes(self, manifest: ForecastArtifactManifest) -> bytes:
        artifact_bytes = self._read_local_file(
            self._artifact_path(manifest.store_id, manifest.product_id, manifest.artifact_id)
        )
        if not hmac.compare_digest(_sha256_bytes(artifact_bytes), manifest.artifact_sha256):
            raise ForecastArtifactError("Artifact integrity verification failed.")
        return artifact_bytes

    def _read_active_optional(self, store_id: UUID, product_id: UUID) -> ActiveArtifactPointer | None:
        path = self._active_path(store_id, product_id)
        if not path.exists():
            return None
        payload = self._read_json(path)
        try:
            pointer = ActiveArtifactPointer(
                store_id=UUID(_require_mapping_text(payload, "store_id")),
                product_id=UUID(_require_mapping_text(payload, "product_id")),
                artifact_id=UUID(_require_mapping_text(payload, "artifact_id")),
                activated_at=_require_mapping_text(payload, "activated_at"),
                hmac_sha256=_require_mapping_text(payload, "hmac_sha256"),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ForecastArtifactError("Active artifact pointer is invalid.") from error
        _parse_utc_timestamp(pointer.activated_at, "activation timestamp")
        _require_sha256(pointer.hmac_sha256, "active pointer signature")
        if pointer.store_id != store_id or pointer.product_id != product_id:
            raise ForecastArtifactError("Active artifact pointer tenant binding is invalid.")
        if not hmac.compare_digest(pointer.hmac_sha256, self._sign(pointer.unsigned_payload())):
            raise ForecastArtifactError("Active artifact pointer signature is invalid.")
        return pointer

    def _series_directory(self, store_id: UUID, product_id: UUID) -> Path:
        path = self.root / str(store_id) / str(product_id)
        return self._allowlisted_path(path)

    def _artifact_path(self, store_id: UUID, product_id: UUID, artifact_id: UUID) -> Path:
        return self._allowlisted_path(self._series_directory(store_id, product_id) / f"{artifact_id}.joblib")

    def _manifest_path(self, store_id: UUID, product_id: UUID, artifact_id: UUID) -> Path:
        return self._allowlisted_path(self._series_directory(store_id, product_id) / f"{artifact_id}.json")

    def _active_path(self, store_id: UUID, product_id: UUID) -> Path:
        return self._allowlisted_path(self._series_directory(store_id, product_id) / "active.json")

    def _allowlisted_path(self, path: Path) -> Path:
        resolved = path.resolve(strict=False)
        if resolved != self.root and self.root not in resolved.parents:
            raise ForecastArtifactError("Artifact path is outside the trusted root.")
        if path.exists() and path.is_symlink():
            raise ForecastArtifactError("Symbolic links are not allowed in artifact storage.")
        return resolved

    def _read_local_file(self, path: Path) -> bytes:
        path = self._allowlisted_path(path)
        if not path.is_file() or path.is_symlink():
            raise ForecastArtifactError("Trusted artifact file is missing or invalid.")
        if path.stat().st_size > 50 * 1024 * 1024:
            raise ForecastArtifactError("Artifact file exceeds the local research size limit.")
        return path.read_bytes()

    def _read_json(self, path: Path) -> dict[str, object]:
        raw = self._read_local_file(path)
        if len(raw) > 128 * 1024:
            raise ForecastArtifactError("Artifact metadata exceeds the local research size limit.")
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ForecastArtifactError("Artifact metadata is invalid.") from error
        if not isinstance(value, dict):
            raise ForecastArtifactError("Artifact metadata is invalid.")
        return value

    def _write_json_atomic(self, path: Path, payload: Mapping[str, object]) -> None:
        encoded = _canonical_json(payload)
        self._write_bytes_atomic(path, encoded)

    def _write_bytes_atomic(self, path: Path, payload: bytes) -> None:
        path = self._allowlisted_path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(prefix=".writing-", dir=path.parent)
        temporary_path = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            _restrict_permissions(temporary_path)
            os.replace(temporary_path, path)
            _restrict_permissions(path)
        finally:
            temporary_path.unlink(missing_ok=True)

    def _sign(self, payload: Mapping[str, object]) -> str:
        return hmac.new(self.policy.signing_key, _canonical_json(payload), hashlib.sha256).hexdigest()


class ForecastInferenceService:
    """Fail-closed inference facade; callers must perform their own server-side auth lookup."""

    def __init__(self, repository: ForecastArtifactRepository):
        self.repository = repository

    def predict(self, request: ForecastInferenceRequest) -> ForecastInferenceResult:
        if request.store_id != request.authorized_store_id:
            return _unavailable("denied_store_access")
        if not self.repository.policy.inference_enabled:
            return _unavailable("forecast_ml_inference_disabled")
        if request.store_id != request.series.store_id or request.product_id != request.series.product_id:
            return _unavailable("series_tenant_binding_invalid")
        if not request.research_mode:
            return _unavailable("synthetic_research_artifact_not_for_live_inference")
        if request.history_as_of != request.series.end_date:
            return _unavailable("history_as_of_does_not_match_series")
        age = (request.request_date - request.history_as_of).days
        if age < 0 or age > self.repository.policy.max_history_age_days:
            return _unavailable("history_is_stale")
        eligibility = assess_eligibility(request.series)
        if not eligibility.eligible:
            return _unavailable(*eligibility.reasons)
        try:
            manifest, model = self.repository.load_active_model(
                store_id=request.store_id,
                product_id=request.product_id,
                feature_schema_version=request.feature_schema_version,
            )
            matrix = _validated_feature_matrix(request.feature_rows, manifest)
            estimates = np.asarray(model.predict(matrix), dtype=float)
            if estimates.shape != (HORIZON_DAYS,) or not np.all(np.isfinite(estimates)):
                raise ForecastArtifactError("Artifact produced invalid forecast values.")
        except ForecastArtifactError as error:
            return _baseline_or_unavailable(request.series, str(error))
        return ForecastInferenceResult(
            state="research_available",
            method=f"artifact:{manifest.model_id}",
            model_version=manifest.model_version,
            artifact_id=manifest.artifact_id,
            estimates=tuple(float(max(value, 0.0)) for value in estimates),
            warnings=("synthetic_research_only_not_live_qualified",),
        )


def current_dependency_versions() -> dict[str, str]:
    return {
        "joblib": version("joblib"),
        "numpy": version("numpy"),
        "python": platform.python_version(),
        "scikit-learn": version("scikit-learn"),
    }


def main(argv: list[str] | None = None) -> int:
    """Manual activation, rollback and deletion only; artifact creation stays in reviewed code."""

    parser = argparse.ArgumentParser(description="Manage signed local SellerOS research forecast artifacts.")
    parser.add_argument("action", choices=("activate", "rollback", "delete"))
    parser.add_argument("--root", required=True, help="Absolute ignored local artifact root.")
    parser.add_argument("--store-id", required=True)
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--artifact-id", required=True)
    parser.add_argument("--signing-key-env", default="ML_ARTIFACT_SIGNING_KEY")
    arguments = parser.parse_args(argv)
    key = os.environ.get(arguments.signing_key_env, "").encode("utf-8")
    try:
        repository = ForecastArtifactRepository(ArtifactPolicy(root=Path(arguments.root), signing_key=key))
        store_id, product_id, artifact_id = UUID(arguments.store_id), UUID(arguments.product_id), UUID(arguments.artifact_id)
        if arguments.action == "activate":
            repository.activate(store_id=store_id, product_id=product_id, artifact_id=artifact_id)
        elif arguments.action == "rollback":
            repository.rollback(store_id=store_id, product_id=product_id, artifact_id=artifact_id)
        else:
            repository.delete(store_id=store_id, product_id=product_id, artifact_id=artifact_id)
    except (ForecastArtifactError, ValueError):
        parser.exit(2, "Artifact operation rejected.\n")
    return 0


def _validated_feature_matrix(rows: tuple[ForecastFeatureVector, ...], manifest: ForecastArtifactManifest) -> np.ndarray:
    if len(rows) != HORIZON_DAYS:
        raise ForecastArtifactError("Inference requires exactly seven direct-horizon feature rows.")
    ordered = tuple(sorted(rows, key=lambda row: row.horizon_day))
    if tuple(row.horizon_day for row in ordered) != tuple(range(1, HORIZON_DAYS + 1)):
        raise ForecastArtifactError("Inference horizon rows are incomplete or duplicated.")
    matrix = []
    for row in ordered:
        if row.feature_names != manifest.feature_names or len(row.feature_values) != len(manifest.feature_names):
            raise ForecastArtifactError("Inference features do not match the artifact schema.")
        if any(not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) for value in row.feature_values):
            raise ForecastArtifactError("Inference features must be finite numbers.")
        matrix.append(tuple(float(value) for value in row.feature_values))
    return np.asarray(matrix, dtype=float)


def _baseline_or_unavailable(series: DailyDemandSeries, warning: str) -> ForecastInferenceResult:
    fallback = forecast_product_demand(series)
    if fallback.state == "available":
        return ForecastInferenceResult(
            state="baseline_fallback",
            method=f"baseline:{fallback.method}",
            model_version=None,
            artifact_id=None,
            estimates=fallback.estimates,
            warnings=("ml_artifact_unavailable", warning),
        )
    return _unavailable("ml_artifact_unavailable", warning)


def _unavailable(*warnings: str) -> ForecastInferenceResult:
    return ForecastInferenceResult("unavailable", None, None, None, (), tuple(warnings))


def _validate_write_request(request: ArtifactWriteRequest) -> None:
    _require_nonempty(request.model_version, "model version")
    if request.feature_schema_version != FEATURE_SCHEMA_VERSION:
        raise ForecastArtifactError("Only the approved product-demand feature schema may be stored.")
    if not request.feature_names or len(request.feature_names) != len(set(request.feature_names)):
        raise ForecastArtifactError("Artifact feature names must be non-empty and unique.")
    if request.provenance != SYNTHETIC_RESEARCH_PROVENANCE:
        raise ForecastArtifactError("Only synthetic research provenance is approved.")
    _require_sha256(request.dataset_fingerprint, "dataset fingerprint")
    _require_nonempty(request.code_revision, "code revision")
    if not isinstance(request.training_cutoff, date) or isinstance(request.training_cutoff, datetime):
        raise ForecastArtifactError("Training cutoff must be a date.")
    if not isinstance(request.evaluation, Mapping) or not request.evaluation:
        raise ForecastArtifactError("Artifact evaluation evidence is required.")
    try:
        _canonical_json(dict(request.evaluation))
    except (TypeError, ValueError) as error:
        raise ForecastArtifactError("Artifact evaluation evidence must be JSON-compatible.") from error


def _canonical_json(payload: Mapping[str, object]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _utc_timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise ForecastArtifactError("Artifact clock must produce timezone-aware UTC timestamps.")
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_utc_timestamp(value: str, name: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as error:
        raise ForecastArtifactError(f"Artifact {name} is invalid.") from error
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ForecastArtifactError(f"Artifact {name} must use UTC.")
    return parsed


def _parse_iso_date(value: str, name: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise ForecastArtifactError(f"Artifact {name} is invalid.") from error


def _require_sha256(value: str, name: str) -> None:
    if not isinstance(value, str) or len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise ForecastArtifactError(f"Artifact {name} must be a lowercase SHA-256 digest.")


def _require_nonempty(value: object, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ForecastArtifactError(f"Artifact {name} must be non-empty.")


def _require_mapping_text(payload: Mapping[str, object], name: str) -> str:
    value = payload[name]
    if not isinstance(value, str):
        raise ForecastArtifactError("Artifact metadata is invalid.")
    return value


def _require_mapping(payload: Mapping[str, object], name: str) -> Mapping[str, object]:
    value = payload[name]
    if not isinstance(value, Mapping):
        raise ForecastArtifactError("Artifact metadata is invalid.")
    return value


def _require_text_mapping(payload: Mapping[str, object], name: str) -> Mapping[str, str]:
    value = _require_mapping(payload, name)
    if any(not isinstance(key, str) or not isinstance(item, str) for key, item in value.items()):
        raise ForecastArtifactError("Artifact metadata is invalid.")
    return dict(value)


def _require_text_tuple(payload: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = payload[name]
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ForecastArtifactError("Artifact metadata is invalid.")
    return tuple(value)


def _restrict_permissions(path: Path) -> None:
    try:
        path.chmod(0o600)
    except OSError:
        # Windows ACLs remain outside this local research module; content integrity is mandatory.
        pass


if __name__ == "__main__":
    raise SystemExit(main())
