# SellerOS local model registry and release controls

SML-36 adds a small signed local registry above SML-11 forecast artifacts. It indexes only a verified artifact manifest; it does not deserialize a model while registering it and is not a Django API, database table, scheduler, cloud service, or public administration interface.

## Registry boundary

The registry file is `model-registry-v1.json` under the already ignored local artifact root `backend/var/ml-artifacts/`. Its HMAC uses the same private local signing key as the artifact repository. A record contains the allowlisted model ID, artifact hash, model/version/schema metadata, synthetic provenance, evaluation-status label, training cutoff, expiry, one-store/one-product applicability, and registration time. It deliberately excludes an estimator payload, raw training rows, customer data, prompts, credentials, and raw evaluation values.

Current SML-11 artifacts are permanently recorded as `research_only`. They may be explicitly registered and selected for local synthetic research, but cannot become `live_qualified` through this registry. A live resolution is always a safe fallback: disabled when `live_release_enabled` is false, and unavailable for a qualified release when it is true because no qualified live model exists.

## Verification and operator controls

Registration first validates the trusted root/path, signed manifest, store/product binding, expiry, dependency versions, expected feature schema, and artifact SHA-256 without loading joblib. A corrupt, expired, incompatible, out-of-scope, or non-synthetic artifact is rejected. Registry metadata is separately HMAC-signed and rejects tampering.

Local research activation, rollback, and deactivation require an explicit operator ID and a private local authorization environment flag. There is no browser route or client-controlled artifact path. `rollback` can select any prior registered artifact for the same store/product. `deactivate` removes only the active pointer and retains the verified artifact. The existing SML-11 `delete` command can remove an inactive artifact only after deactivation or rollback.

```powershell
$env:ML_ARTIFACT_SIGNING_KEY = "<private-32-plus-byte-key>"
$env:ML_REGISTRY_OPERATOR_AUTHORIZED = "true"
$artifactRoot = (Resolve-Path backend/var/ml-artifacts).Path
Push-Location backend
try {
  & ./.venv-ml/Scripts/python.exe -m ml_research.model_registry register --root $artifactRoot --store-id <store-uuid> --product-id <product-uuid> --artifact-id <artifact-uuid> --operator-id <local-operator>
  & ./.venv-ml/Scripts/python.exe -m ml_research.model_registry activate --root $artifactRoot --store-id <store-uuid> --product-id <product-uuid> --artifact-id <artifact-uuid> --operator-id <local-operator>
  & ./.venv-ml/Scripts/python.exe -m ml_research.model_registry rollback --root $artifactRoot --store-id <store-uuid> --product-id <product-uuid> --artifact-id <prior-artifact-uuid> --operator-id <local-operator>
  & ./.venv-ml/Scripts/python.exe -m ml_research.model_registry deactivate --root $artifactRoot --store-id <store-uuid> --product-id <product-uuid> --operator-id <local-operator>
} finally {
  Pop-Location
  Remove-Item Env:ML_REGISTRY_OPERATOR_AUTHORIZED
  Remove-Item Env:ML_ARTIFACT_SIGNING_KEY
}
```

This local authorization flag is a command guard, not a replacement for production identity/authorization design. Do not use these commands to claim that a seller model is released.

## Retention and release procedure

Artifacts retain the existing 30-day expiry. Expired entries cannot register or activate. Registry metadata remains ignored/local and should be removed with its artifact root during the same approved retention cleanup; no automatic deletion job is introduced. Never delete an active artifact. First deactivate it or roll back to an already verified replacement, then use the existing SML-11 explicit delete command.

Before any future live release, the project must separately approve feature-specific acceptance thresholds, independent data/evaluation, model provenance, human review, privacy/retention, authentication/authorization, monitoring, and rollback ownership. The registry alone does not qualify a model, enable an inference flag, or authorize automatic business actions.
