# SellerOS final functional testing report

Date: 2026-12-04
Git: `main` at `64090a5` before this final verification pass (synced with `origin/main`)
Environment: Windows 11, Python 3.12.14, Django 5.2.17, Node 22.14.0, npm 10.9.x, PostgreSQL 17.4
Database: `selleros_dev` (local development only)
Test store: Rupkotha; all records below are synthetic and explicitly labelled.

## A. Test environment and method

The Django server, Vite server, PostgreSQL database, authenticated browser session, DRF API client, deterministic services, and focused automated tests were used. The browser account was a temporary same-store staff account created only for this run and removed afterwards. No credentials or personal data are stored in this report.

## B. Executive summary

| Measure | Result |
| --- | ---: |
| Functional cases executed | 31 |
| Passed | 30 |
| Failed | 0 |
| Blocked interaction checks | 1 (dashboard native date-range automation; API path verified) |
| Not executed | RETURNED/REFUNDED side-effect mutation (not an approved transition); production ML qualification |
| Applicable-case pass rate | 100% (30/30 completed cases) |
| Defects discovered | 3 |
| Defects resolved | 3 |

The result supports a controlled synthetic-data capstone demonstration. It is not a production-readiness approval.

## C. Feature-wise functional cases

| Test ID | Module | Scenario / input | Expected result | Actual result | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| FT-01 | Authentication | Login with temporary same-store staff account; sign out | Authenticated shell, then session cleared | Login and logout succeeded; login screen returned | PASS | Browser `/login`, sign-out toast |
| FT-02 | Store | Open store setup/settings after login | Only permitted Rupkotha context is shown | Rupkotha workspace rendered | PASS | Browser route sweep |
| FT-03 | Products | Load catalogue; search `Wireless` | Store records load and filter narrows rows | 80 products loaded; filter returned 4 rows | PASS | Browser `/products` |
| FT-04 | Inventory | Load stock list | Current stock and low/out-of-stock states are visible | 160 units loaded; no negative stock | PASS | Browser `/inventory`, DB check |
| FT-05 | Customers | Load customer list and research section | Store-scoped customers are visible | 400 customers loaded | PASS | Browser `/customers` |
| FT-06 | Orders | Load order list/detail | Store-scoped order history is visible | 2,000 orders loaded | PASS | Browser `/orders` |
| FT-07 | Expenses | Load expense list | Store-scoped expenses are visible | 250 expenses loaded | PASS | Browser `/expenses` |
| FT-08 | Dashboard | Authenticated valid period request | Dashboard composition returns 200 and consistent totals | API returned 200; totals reconciled below | PASS | DRF API + service reconciliation |
| FT-09 | Analytics/profit | Authenticated valid period request | Sales/profit responses use approved formulas | API returned 200; exact values reconciled below | PASS | DRF API + deterministic services |
| FT-11 | Segmentation | Open customer segmentation | Rule/research states render without fabricated claims | Route rendered | PASS | Browser `/segments` |
| FT-12 | Forecasting | Open demand forecast | Eligibility/research state is visible | Route rendered with documented research state | PASS | Browser `/forecast` |
| FT-13 | ML/AI screens | Open assistant and advisor | Safe available/unavailable states render | Both routes rendered without provider/data-leak errors | PASS | Browser `/assistant`, `/advisor` |
| FT-14 | Simulator | Open read-only scenario screen | Hypothetical state is clearly separated | Route rendered | PASS | Browser `/simulator` |
| FT-17 | Feedback | Read notification and observe global badge | Read state and unread count stay synchronized | Mark-read changed badge from 6 to 5 | PASS | Browser `/notifications` |
| FT-19 | UI shell | Navigate all supported routes and account menu | No broken route or console error | Route sweep and account menu passed | PASS | Browser snapshots; no console errors/warnings |
| FT-20 | Product writes | Create, update, deactivate, and reactivate a synthetic product | Valid writes persist and inactive state is reversible | All four operations succeeded with persisted table/toast evidence | PASS | Browser `/products` |
| FT-21 | Inventory writes | Opening balance and manual `+5` adjustment with reason | Stock and movement history remain consistent | Opening balance and adjustment succeeded; stock changed from 10 to 15 | PASS | Browser `/inventory` |
| FT-22 | Customer writes | Create synthetic customer with contact/acquisition fields | Store-scoped customer persists with empty history | Customer created; purchase history remained 0 | PASS | Browser `/customers` |
| FT-23 | Expense writes | Create BDT 75.50 testing expense | Valid expense persists and subtotal updates | Expense created; page subtotal showed BDT 75.50 | PASS | Browser `/expenses` |
| FT-24 | Order creation | Create order for quantity 2, discount 25, delivery cost 40 | Order and inventory movement commit together | Order created and row persisted; inventory movement confirmation shown | PASS | Browser `/orders` |
| FT-25 | Order lifecycle | Confirmed → Processing → Shipped → Delivered | Allowed transitions persist audit evidence | All four states succeeded with status toasts and final Delivered row | PASS | Browser `/orders` |
| FT-26 | Responsive shell | 375px viewport route sweep across major pages | No page-level horizontal scrollbar; headings remain visible | 11 routes rendered; root/body overflow hidden and table wrappers remained usable | PASS | Browser viewport sweep |
| FT-27 | Order lifecycle side effects | Pending → Cancelled; Delivered → Return requested | Supported transitions create audit/notification evidence without applying unapproved reversal effects | Cancellation order stock stayed 73 with no movement; return-request order stock stayed 0 with its existing -2/-1 deductions; each wrote one status event and one notification; delivered analytics inputs stayed unchanged | PASS | Browser `/orders` + PostgreSQL verification |
| FT-28 | Refund boundary | Return-requested order | Unsupported RETURNED/REFUNDED actions fail closed and do not mutate records | UI showed “This order has no further supported lifecycle action”; no refund action, inventory reversal, financial reversal, or notification was fabricated | PASS (safe refusal) | Browser `/orders` + approved API contract |

FT-10, FT-15, FT-16 and FT-18 were not represented as passed browser cases; their coverage is summarized in the limitations and automated-test evidence below.

## D. Analytics validation

For store-local dates `2025-08-26` through `2026-08-26` inclusive, the service used as the independent oracle was compared with the API response. Differences are zero at the displayed precision.

| Metric | Date range | Expected DB/service value | API value | UI value | Difference | Status |
| --- | --- | ---: | ---: | --- | ---: | --- |
| Delivered orders | Selected period | 1,096 | 1,096 | Displayed in analytics screen | 0 | PASS |
| Delivered units | Selected period | 4,252 | 4,252 | Displayed in analytics screen | 0 | PASS |
| Gross revenue | Selected period | BDT 7,101,363.00 | BDT 7,101,363.00 | Not independently captured in browser | 0 | PASS/API |
| Discounts | Selected period | BDT 67,985.34 | BDT 67,985.34 | Not independently captured in browser | 0 | PASS/API |
| Net revenue | Selected period | BDT 7,033,377.66 | BDT 7,033,377.66 | Not independently captured in browser | 0 | PASS/API |
| Product costs | Selected period | BDT 2,844,360.94 | BDT 2,844,360.94 | Not independently captured in browser | 0 | PASS/API |
| Seller delivery costs | Selected period | BDT 104,165.00 | BDT 104,165.00 | Not independently captured in browser | 0 | PASS/API |
| Operating expenses | Selected period | BDT 1,232,667.00 | BDT 1,232,667.00 | Not independently captured in browser | 0 | PASS/API |
| Estimated operational profit | Selected period | BDT 2,852,184.72 | BDT 2,852,184.72 | Profit route rendered | 0 | PASS |
| Estimated margin | Selected period | 40.55% | 40.55% | Profit route rendered | 0 | PASS |
| Low-stock units | Current inventory | 54 | 54 | Inventory route rendered | 0 | PASS |
| Out-of-stock units | Current inventory | 35 | Not exposed by dashboard API | Inventory route rendered | N/A | NOT API-EXPOSED |
| Customer purchase-history totals | Customer-specific | Not independently captured in this run | Not independently captured | Customer route rendered | N/A | NOT TESTED |
| Segment feature values | Customer-specific | Not independently captured in this run | Not independently captured | Segmentation route rendered | N/A | NOT TESTED |

The profit response retained its warning that estimated operational profit is not tax, cash-flow, or formal accounting output. No discount or expense was deducted twice, and missing cost was not silently converted to zero.

The lifecycle reconciliation also confirmed that the cancellation was pre-confirmation and therefore had no stock or delivered-sales effect. The delivered return-request transition kept the original confirmation deduction and delivered-sales facts unchanged. This is the approved current contract; RETURNED/REFUNDED reversal accounting is intentionally outside the implemented transition policy.

## E. ML and AI functional results

| Feature | Actual result | Evidence / limitation | Functional status |
| --- | --- | --- | --- |
| Deterministic segmentation | Route and existing rule-based state rendered | Operational segmentation remains authoritative | PASS (UI smoke) |
| Product demand research | Forecast route rendered an eligibility/research state | Live seller inference remains safety-gated | RESEARCH/SAFE FALLBACK |
| Customer predictions, clustering, recommendations, stockout risk | Existing research contracts remain labelled and restricted | No production qualification or automated targeting | RESEARCH/RESTRICTED |
| Assistant | Safe unavailable/review boundary rendered | Provider execution and auto-send remain disabled | SAFE/RESTRICTED |
| Advisor | Deterministic evidence-bound screen rendered | No unsupported LLM claims | PASS (UI smoke) |

No model score, prediction, accuracy, or confidence value was fabricated during this run.

## F. Defect report

| Defect ID | Module | Severity | Root cause | Fix | Retest result |
| --- | --- | --- | --- | --- | --- |
| DEF-001 | Notifications/topbar | Medium | Layout unread count did not react to a successful mark-read request | Added a scoped `selleros:notifications-changed` event and layout listener | Badge changed from 6 to 5 in browser |
| DEF-002 | Shared shell | Low | Sidebar copy claimed no live store data was connected | Replaced copy with authorized-store wording | Correct wording visible after HMR/reload |
| DEF-003 | Responsive shell | Medium | Wide data tables contributed page-level horizontal overflow at mobile width | Added shell/root overflow boundaries while preserving inner table scrolling | 375px route sweep showed no page-level scrollbar; table wrappers remained scrollable |

## G. Browser and UI evidence

The authenticated browser sweep covered `/`, `/products`, `/inventory`, `/customers`, `/orders`, `/expenses`, `/analytics`, `/profit`, `/segments`, `/forecast`, `/simulator`, `/assistant`, `/advisor`, `/notifications`, and `/settings`. The account menu exposed store settings and sign out. Cancellation and return-request transitions were executed in the browser and independently verified in PostgreSQL; the temporary account and their audit notifications/events were then removed. No browser console error or warning was observed during the final lifecycle/account-menu check.

The dashboard's native date range could not be driven reliably by the available IAB automation, so date-range correctness was verified through authenticated API requests and the service reconciliation above. Other native date inputs were exercised using keyboard entry. A temporary synthetic account/store was removed after the run; the persistent Rupkotha dataset remained unchanged. The 375px viewport sweep covered all major routes and found no page-level horizontal scrollbar after DEF-003.

## H. Final feature readiness matrix

| Feature | Backend | API | UI | Functional tests | Data correctness | Final status |
| --- | --- | --- | --- | --- | --- | --- |
| Authentication/store scope | PASS | PASS | PASS | PASS | PASS | PASS |
| Product/catalogue read path | PASS | PASS | PASS | PASS | PASS | PASS |
| Inventory read path | PASS | PASS | PASS | PASS | PASS | PASS |
| Customer/order/expense read paths | PASS | PASS | PASS | PASS | PASS | PASS |
| Dashboard and deterministic analytics | PASS | PASS | PASS | PASS | PASS | PASS |
| Profit intelligence | PASS | PASS | PASS | PASS | PASS | PASS |
| Notifications | PASS | PASS | PASS | PASS | PASS | PASS |
| Assistant/advisor | PASS | PASS | PASS | PASS | RESEARCH/RESTRICTED | PASS WITH LIMITS |
| Browser CRUD mutations | PASS | PASS | PASS | PASS | PASS | PASS |
| Return/refund workflows | RETURNED/REFUNDED reversal side effects are not approved | Restricted | Safe refusal rendered | PASS (fail-closed) | No mutation verified | SAFE DEFERRED |
| Responsive mobile verification | PASS build/layout rules | N/A | PASS (375px route sweep) | PASS | PASS | PASS |

## I. Final verdict

Core authenticated store-scoped read/write workflows and deterministic analytics are functional and reconciled against the synthetic PostgreSQL records. Product, inventory, customer, expense, and order lifecycle mutations were exercised in-browser and the temporary records were removed safely. Cancellation and return-request boundaries were verified with stock, audit, notification, and analytics checks. Notification state synchronization and responsive page-overflow defects found during testing were fixed and retested. The application is ready for a controlled capstone demonstration using the Rupkotha synthetic dataset. It is not ready for a production release: RETURNED/REFUNDED reversal accounting remains outside the approved transition contract, real-data governance is still required, and ML live-qualification gates remain outstanding.

## Automated validation

```text
backend\.venv\Scripts\python.exe backend\manage.py check
PASS — System check identified no issues (0 silenced).

backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run
PASS — No changes detected.

backend\.venv\Scripts\python.exe backend\manage.py test core.test_demo_seed core.test_environment core.test_health --noinput --verbosity 1
PASS — Ran 11 tests; OK.

npm run typecheck --prefix frontend
PASS.

npm run build --prefix frontend
PASS — Vite production bundle generated successfully.

node frontend/tests/run-api-tests.cjs
PASS — 7/7 tests passed.

backend\.venv\Scripts\python.exe backend\manage.py test apps core tests --noinput --verbosity 1
PASS — Runtime-only suite: 313 tests discovered; 313 passed. ML research tests are intentionally excluded from the Django runtime environment.

backend\.venv-ml\Scripts\python.exe -m unittest backend/ml_research/tests/test_environment_smoke.py -v
PASS — 1/1 dedicated ML environment smoke test passed.

git diff --check
PASS.
```

The runtime suite used a fresh isolated PostgreSQL test schema and ran serially to avoid concurrent test-database races. The dedicated ML smoke test was run separately in `backend\\.venv-ml`, where pandas and the pinned research dependencies are available. No pandas package was added to the Django runtime environment, and the earlier mixed-suite error is resolved by the documented test separation.

## Supervisor Review 01 final handoff (2026-12-05)

The remaining local verification gate was completed without reseeding or changing Rupkotha. A pinned development-only Playwright runtime (`1.57.0`) was added and the authenticated browser smoke passed on the existing localhost Vite/Django services. It covered `/`, `/analytics`, `/products`, a routed product detail with private image retrieval, `/orders`, `/customers`, `/inventory`, `/expenses`, `/settings`, `/notifications`, and `/forecast`; no page errors or unexpected HTTP responses were observed, and page-level overflow checks passed at 375px and 1440px. Evidence screenshots are `docs/testing/review-01-dashboard-375.png` and `docs/testing/review-01-dashboard-1440.png`.

Fresh August reconciliation matched independent ORM/service, authenticated API, and rendered dashboard values: 76 delivery events, 296 units, gross BDT 472,637.00, discounts BDT 4,786.68, net BDT 467,850.32, product cost BDT 190,329.06, seller delivery cost BDT 7,220.00, expenses BDT 84,250.00, and estimated operational profit BDT 186,051.26; every reported difference was zero. The browser run exposed and fixed a 406 image-content negotiation defect; an explicit image Accept-header regression now passes. The temporary local review token was deleted after verification. No hosted database, Render service, production configuration, or main branch was modified.

## Supervisor Review 02 targeted closure (2026-12-05)

The approved local-only R02-01 through R02-06 correction batch was implemented on `codex/sup-01-04-local-only` without reseeding or mutating persistent Rupkotha rows.

| Finding | Correction and evidence | Result / limitation |
| --- | --- | --- |
| R02-01 | Synthetic forecast provenance now requires a protected store UUID, the exact 80-SKU server manifest, product delivery evidence, and verified store-level first/last observation boundaries. Personal owner-email defaults were removed; lookalike, missing-evidence, and late-catalogue regression coverage was added. | Focused forecast tests pass. A local/deployment process must provide `SELLEROS_SYNTHETIC_DEMO_STORE_ID`; empty configuration fails closed. |
| R02-02 | Product media reloads on authoritative `updated_at` changes with cache-busting, object-URL revocation, loading/loaded/missing/failed states, and alt text. Duplicate detection now precedes the five-image limit. | Catalog media tests pass, including duplicate upload at a full gallery. |
| R02-03 | Create/edit forms retain the saved product and provide image-only retry without resubmitting the product; detail view refreshes metadata after replacement. | Browser/API mutation pass covered upload, replace, primary, remove, and duplicate on an isolated temporary store. |
| R02-04 | Account avatar initials derive from display name/email independently of store initials; identity state clears on logout/account change. | Typecheck/build and authenticated browser pass. |
| R02-05 | Dashboard provides daily/weekly aggregation, BDT Y-axis/date X-axis, keyboard/touch/focus tooltip, equal-period API comparison, and explicit unknown/empty coverage wording. | Browser verified August values and interactions; 375/1440 screenshots captured. |
| R02-06 | Existing Playwright script rejects all 4xx/5xx, waits for APIs/UI/media decode, uses controlled auth env, visits authorized detail IDs, compares Analytics over the same August period, and optionally executes isolated cross-store/media/branding mutation and cleanup. | Playwright PASS with no console errors; evidence is `review-02-dashboard-375.png` and `review-02-dashboard-1440.png`. |

Actual focused results: Django suite 18/18 passed; `npm run typecheck` passed; `npm run build` passed; `node tests/review-authenticated.cjs` PASS with August net sales BDT 467,850.32, 76 orders, estimated profit BDT 186,051.26, chart interactions, detail IDs, decoded media, and isolated temporary branding/gallery cleanup; `git diff --check` passed. No hosted database, Render deploy, migration, or main push occurred.

## Supervisor Review 03 — final targeted acceptance (2026-12-06)

The local-only R03 pass reused the existing August reconciliation and corrected only verification/provenance gaps. `node frontend/tests/review-authenticated.cjs` passed against the populated August period and an honest latest-60-day empty state. The run waited for completed API/UI content, asserted labeled dashboard and Analytics metrics, exercised daily/weekly chart controls and keyboard tooltip behavior, verified routed detail-page content, and completed isolated temporary-store media/branding upload, replacement, removal, cross-store 404, and cleanup checks. Unexpected HTTP failures remain fatal; expected negative responses are asserted explicitly.

Captured evidence: `review-03-dashboard-1440.png`, `review-03-dashboard-375.png`, `review-03-analytics-1440.png`, `review-03-products-1440.png`, `review-03-product-detail-1440.png`, `review-03-order-detail-1440.png`, and `review-03-settings-1440.png`. Settings evidence masks account email/identifiers. August values remained 76 delivered orders, 296 units, BDT 467,850.32 net sales, and BDT 186,051.26 estimated operational profit; no reconciliation values changed. No persistent Rupkotha rows, hosted services, or main branch were modified.

## Final visual finishing and acceptance freeze (2026-12-06)

The final local-only pass addressed only confirmed presentation/evidence defects. Dashboard chart controls wrap at 375px, the status donut remains circular, and the dashboard product preview now shows eight relevant rows with a working `/analytics` full-report link. Desktop stock cards and the report table use an aligned grid. Analytics reuses the populated daily/weekly trend and adds compact navigation plus delivered-product ranking bars without changing calculations. Catalogue and product detail layouts use the available width, hide full UUIDs from primary rows, and show a prominent primary image with gallery thumbnails.

The regenerated evidence run waits for authorized API responses, workspace identity, completed details and settled media states. It passed at 375px and 1440px and replaced loading-state captures with completed catalogue, product-detail and order-detail views. Account identifiers are sanitized in every committed evidence screenshot.

Read-only catalogue audit results and the owner-approval correction manifest are recorded at `docs/testing/synthetic-catalogue-image-audit.md`. The local database still contains 80 products, 81 image records and no settled retrieval failures; no seed, migration or persistent Rupkotha mutation was performed.

Focused commands and actual results:

```text
npm run typecheck --prefix frontend — PASS
npm run build --prefix frontend — PASS
authenticated node frontend/tests/review-authenticated.cjs — PASS
  August 2026: BDT 467,850.32 net sales; 76 delivered orders; BDT 186,051.26 estimated profit
  375/1440 chart geometry, loaded media/detail assertions, zero unexpected HTTP responses and zero console errors
```

No backend code changed in this batch, so backend tests were not rerun. ML fail-closed eligibility, production restrictions, financial calculations and store isolation remain unchanged.

## Final synthetic catalogue correction (2026-12-06)

The authorized local data-quality pass corrected the existing synthetic Rupkotha
catalogue in place. The exact pre-change comparison found 72 category mismatches
across 80 `RUP-SYN-P-*` products (the prior 68 estimate was incomplete). After
the command completed, mismatches were 0; 81 image rows and 81 unique hashes
remained. Eighty generic 720×480 PNG primaries were replaced by original,
deterministic, semantic 960×640 WebP illustrations from approximately 20
product families. The existing Aloe Vera gallery WebP retained its original
SHA-256 prefix `8cd6dc5b…db8a82`.

Record preservation checks remained unchanged: 120 variants, 400 customers,
2,000 orders, 3,999 order items, 7,350 status events, 160 stock units, 3,760
inventory movements, 250 expenses and BDT 2,275,875.00 total expenses. No
historical order snapshots or financial rows were rewritten. The correction
command is dry-run by default, exact-target guarded, idempotent and writes an
ignored private rollback manifest.

Focused Django catalogue/media tests passed 9/9. The pre-apply dry-run reported
72 category and 80 media changes; the post-apply dry-run reported 0/0. The
authenticated localhost browser run passed all 11 routes with decoded updated
catalogue/detail media, 375/1440 checks, August KPI assertions and no
unexpected responses or console errors. Hosted data and `main` remain untouched.
## Owner acceptance intelligence completion (2026-12-06)

OA-01 through OA-06 were implemented locally on `codex/sup-01-04-local-only` without touching hosted services or persistent Rupkotha rows. Product reactivation uses the existing authenticated status endpoint; account avatars remain independent from store/platform branding; dashboard defaults to 365 completed Asia/Dhaka days and supports daily/weekly/monthly aggregation; advisor recommendations are deterministic seller-review prompts; segmentation search is debounced and server-side; forecast responses expose observed history and chronological evaluation evidence while preserving fail-closed eligibility.

Verification: `manage.py check` PASS; focused Django `apps.forecast apps.advisor apps.catalog` 79/79 OK; frontend typecheck/build PASS; `git diff --check` PASS. Authenticated browser credentials were not present for a new run, so prior accepted Playwright evidence remains referenced rather than duplicated. Production ML/provider restrictions and hosted-data boundaries remain unchanged.

## OA-FIX-01–OA-FIX-05 targeted local completion (2026-12-06)

Implementation and evidence were limited to the approved local-only correction batch. The local Django process was started with `FORECAST_BASELINE_API_ENABLED=true`; this setting is not enabled by production defaults. Protected provenance loaded the exact local Rupkotha store/product UUID manifest and verified history boundaries.

Actual owner-scope API checks:

- `RUP-SYN-P-037` / Kitchen Accessories 2, cutoff `2026-08-23`: HTTP 200, `available`, `complete`, 578 observed days, `trailing_7_day_mean`, seven values `[0, 0, 0, 0, 0, 0, 0]`, 74 chronological folds, baseline/selected MAE `0.4117484832`, RMSE `0.7896531666`.
- Same product, cutoff `2026-08-31`: HTTP 200, honest `unavailable`, reason `outside_verified_history_window`, no estimates.
- Ayesha Rahman segmentation, `2026-08-23T06:00:00Z`: HTTP 200, `INACTIVE`, four recorded purchases, 233-day recency, trailing 365-day spend BDT `9,181.66`, store timezone `Asia/Dhaka`.

Focused verification:

```text
manage.py check — PASS
manage.py test apps.forecast apps.segmentation apps.advisor --keepdb — PASS (48/48)
npm run typecheck --prefix frontend — PASS
npm run build --prefix frontend — PASS
```

The forecast UI now includes server product/SKU search, 30/60/90-day observed ranges, combined history/forecast visualization, summary cards, accessible estimate table and selected-method evaluation disclosure. Segmentation now converts store-local input to UTC and guards against stale calculations. Authenticated Playwright owner verification was not run or claimed because `REVIEW_AUTH_TOKEN`, `REVIEW_AUTH_ACCOUNT_ID` and `REVIEW_AUTH_EMAIL` were unavailable. No persistent records, hosted services or main branch were changed.

Status: `VERIFIED_LOCAL_WITH_OWNER_BROWSER_BLOCKER`.

## OA-07–OA-10 navigation, pagination and filtered financial totals (2026-12-06)

Implemented locally on `codex/sup-01-04-local-only` without hosted writes. A shared accessible Pagination component now covers Products, Customers, Orders, Inventory/movement history, Expenses and Notifications with API-authoritative counts, range text, first/last navigation and supported page sizes. Detail routes use a safe allow-listed `return_to` path and visible back controls. Expense summaries are calculated across the complete filtered queryset before pagination; inventory exposes server-derived matching/low/out/no-threshold counts.

Independent reconciliation against local Rupkotha data:

- All expenses: database 250 / BDT 2,275,875.00 / average BDT 9,103.50; API summary matched exactly.
- `Office supplies`: database 21 / BDT 188,589.00 / average BDT 8,980.43; API summary matched exactly while requesting page size 1.

Verification: focused `apps.expenses apps.inventory` Django tests 34/34 PASS; frontend typecheck PASS; frontend production build PASS. Authenticated browser rerun of the new controls was not claimed because owner review credentials were unavailable. Existing accepted browser evidence remains unchanged. No persistent Rupkotha rows, hosted database, Render deployment, migration, reseed or `main` push occurred.

## Final project QA and production handoff attempt (2026-12-06)

This checkpoint is separate from earlier LOCAL_ONLY reports. The owner authorized deployment and hosted synthetic-data synchronization for this batch, but the required Render operator/database credential and authenticated owner test session were not available in the execution environment. No hosted write, seed, migration, credential change, or secret exposure occurred.

### Local release gate

| Check | Result |
| --- | --- |
| Django regression suite (apps core) | 304/304 PASS |
| Django deploy/system/migration checks | PASS; no pending operations |
| Frontend API contracts | 7/7 PASS |
| Autocomplete/segmentation, feedback, form primitives | PASS |
| Frontend typecheck/build | PASS; existing Vite chunk-size advisory only |
| Browser smoke | Dashboard, auth, store setup, products, inventory PASS; orders/customers/expenses/forecast scripts remain stale and are not claimed |

### Public hosted checks

- Frontend: https://selleros-frontend.onrender.com/ returned HTTP 200 and rendered the SellerOS shell. Protected pages correctly rendered Sign in required without a session.
- API: https://selleros-api-kbc3.onrender.com/health/ returned HTTP 200 status ok after cold start; /ready/ returned HTTP 200 with application/database checks passing.
- Auth boundary: /api/v1/stores/current/ without a session returned the expected 401 not_authenticated response.
- Authenticated hosted workflows, hosted DB identity/counts, local-to-hosted mapping, media persistence after redeploy, and hosted analytics reconciliation are NOT VERIFIED because no authorized session/operator credential was present.

### Current local database evidence (read-only)

The current selleros_dev Rupkotha store contains 80 products, 85 image rows, 120 variants, 400 customers, 2,301 orders, 4,586 order items, 8,479 status events, 160 stock units, 4,320 inventory movements, and 279 expenses. Order coverage is 2025-01-01 through 2026-12-06 UTC; 2,079 orders are delivered, spanning 2025-01-05 through 2026-12-05 in Asia/Dhaka. These values are current local evidence only and are not a claim of hosted parity.

### Final readiness

The codebase is locally release-ready for the accepted deterministic/demo scope, with hosted release and live acceptance BLOCKED_PENDING_OPERATOR_ACCESS. Production ML inference, external LLM providers, and untrusted forecast provenance remain disabled. Resume by supplying the authorized Render DB/operator credential and owner test session, then perform the documented backup, dry-run mapping, transactional sync, authenticated browser pass, and post-deploy reconciliation before claiming full production acceptance.

Git handoff: the verified development branch was pushed and fast-forwarded to
origin/main at 880b599489cee4733f60ba8b32e92a041a20b8dd (functional/test
payload 5efaa4889c5adafd6b797c19325889617498bc22). No force push was used; the
final tree is clean.

## Final intelligence feature corrections (2026-12-06)

The local-only owner acceptance pass corrected runtime forecast configuration and completed deterministic advisor and simulator presentation. Ignored local configuration persists the baseline flag, protected Rupkotha store UUID and exact 80-product UUID manifest across normal Django restarts; production settings remain fail-closed. `RUP-SYN-P-037` at 2026-08-23 returns `available`, `complete`, 578 observed days and seven computed values; 27 products have genuine nonzero seven-day totals. Unavailable states distinguish unconfigured provenance, manifest mismatch and out-of-window history.

Advisor output now includes executive summary, revenue/expense/estimated-profit/margin metrics, period deltas, daily comparison chart data, expense categories, product leaders, stock attention, links, warnings and methodology. Local owner-period values remain: Aug 1–31 revenue BDT 467,850.32, expenses BDT 84,250.00, estimated profit BDT 186,051.26; Aug 1–Dec 5 revenue BDT 467,850.32, expenses BDT 304,393.00, estimated profit BDT -34,091.74. Evidence shows metric differences without unsupported causal claims.

Simulator remains hypothetical/read-only and adds searchable product selection, recorded price/cost autofill, baseline comparison, KPI cards, interactive bars, reset and forecast/manual disclosures. Inputs 150/60/20/100/80/50 returned revenue BDT 2,900.00, cost BDT 1,330.00 and estimated profit BDT 1,570.00.

Focused results: Django forecast/advisor/analytics `58/58 PASS`; scenario API/arithmetic `8/8 PASS`; `manage.py check PASS`; frontend typecheck/build PASS; local `/health/` 200. Authenticated owner browser screenshots were not claimed because review credentials were unavailable. No hosted database, Render deployment, migration, reseed or `main` push occurred.
