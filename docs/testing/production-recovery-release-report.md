# SellerOS production recovery and release traceability

Date: 2026-12-07

Status: **PARTIAL / BLOCKED_AUTHENTICATED_HOSTED_ACCEPTANCE**

## Pre-deployment inspection

This section records the read-only baseline captured before the subsequent
owner-authorized manual deployments.

The Render operator dashboard was inspected read-only for the owner-authorized
recovery pass. Both services are linked to `Idba1/SellerOS` on `main` and use
Render's `On Commit` deployment mode:

- `selleros-frontend` (static site) is live at
  `https://selleros-frontend.onrender.com/`.
- `selleros-api` (Python web service) is live at
  `https://selleros-api-kbc3.onrender.com/`.
- The persistent `selleros-db` PostgreSQL service is present in the same
  workspace.
- The currently served frontend and API deployment is commit `1f320e9`
  (`fix(forecast): anchor hosted synthetic history to delivered evidence`).

Public health checks returned HTTP 200:

- `/health/` → `{ "status": "ok" }`
- `/ready/` → `{ "status": "ready", "checks": { "app": "ok", "database": "ok" } }`

The live frontend serves the SellerOS shell and its expected protected-route
navigation. The new release identity endpoints are not yet present on that
deployment: `/version/` and `/version.json` both returned the expected 404 for
the older live revision.

## Local release traceability change

The pending local release adds non-sensitive identity checks:

- Django `GET /version/` returns only `service` and the validated provider SHA,
  with `unknown` as the fail-closed fallback and `no-store` caching.
- The frontend build writes `version.json` with the same two public fields and
  exposes the build SHA through a root data attribute for diagnostics.
- Only `RENDER_GIT_COMMIT` or `GIT_COMMIT_SHA` values matching a hexadecimal
  commit format are accepted; no API origin, credential, store UUID or record
  identifier is exposed.

## Local verification

- Focused Django core suite, including release identity tests: **35/35 PASS**.
- Frontend typecheck: **PASS**.
- Frontend production build: **PASS** (Vite emitted only its existing chunk-size
  advisory).
- `git diff --check`: **PASS**.

## Pre-deployment synchronization and acceptance boundary

No hosted row, migration, seed command, media object, environment secret or
deployment hook was changed at this pre-deployment checkpoint. The Render browser session
provided service/revision inspection, but no least-privilege hosted PostgreSQL
operator connection, database backup artifact, owner login session, or verified
Rupkotha store/product UUID manifest was available for a safe transactional
sync. Therefore hosted record counts, media hashes, authenticated workflows,
post-redeploy persistence and DB/API/UI reconciliation remain unverified.

The exact safe continuation is: obtain the protected database/operator access,
identify the target database and Rupkotha store, create a recoverable backup,
run the guarded dry-run mapping, review conflicts and media hashes, execute the
idempotent transaction only after review, deploy the release, then compare
`/version/`, `/version.json`, database, API and browser evidence.

Production ML inference, customer prediction and external LLM providers remain
disabled; forecast output remains fail-closed without trusted immutable
provenance.

## Post-deployment release evidence (2026-12-07)

The owner-authorized deployment was completed manually from `main` after the
commit push. Both services now serve the same verified revision:

- API deployment `dep-dcar8au8bjmc73b57l0g`: **Deploy succeeded | Live**;
  source `eb418b5645757d946a59c76dfa56b66d060be166`.
- Frontend deployment `dep-dcarb8vlk1mc73ba5jqg`: **Deploy succeeded | Live**;
  source `eb418b5645757d946a59c76dfa56b66d060be166`.
- API `/version/` returned the matching API service and full SHA.
- Frontend `/version.json` returned the matching frontend service and full SHA.
  The first cache-warm request returned the SPA fallback; a cache-busting
  request and the subsequent direct request both returned the JSON artifact.
- API `/health/` and `/ready/` returned HTTP 200; readiness reported both app
  and database checks as `ok`. The public frontend root rendered the SellerOS
  shell and correctly showed `Sign in required` without a session.

The API startup log also records the configured guarded seed path executing
against the hosted service after migrations. It reported the following
synthetic-demo totals: `products=81`, `variants=120`, `customers=401`,
`orders=2000`, `items=4000`, `expenses=250`, `movements=3760`, and
`notifications=6`. This is deployment-log evidence only, not an independent
PostgreSQL query or a claim that every row belongs to the requested account;
the missing least-privilege database/operator session means hosted store
identity, row-level reconciliation, media hashes, authenticated workflows and
post-redeploy persistence are still not independently verified.

The checked-in Blueprint default for `SELLEROS_RUN_HOSTED_SEED` remains
`false`, while the deployed startup log proves that the hosted-demo branch was
effective for this service. The protected Render environment override was not
read or changed, so the exact target database/store identity and idempotent
row mapping remain an operator-verification item rather than a claimed sync
result.

The hosted service ran the existing migrations (including
`catalog.0003_productimage`) and started Gunicorn successfully. No production
ML qualification, external LLM provider, or forecast safety restriction was
changed. The remaining acceptance blocker is an owner-authenticated session
and protected database/operator access for independent DB/API/UI checks; no
credentials were guessed or exposed.
