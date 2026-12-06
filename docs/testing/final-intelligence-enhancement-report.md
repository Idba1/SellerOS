# SellerOS intelligence and branding enhancement report

## Scope

This release adds database-derived dashboard visuals, a grounded customer reply draft flow, evidence-backed advisor recommendations, synthetic-demo forecast eligibility correction, and persistent store/seller branding images. Existing store isolation, seller review, and production ML qualification gates remain unchanged.

## Implemented

- Dashboard defaults to the latest 60 completed Asia/Dhaka calendar days and supports today, 7/30/60/90/365-day and custom ranges. KPI cards, daily delivered-sales trend, order status donut, product/category performance, expenses, customer growth, and inventory health are sourced from the authenticated store API.
- Customer Assistant now generates a deterministic catalogue-grounded Bengali reply draft with price/availability facts, seller-confirmation warnings, editing, and copy support. No external provider is called and no message is sent.
- Business Advisor now returns conservative recommendations with priority, metrics, evidence endpoint, limitation, and navigation target.
- Synthetic `RUP-SYN-*` Rupkotha products receive deterministic historical creation dates; only that explicit synthetic demonstration remains eligible for complete-history baseline forecasts. If an older hosted seed left a synthetic catalogue timestamp later than its delivered history, the API anchors the series to the first immutable delivered event; non-synthetic seller products still return an honest unavailable state.
- Store owners can upload/replace/remove JPEG, PNG, or WebP logo and personal profile image. Images are normalized to metadata-free PNG bytes, limited to 2 MB and 2048px, and stored in PostgreSQL rather than ephemeral disk. Staff can view but not change store branding.

## Verification

- `.venv\\Scripts\\python.exe manage.py check` — passed.
- `.venv\\Scripts\\python.exe manage.py test apps.accounts.tests.test_store_api apps.accounts.tests.test_auth_api apps.advisor.tests.test_api apps.assistant.tests.test_api apps.analytics.tests.test_dashboard_api apps.forecast.tests.test_forecast_api --verbosity 1` — 37 tests passed.
- `.venv\\Scripts\\python.exe manage.py test apps.forecast.tests --verbosity 1` — 18 tests passed, including the late-catalogue synthetic chronology regression.
- `npm run typecheck` — passed.
- `npm run build` — passed.
- `git diff --check` — no whitespace errors (only expected CRLF normalization warnings on Windows).

## Data and release boundaries

Dashboard values are delivery-event, expense, customer-record, and current-stock aggregates; they are not accounting statements. Forecasts remain safety-gated research/baseline outputs. Advisor and assistant actions remain seller-reviewable and non-automated. No real customer data or external AI provider is used.

## Deployment

Changes are committed and pushed to `origin/main`. Render API deployment `1f320e9` completed successfully with migrations applied; the authorized idempotent hosted seed reported `products=80`, `variants=120`, `customers=401`, `orders=2000`, `items=3999`, `expenses=250`, `movements=3760`, and `notifications=6`. The seed flag was returned to `false` after repair, while the deterministic baseline flag remains enabled for the synthetic demonstration only. Live URLs: [frontend](https://selleros-frontend.onrender.com) and [backend health](https://selleros-api-kbc3.onrender.com/health/). Browser verification confirmed the authenticated Rupkotha workspace, a numerical seven-day baseline forecast response, and the dashboard range workflow. Refreshing the hosted 365-day view reconciled to `BDT 5,152,203.86` delivered net sales, `795` delivered orders, `BDT 2,113,045.90` estimated operating profit, `284` repeat purchasers, and `365` daily observations. The default latest-60-day view correctly shows zero delivered sales because the synthetic history ends before the current date.
## Complete demand intelligence, advisor and smart search (2026-12-06)

The local-only implementation adds `GET /api/v1/forecasts/catalogue/`, a paginated store-scoped catalogue planning contract. It evaluates products with the protected synthetic UUID manifest, exact seeded order references, complete store-local delivery window and product-level delivery evidence. Active and inactive products remain visible with stock/image metadata, coverage, eligibility reasons and seven-day estimates.

Read-only authenticated local reconciliation at cutoff `2026-08-23` returned 80 products, 70 available/eligible, 27 nonzero forecasts, 43 genuine zero forecasts, 10 unavailable and 30 stock-attention products. `RUP-SYN-P-037` continues to return an individual numerical forecast with complete coverage.

The forecast page now separates catalogue planning from product detail. Advisor defaults to a 12-month view with 30/90/365-day presets and deterministic guided questions. A shared debounced, cancellable, keyboard-accessible server autocomplete is used by Products, Customers, Segments, Forecast and Simulator.

Verification: focused Django `apps.forecast apps.advisor` 40/40 PASS; frontend typecheck/build PASS; `git diff --check` PASS. Owner-authenticated browser screenshots remain credential-dependent and were not claimed. No persistent database rows, hosted services, migrations, reseed or main branch were changed.

### Smart-search follow-up coverage
Orders and Inventory list searches now use the shared bounded autocomplete component. The Expense list API also accepts a store-scoped `search` term matching description, category, vendor label or receipt reference, with cross-store regression coverage. `apps.expenses` passed 10/10; frontend typecheck/build and diff checks remain green. No persistent records were changed.

## Premium sidebar, store identity and account navigation
The application shell now keeps the fixed SellerOS mark, persisted store logo/initials card and seller profile avatar independent. The store card opens existing profile/settings/branding routes; grouped navigation, notification count, account identity and mobile drawer behavior remain connected to current routes and APIs.

Verification: frontend typecheck/build passed. Authenticated browser evidence is pending owner credentials and a local Playwright browser executable; no database records or hosted services were changed.
