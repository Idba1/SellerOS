"""Signed local registry for verified research artifacts and fail-closed release state."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from uuid import UUID

from ml_research.forecast_artifacts import (
    MODEL_ID,
    ArtifactPolicy,
    ForecastArtifactError,
    ForecastArtifactManifest,
    ForecastArtifactRepository,
)
from ml_research.forecast_features import FEATURE_SCHEMA_VERSION


REGISTRY_FORMAT_VERSION = "selleros.model-registry.v1"
RESEARCH_ONLY = "research_only"
LIVE_QUALIFIED = "live_qualified"


class ModelRegistryError(ValueError):
    """Safe local registry rejection without artifact or credential disclosure."""


@dataclass(frozen=True)
class ModelRegistryPolicy:
    root: Path
    signing_key: bytes
    live_release_enabled: bool = False

    def validate(self) -> None:
        if not self.root.is_absolute():
            raise ModelRegistryError("Registry root must be an absolute local path.")
        if not isinstance(self.signing_key, bytes) or len(self.signing_key) < 32:
            raise ModelRegistryError("Registry signing key must contain at least 32 bytes.")
        if not isinstance(self.live_release_enabled, bool):
            raise ModelRegistryError("Live release flag must be boolean.")


@dataclass(frozen=True)
class RegistryRecord:
    model_id: str
    artifact_id: UUID
    store_id: UUID
    product_id: UUID
    model_version: str
    feature_schema_version: str
    provenance: str
    evaluation_status: str
    qualification_state: str
    training_cutoff: str
    expires_at: str
    artifact_sha256: str
    tenant_applicability: str
    registered_at: str

    def to_payload(self) -> dict[str, str]:
        return {
            "model_id": self.model_id,
            "artifact_id": str(self.artifact_id),
            "store_id": str(self.store_id),
            "product_id": str(self.product_id),
            "model_version": self.model_version,
            "feature_schema_version": self.feature_schema_version,
            "provenance": self.provenance,
            "evaluation_status": self.evaluation_status,
            "qualification_state": self.qualification_state,
            "training_cutoff": self.training_cutoff,
            "expires_at": self.expires_at,
            "artifact_sha256": self.artifact_sha256,
            "tenant_applicability": self.tenant_applicability,
            "registered_at": self.registered_at,
        }

    @classmethod
    def from_payload(cls, payload: object) -> "RegistryRecord":
        if not isinstance(payload, dict):
            raise ModelRegistryError("Registry record is invalid.")
        fields = {
            "model_id",
            "artifact_id",
            "store_id",
            "product_id",
            "model_version",
            "feature_schema_version",
            "provenance",
            "evaluation_status",
            "qualification_state",
            "training_cutoff",
            "expires_at",
            "artifact_sha256",
            "tenant_applicability",
            "registered_at",
        }
        if set(payload) != fields or any(not isinstance(payload[name], str) for name in fields):
            raise ModelRegistryError("Registry record is invalid.")
        try:
            record = cls(
                model_id=payload["model_id"],
                artifact_id=UUID(payload["artifact_id"]),
                store_id=UUID(payload["store_id"]),
                product_id=UUID(payload["product_id"]),
                model_version=payload["model_version"],
                feature_schema_version=payload["feature_schema_version"],
                provenance=payload["provenance"],
                evaluation_status=payload["evaluation_status"],
                qualification_state=payload["qualification_state"],
                training_cutoff=payload["training_cutoff"],
                expires_at=payload["expires_at"],
                artifact_sha256=payload["artifact_sha256"],
                tenant_applicability=payload["tenant_applicability"],
                registered_at=payload["registered_at"],
            )
        except (TypeError, ValueError) as error:
            raise ModelRegistryError("Registry record is invalid.") from error
        if record.model_id != MODEL_ID or record.qualification_state not in {
            RESEARCH_ONLY,
            LIVE_QUALIFIED,
        }:
            raise ModelRegistryError("Registry record is not allowlisted.")
        if record.tenant_applicability != "single_store_product":
            raise ModelRegistryError("Registry tenant applicability is invalid.")
        _parse_timestamp(record.expires_at)
        _parse_timestamp(record.registered_at)
        _require_sha256(record.artifact_sha256)
        return record


@dataclass(frozen=True)
class ReleaseResolution:
    state: str
    artifact_id: UUID | None
    warnings: tuple[str, ...]


class ModelRegistry:
    """Indexes verified artifacts but cannot promote research artifacts to live use."""

    def __init__(
        self,
        repository: ForecastArtifactRepository,
        policy: ModelRegistryPolicy,
        *,
        operator_authorizer: Callable[[str], bool] | None = None,
        now: Callable[[], datetime] | None = None,
    ):
        policy.validate()
        if repository.root != policy.root.resolve(strict=False):
            raise ModelRegistryError("Registry and artifact repository must share one trusted root.")
        self.repository = repository
        self.policy = policy
        self.root = policy.root.resolve(strict=False)
        self._authorizer = operator_authorizer or (lambda _operator_id: False)
        self._now = now or (lambda: datetime.now(timezone.utc))
        if self.root.is_symlink():
            raise ModelRegistryError("Registry root must not be a symbolic link.")

    def register_forecast_artifact(
        self,
        *,
        store_id: UUID,
        product_id: UUID,
        artifact_id: UUID,
        expected_feature_schema: str = FEATURE_SCHEMA_VERSION,
    ) -> RegistryRecord:
        """Index a fully verified artifact without deserializing its model payload."""

        manifest = self.repository.verify_artifact(
            store_id=store_id,
            product_id=product_id,
            artifact_id=artifact_id,
        )
        if (
            expected_feature_schema != FEATURE_SCHEMA_VERSION
            or manifest.feature_schema_version != expected_feature_schema
        ):
            raise ModelRegistryError("Artifact feature schema is incompatible with this registry.")
        record = _record_from_manifest(manifest, self._now())
        records = self._load_records()
        existing = next((item for item in records if item.artifact_id == artifact_id), None)
        if existing is not None:
            if not _same_verified_record(existing, record):
                raise ModelRegistryError("Registered artifact metadata does not match verified manifest.")
            return existing
        self._write_records((*records, record))
        return record

    def activate_research(
        self, *, store_id: UUID, product_id: UUID, artifact_id: UUID, operator_id: str
    ) -> RegistryRecord:
        """Explicitly select a registered research artifact for local research inference."""

        self._require_operator(operator_id)
        record = self._find_record(store_id, product_id, artifact_id)
        if record.qualification_state != RESEARCH_ONLY:
            raise ModelRegistryError("Only research artifacts can be selected by this registry.")
        self.repository.activate(
            store_id=store_id,
            product_id=product_id,
            artifact_id=artifact_id,
        )
        return record

    def rollback_research(
        self, *, store_id: UUID, product_id: UUID, artifact_id: UUID, operator_id: str
    ) -> RegistryRecord:
        """Explicitly roll back to a prior registered research artifact."""

        self._require_operator(operator_id)
        record = self._find_record(store_id, product_id, artifact_id)
        if record.qualification_state != RESEARCH_ONLY:
            raise ModelRegistryError("Only research artifacts can be selected by this registry.")
        self.repository.rollback(
            store_id=store_id,
            product_id=product_id,
            artifact_id=artifact_id,
        )
        return record

    def deactivate_research(
        self, *, store_id: UUID, product_id: UUID, operator_id: str
    ) -> None:
        """Explicitly disable local research inference without deleting a model."""

        self._require_operator(operator_id)
        self.repository.deactivate(store_id=store_id, product_id=product_id)

    def active_research_record(
        self, *, store_id: UUID, product_id: UUID
    ) -> RegistryRecord | None:
        manifest = self.repository.active_manifest(store_id=store_id, product_id=product_id)
        if manifest is None:
            return None
        return self._find_record(store_id, product_id, manifest.artifact_id)

    def resolve_live_release(
        self, *, store_id: UUID, product_id: UUID
    ) -> ReleaseResolution:
        """Fail closed; current signed artifacts are synthetic research-only."""

        if not self.policy.live_release_enabled:
            return ReleaseResolution("fallback", None, ("model_registry_live_release_disabled",))
        return ReleaseResolution(
            "fallback",
            None,
            ("no_qualified_live_model_for_store_product",),
        )

    def _find_record(
        self, store_id: UUID, product_id: UUID, artifact_id: UUID
    ) -> RegistryRecord:
        for record in self._load_records():
            if (
                record.store_id == store_id
                and record.product_id == product_id
                and record.artifact_id == artifact_id
            ):
                return record
        raise ModelRegistryError("No registered artifact is available for this store product.")

    def _require_operator(self, operator_id: str) -> None:
        if not isinstance(operator_id, str) or not operator_id.strip() or not self._authorizer(operator_id):
            raise ModelRegistryError("Operator is not authorized for registry activation.")

    def _registry_path(self) -> Path:
        return _trusted_path(self.root, self.root / "model-registry-v1.json")

    def _load_records(self) -> tuple[RegistryRecord, ...]:
        path = self._registry_path()
        if not path.exists():
            return ()
        payload = _read_json(path)
        required = {"format_version", "records", "updated_at", "hmac_sha256"}
        if set(payload) != required or payload["format_version"] != REGISTRY_FORMAT_VERSION:
            raise ModelRegistryError("Registry document is invalid.")
        if not isinstance(payload["records"], list) or not isinstance(payload["updated_at"], str):
            raise ModelRegistryError("Registry document is invalid.")
        _parse_timestamp(payload["updated_at"])
        signature = payload["hmac_sha256"]
        if not isinstance(signature, str) or not hmac.compare_digest(signature, self._sign({
            "format_version": payload["format_version"],
            "records": payload["records"],
            "updated_at": payload["updated_at"],
        })):
            raise ModelRegistryError("Registry signature is invalid.")
        records = tuple(RegistryRecord.from_payload(item) for item in payload["records"])
        if len({item.artifact_id for item in records}) != len(records):
            raise ModelRegistryError("Registry contains duplicate artifacts.")
        return records

    def _write_records(self, records: tuple[RegistryRecord, ...]) -> None:
        unsigned = {
            "format_version": REGISTRY_FORMAT_VERSION,
            "records": [item.to_payload() for item in records],
            "updated_at": _timestamp(self._now()),
        }
        _write_json_atomic(
            self._registry_path(),
            {**unsigned, "hmac_sha256": self._sign(unsigned)},
        )

    def _sign(self, payload: dict[str, object]) -> str:
        return hmac.new(
            self.policy.signing_key,
            _canonical_json(payload),
            hashlib.sha256,
        ).hexdigest()


def _record_from_manifest(
    manifest: ForecastArtifactManifest, now: datetime
) -> RegistryRecord:
    if manifest.promotion_state != RESEARCH_ONLY:
        raise ModelRegistryError("Only research-only artifacts are supported by the current registry.")
    return RegistryRecord(
        model_id=manifest.model_id,
        artifact_id=manifest.artifact_id,
        store_id=manifest.store_id,
        product_id=manifest.product_id,
        model_version=manifest.model_version,
        feature_schema_version=manifest.feature_schema_version,
        provenance=manifest.provenance,
        evaluation_status="research_evaluation_recorded",
        qualification_state=RESEARCH_ONLY,
        training_cutoff=manifest.training_cutoff,
        expires_at=manifest.expires_at,
        artifact_sha256=manifest.artifact_sha256,
        tenant_applicability="single_store_product",
        registered_at=_timestamp(now),
    )


def _same_verified_record(left: RegistryRecord, right: RegistryRecord) -> bool:
    """Registration time differs across calls; every artifact-derived field must match."""

    return {
        key: value
        for key, value in left.to_payload().items()
        if key != "registered_at"
    } == {
        key: value
        for key, value in right.to_payload().items()
        if key != "registered_at"
    }


def _canonical_json(payload: dict[str, object]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise ModelRegistryError("Registry clock must be timezone-aware.")
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as error:
        raise ModelRegistryError("Registry timestamp is invalid.") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ModelRegistryError("Registry timestamp is invalid.")
    return parsed


def _require_sha256(value: str) -> None:
    if len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise ModelRegistryError("Registry artifact hash is invalid.")


def _trusted_path(root: Path, path: Path) -> Path:
    resolved = path.resolve(strict=False)
    if root not in resolved.parents or (path.exists() and path.is_symlink()):
        raise ModelRegistryError("Registry path is outside the trusted root.")
    return resolved


def _read_json(path: Path) -> dict[str, object]:
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 128 * 1024:
        raise ModelRegistryError("Registry document is unavailable.")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ModelRegistryError("Registry document is invalid.") from error
    if not isinstance(value, dict):
        raise ModelRegistryError("Registry document is invalid.")
    return value


def _write_json_atomic(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = _canonical_json(payload)
    descriptor, name = tempfile.mkstemp(prefix=".registry-", dir=path.parent)
    temporary_path = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    """Private local operator commands; no Django or public API route is exposed."""

    parser = argparse.ArgumentParser(description="Manage local SellerOS research model registry records.")
    parser.add_argument("action", choices=("register", "activate", "rollback", "deactivate", "status"))
    parser.add_argument("--root", required=True)
    parser.add_argument("--store-id", required=True)
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--artifact-id")
    parser.add_argument("--operator-id")
    parser.add_argument("--signing-key-env", default="ML_ARTIFACT_SIGNING_KEY")
    parser.add_argument("--operator-authorization-env", default="ML_REGISTRY_OPERATOR_AUTHORIZED")
    arguments = parser.parse_args(argv)
    try:
        key = os.environ.get(arguments.signing_key_env, "").encode("utf-8")
        operator_allowed = os.environ.get(arguments.operator_authorization_env, "").lower() == "true"
        repository = ForecastArtifactRepository(ArtifactPolicy(root=Path(arguments.root), signing_key=key))
        registry = ModelRegistry(
            repository,
            ModelRegistryPolicy(root=Path(arguments.root), signing_key=key),
            operator_authorizer=lambda operator_id: operator_allowed and bool(operator_id),
        )
        store_id, product_id = UUID(arguments.store_id), UUID(arguments.product_id)
        if arguments.action == "status":
            print(registry.active_research_record(store_id=store_id, product_id=product_id))
            return 0
        if not arguments.operator_id:
            raise ModelRegistryError("Operator identity is required.")
        if arguments.action == "deactivate":
            registry.deactivate_research(store_id=store_id, product_id=product_id, operator_id=arguments.operator_id)
            return 0
        if not arguments.artifact_id:
            raise ModelRegistryError("Artifact identity is required.")
        artifact_id = UUID(arguments.artifact_id)
        if arguments.action == "register":
            registry.register_forecast_artifact(store_id=store_id, product_id=product_id, artifact_id=artifact_id)
        elif arguments.action == "activate":
            registry.activate_research(store_id=store_id, product_id=product_id, artifact_id=artifact_id, operator_id=arguments.operator_id)
        else:
            registry.rollback_research(store_id=store_id, product_id=product_id, artifact_id=artifact_id, operator_id=arguments.operator_id)
    except (ForecastArtifactError, ModelRegistryError, ValueError):
        parser.exit(2, "Registry operation rejected.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
