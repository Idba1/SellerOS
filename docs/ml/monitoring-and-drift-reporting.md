# SellerOS ML monitoring and drift reporting

SML-37 adds a deliberately small, read-only monitoring layer for SellerOS research models. It is not a scheduler, model-serving route, database table, external alerting service, retraining mechanism, or release switch. Current seller-facing ML inference remains disabled unless separately qualified and approved.

## Safe telemetry boundary

`MLMonitoringLedger` retains bounded aggregate counters only in process memory. A server-side caller provides the authorized store UUID, which is immediately converted to a private HMAC tenant token; reports never return that token or the raw UUID. The ledger never accepts or stores customer text, customer IDs, product IDs, prompts, contact data, raw feature values, credentials, artifact paths, predictions, or actual values. Feature telemetry accepts only aggregate bin counts for the allowlisted product-demand feature names.

Store/model diagnostic reports expose eligibility, failure and fallback rates; average data completeness; bounded p50/p95 recording latency; delayed error summaries; and population-stability-index (PSI) drift indicators. Aggregate reporting requires an explicit local operator authorizer. Neither report changes data, activates a model, retrains a model, sends an alert, or contacts a customer.

## Delayed ground truth and drift

Delayed evaluation stores only accumulated absolute/squared/signed error and aggregate actual volume after the label is mature. When actual labels are absent, it returns `evaluation_pending_no_mature_labels`, not an invented error. Future labels remain pending, already-due missing labels are reported, and later observed labels are marked late. WAPE is `null` with `wape_unavailable_zero_actual_total` when the aggregate actual denominator is zero.

PSI compares two aggregate histograms of the same allowed feature. It uses a tiny documented smoothing constant only to avoid a logarithm of zero. Missing cohorts or zero-total histograms are unavailable rather than interpreted as no drift. PSI at or above 0.20 is a warning; PSI at or above 0.30 requires review. These are investigation triggers, not release-qualification metrics.

## Operator review and retention

The ledger emits review codes only: failure rate at least 1% or fallback rate at least 5% after at least 20 requests; average data completeness below 95%; p95 recording latency at least 1000 ms; PSI review state; or at least 10 mature delayed labels. An operator must inspect source coverage, artifact/registry state, schema compatibility and the original evaluation before any separately approved response. There is no automatic remediation.

Telemetry is in-memory and has a 30-day maximum retention policy. `purge_expired()` explicitly removes an entire stale store/model aggregate. A process restart removes all telemetry. Do not export it with customer data or artifacts. Any future durable observability design needs separate privacy, retention, access-control and deployment approval.

## Reproducible local fixture

The fixture measures only local in-memory telemetry recording for 40 synthetic eligible calls; it does not measure Django, database, model loading, network, or provider latency. Run it with:

```powershell
Push-Location backend
try {
  & ./.venv-ml/Scripts/python.exe -m unittest ml_research.tests.test_monitoring.MLMonitoringTests.test_model_versions_aggregate_authorization_retention_and_measured_fixture_latency -v
} finally {
  Pop-Location
}
```

The test asserts a finite measured local p95 and reports no performance service-level objective. Record the observed result with the machine/environment whenever running a release review.
