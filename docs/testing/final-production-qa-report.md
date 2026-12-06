# SellerOS final production QA checkpoint

Date: 2026-12-06

Status: **PARTIAL / BLOCKED_HOSTED_DATA**

## Scope

The owner authorized the final QA, main-branch integration, Render deployment,
and hosted synthetic Rupkotha synchronization for this batch. The repository
and public services were checked without changing hosted data. Full production
acceptance cannot be claimed until an authorized Render database/operator
credential and an authenticated owner/test session are available.

## Local quality gate

- Django apps/core: **304/304 PASS**.
- makemigrations check, migrate plan, and production check --deploy: **PASS**;
  no pending migrations or deployment warnings.
- Frontend API contracts: **7/7 PASS**.
- Autocomplete/segmentation, feedback, form-primitives, typecheck and build:
  **PASS**.
- Corrected browser harnesses (dashboard, auth, store profile, products,
  inventory): **PASS**. Expected protected-route 401/404 and missing-
  configuration diagnostics are classified explicitly.
- Orders, customers, expenses, and forecast smoke scripts still contain stale
  selectors or fixtures and are **not counted as passes**. Their failures did
  not establish a production defect.

## Public hosted checks

- Frontend https://selleros-frontend.onrender.com/: HTTP 200; the SellerOS
  shell renders and protected pages show Sign in required without a session.
- API https://selleros-api-kbc3.onrender.com/health/: HTTP 200 status ok after
  cold start.
- API /ready/: HTTP 200 with application and database checks ok.
- /api/v1/stores/current/ without a session: expected HTTP 401
  not_authenticated.

No hosted DB identity/count inspection, backup, local-to-hosted mapping, seed,
authenticated feature workflow, persistence-after-redeploy check, or hosted
DB/API/UI reconciliation was executed because the required operator credential
and owner session were unavailable. Hosted data remains untouched.

## Current local Rupkotha snapshot

Read-only ORM evidence from selleros_dev:

| Entity | Count |
| --- | ---: |
| Products | 80 |
| Image rows | 85 |
| Variants | 120 |
| Customers | 400 |
| Orders | 2,301 |
| Order items | 4,586 |
| Status events | 8,479 |
| Stock units | 160 |
| Inventory movements | 4,320 |
| Expenses | 279 |

Orders cover 2025-01-01 through 2026-12-06 UTC. Delivered orders: 2,079,
from 2025-01-05 through 2026-12-05 in Asia/Dhaka. These are local values only;
they are not a claim of hosted parity.

## Safety and readiness

Production ML inference and external LLM providers remain disabled. Forecast
provenance remains immutable and fail-closed. No secrets, personal media,
database dumps, session tokens, or credentials were committed.

The local codebase is release-ready for the accepted deterministic/demo scope.
Hosted release and live acceptance remain
**BLOCKED_PENDING_OPERATOR_ACCESS**. The next safe action is to obtain the
authorized Render DB/operator credential and owner test session, then perform
the documented backup, dry-run mapping, transactional synchronization,
authenticated browser pass, and post-deploy reconciliation.

## Git handoff

The verified development branch was pushed first, then fast-forwarded into
origin/main without a force push. Final release revision:
880b599489cee4733f60ba8b32e92a041a20b8dd (functional/test payload
5efaa4889c5adafd6b797c19325889617498bc22). The working tree is clean and both
origin/main and origin/codex/sup-01-04-local-only point to that revision.

## Stabilization follow-up (2026-12-06)

The subsequent production-stabilization review found that the Blueprint still
set `FORECAST_BASELINE_API_ENABLED=false`. The source configuration now enables
the approved deterministic baseline and exposes only protected, operator-filled
synthetic store/product provenance variables. This is safe because the backend
continues to require exact UUID and immutable-history evidence before returning
any forecast.

The follow-up remains **BLOCKED_PENDING_OPERATOR_ACCESS**. No Render API key,
hosted database/operator credential, owner password or authenticated browser
session is available here; public hostname DNS was unavailable during this
checkpoint as well. Therefore hosted identity, backup, sync, authenticated
workflows, post-deploy persistence and hosted reconciliation remain unverified.
See `docs/testing/production-stabilization-report.md` for the exact access
checklist and safe continuation sequence. No hosted data, secrets, migrations,
seed commands or deployment hooks were changed during this follow-up.

## Pre-deployment production recovery inspection (2026-12-07)

Render read-only inspection confirmed that `selleros-frontend` and
`selleros-api` are connected to `Idba1/SellerOS` on `main`, deploy on commit,
and currently serve revision `1f320e9`. The persistent `selleros-db` service is
present. Public `/health/` and `/ready/` returned HTTP 200 with database
readiness. The current older deployment returned 404 for the newly added
`/version/` and `/version.json` endpoints, so release parity is intentionally
not claimed until the next deployment is verified by both identities.

The local release-identity implementation and focused tests passed (Django
core 35/35, frontend typecheck, production build and `git diff --check`). No
hosted data or deployment setting was changed. Hosted backup, synchronization,
authenticated owner workflows and DB/API/UI reconciliation remain blocked by
the missing protected PostgreSQL/operator connection, exact Rupkotha UUID
manifest and owner-authenticated session. See
`docs/testing/production-recovery-release-report.md`.

## Final deployment parity follow-up (2026-12-07)

The owner-authorized manual deployment completed for both services from
`eb418b5645757d946a59c76dfa56b66d060be166`:

- API `dep-dcar8au8bjmc73b57l0g`: Deploy succeeded | Live.
- Frontend `dep-dcarb8vlk1mc73ba5jqg`: Deploy succeeded | Live.
- `/version/` and `/version.json`: matching release SHA.
- `/health/` and `/ready/`: HTTP 200; application and database checks `ok`.
- Frontend root: public shell rendered; protected records correctly required
  authentication.

The API startup log recorded the guarded synthetic seed path after migrations:
81 products, 120 variants, 401 customers, 2,000 orders, 4,000 items, 250
expenses, 3,760 movements and 6 notifications. These are not independent
database counts and do not prove the exact Rupkotha account mapping. Hosted
authenticated workflows, store isolation, media persistence and independent
DB/API/UI reconciliation remain **NOT VERIFIED** because the protected
operator/database connection and owner session were not available. The report
therefore remains **PARTIAL / BLOCKED_AUTHENTICATED_HOSTED_ACCEPTANCE** rather
than a full production acceptance claim.
