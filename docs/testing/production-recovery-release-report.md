# SellerOS production recovery and release traceability

Date: 2026-12-07

Status: **PARTIAL / BLOCKED_HOSTED_DATA_ACCESS**

## Deployment inspection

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

## Hosted synchronization and acceptance boundary

No hosted row, migration, seed command, media object, environment secret or
deployment hook was changed in this checkpoint. The Render browser session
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
