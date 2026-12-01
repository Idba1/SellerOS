# SellerOS ML release readiness review

**Review decision: NO-GO for live ML activation.** This review covers SML-01 through SML-39 at `86051e8` on `main`. All evaluated datasets are isolated synthetic research fixtures. The repository has no approved real seller history, approved public benchmark, live-qualified artifact, calibrated release threshold, or durable production telemetry. Existing deterministic, authenticated, store-scoped SellerOS features remain the only permitted live decision support.

## Feature decisions

| Feature | Classification | Evidence and current boundary | Go/no-go |
| --- | --- | --- | --- |
| Product demand, aggregate demand | Research-only | Chronological synthetic evidence, signed local artifacts, registry rollback and fail-closed live resolution | No-go: ML-DR-07, real coverage, independent evaluation and calibrated intervals missing |
| Customer repeat, inactivity risk, 90-day value | Synthetic demo-ready | Authenticated fictional-subject research demonstration; probabilities/BDT estimates are computed, labelled and store-scoped | No-go: no real-customer scoring, threshold, outreach or targeting |
| Exploratory RFM clustering | Synthetic demo-ready | Neutral cluster labels and profiles; `segment-v1` remains authoritative | No-go: no stable real-tenant validation or operational interpretation |
| Revenue and future operational profit | Research-only | Chronological synthetic revenue experiment; origin-known costs only and incomplete values fail closed | No-go: no accounting/cash-flow claim, real coverage or qualification |
| Stockout risk | Blocked | Current data have no mature stockout labels; deterministic availability only | No-go: labels, lead-time/inbound data and evaluation absent |
| Product recommendation | Research-only ML; deterministic fallback may remain | Tiny synthetic basket evidence; live endpoint uses only documented delivered-unit fallback | No-go for model ranking: no approved public/in-domain model dataset |
| Assistant and Advisor generation | Blocked for provider execution | Provider is disabled; fixed evidence-grounded templates/mock safety checks only | No-go: provider, privacy, cost, retention and human-quality approval absent |
| Monitoring and registry | Research safety controls | Signed research artifact/rollback controls and 30-day aggregate in-memory diagnostics | Not a release approval; no live activation or automatic remediation |

No row is `live-qualified`. Synthetic demo-ready means a feature can be shown only with its visible fictional-data/research label and current auth/store safeguards; it does not mean deployment readiness.

## Verified safe defaults and operational evidence

- `FORECAST_ML_INFERENCE_ENABLED=false`, `CUSTOMER_PREDICTION_ENABLED=false`, and `LLM_PROVIDER=disabled` are the documented defaults.
- Research artifacts are signed, store/product bound, ignored by Git, local-only, expire after 30 days and support explicit rollback/deactivation. Tamper, expiry, schema mismatch and wrong-tenant requests fail closed.
- Monitoring contains only bounded in-memory aggregates and does not retrain, activate, alert externally or retain raw identifiers/features. It is not durable production observability.
- SML-38 recorded a 17-test isolated ML regression pass, a 21-test Django security/API pass, frontend typecheck/build and 7 API-client tests. Its optional browser smoke needs an externally supplied Playwright runtime, unavailable in the review environment.
- The `origin/main` push for `86051e8` previously succeeded. A fresh `git ls-remote` could not run during this review because DNS resolution for GitHub was unavailable; no fetch/pull/push was attempted.

## Manual activation gate

Do not set a live ML flag until every item is approved and evidenced:

1. Written owner/instructor approval for the exact feature, intended users, decision boundary and rollback owner.
2. Authorized, minimized tenant-history scope with provenance, retention/deletion, access, consent/institutional review and no cross-store pooling.
3. Approved ML-DR-07 feature-specific holdout, performance, calibration/fairness, uncertainty and human-review thresholds on independent data.
4. ML-DR-09 durable telemetry/privacy/access/deletion design, plus observed latency, maturity and drift/error evidence.
5. Signed compatible artifact, per-tenant authorization checks, negative security tests, rollback rehearsal and disabled-state verification.
6. Operational runbook, incident owner, manual deactivation procedure and an explicit release review. No automated messaging, inventory, price or customer action may be enabled by that review.

## Next dependency

The next permitted preparation is a separate data-governance task: obtain written authorization for a minimized real-history research dataset or explicitly approve a benchmark under ML-DR-03. It must define licence/terms, fields, tenant isolation, retention/deletion, access, independent temporal holdout and the feature it supports before any acquisition or live qualification work begins.
