# SellerOS intelligence and branding enhancement report

## Scope

This release adds database-derived dashboard visuals, a grounded customer reply draft flow, evidence-backed advisor recommendations, synthetic-demo forecast eligibility correction, and persistent store/seller branding images. Existing store isolation, seller review, and production ML qualification gates remain unchanged.

## Implemented

- Dashboard defaults to the latest 60 completed Asia/Dhaka calendar days and supports today, 7/30/60/90/365-day and custom ranges. KPI cards, daily delivered-sales trend, order status donut, product/category performance, expenses, customer growth, and inventory health are sourced from the authenticated store API.
- Customer Assistant now generates a deterministic catalogue-grounded Bengali reply draft with price/availability facts, seller-confirmation warnings, editing, and copy support. No external provider is called and no message is sent.
- Business Advisor now returns conservative recommendations with priority, metrics, evidence endpoint, limitation, and navigation target.
- Synthetic `RUP-SYN-*` Rupkotha products receive deterministic historical creation dates; only that explicit synthetic demonstration remains eligible for complete-history baseline forecasts.
- Store owners can upload/replace/remove JPEG, PNG, or WebP logo and personal profile image. Images are normalized to metadata-free PNG bytes, limited to 2 MB and 2048px, and stored in PostgreSQL rather than ephemeral disk. Staff can view but not change store branding.

## Verification

- `.venv\\Scripts\\python.exe manage.py check` — passed.
- `.venv\\Scripts\\python.exe manage.py test apps.accounts.tests.test_store_api apps.accounts.tests.test_auth_api apps.advisor.tests.test_api apps.assistant.tests.test_api apps.analytics.tests.test_dashboard_api apps.forecast.tests.test_forecast_api --verbosity 1` — 37 tests passed.
- `.venv\\Scripts\\python.exe manage.py test apps.forecast.tests --verbosity 1` — 17 tests passed.
- `npm run typecheck` — passed.
- `npm run build` — passed.
- `git diff --check` — no whitespace errors (only expected CRLF normalization warnings on Windows).

## Data and release boundaries

Dashboard values are delivery-event, expense, customer-record, and current-stock aggregates; they are not accounting statements. Forecasts remain safety-gated research/baseline outputs. Advisor and assistant actions remain seller-reviewable and non-automated. No real customer data or external AI provider is used.

## Deployment

Changes are committed and pushed to `origin/main`; Render should redeploy the existing services without resetting the hosted Rupkotha database. A live browser pass remains environment-dependent and must use the deployed account without exposing credentials.
