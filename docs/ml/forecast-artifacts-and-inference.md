# SellerOS governed forecast artifacts and research inference

SML-11 stores only signed, synthetic-research forecast artifacts under the ignored local directory `backend/var/ml-artifacts/`. This is not a web endpoint, a production release, or a claim of seller forecast accuracy.

## Artifact boundary

Each artifact is bound to one store UUID and product UUID. Its JSON manifest contains the model ID and version, feature schema and names, training cutoff, synthetic provenance, dataset fingerprint, dependency versions, evaluation evidence, SHA-256 binary hash, creation/expiry timestamps, and an HMAC-SHA-256 signature. The local signing key must remain private and contain at least 32 bytes. Never deserialize a joblib file that has not passed the trusted-root, signature, tenant-binding, hash, expiry, and dependency checks.

The artifact root is not served by Django and is excluded from Git. Artifacts expire after 30 days. Writing an artifact does not activate it. Inference is disabled by default through `FORECAST_ML_INFERENCE_ENABLED=false`; this task adds no API or UI.

## Local operator controls

Set a private signing key only in the local environment, never in Git or frontend variables. The root must be an absolute path.

```powershell
$env:ML_ARTIFACT_SIGNING_KEY = & backend/.venv/Scripts/python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
$artifactRoot = (Resolve-Path backend/var/ml-artifacts).Path
Push-Location backend
try {
    & ./.venv-ml/Scripts/python.exe -m ml_research.forecast_artifacts activate --root $artifactRoot --store-id <store-uuid> --product-id <product-uuid> --artifact-id <artifact-uuid>
    & ./.venv-ml/Scripts/python.exe -m ml_research.forecast_artifacts rollback --root $artifactRoot --store-id <store-uuid> --product-id <product-uuid> --artifact-id <prior-artifact-uuid>
    & ./.venv-ml/Scripts/python.exe -m ml_research.forecast_artifacts delete --root $artifactRoot --store-id <store-uuid> --product-id <product-uuid> --artifact-id <inactive-artifact-uuid>
} finally {
    Pop-Location
}
Remove-Item Env:ML_ARTIFACT_SIGNING_KEY
```

The commands verify the signature and store/product binding. Deletion refuses an active artifact; manually activate a valid replacement or rollback target first. Do not use the controls against a live tenant because ML-DR-07 acceptance thresholds remain unapproved.

## Fail-closed inference behavior

The local service requires a verified server-side store match, the approved seven-day horizon, complete eligible and fresh history, feature-schema parity, finite model output, approved synthetic provenance, and explicit research mode. It never pools stores. A disabled flag, wrong store, stale history, live-mode request, or invalid business history returns no estimate. A missing, corrupted, expired, incompatible, or feature-incompatible artifact may use only the existing approved deterministic baseline; otherwise it returns unavailable. Confidence intervals are not emitted because they are not calibrated.
