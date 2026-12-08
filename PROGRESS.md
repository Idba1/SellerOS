# SellerOS — execution checkpoint

## Initial baseline (2026-12-05)
- Remote main observed: 7fbab8816cef30da948bbe3c4d6c241ac6721e2f.
- Source: docs/testing/final-ui-analytics-verification.md at that revision.
- Repository report states fixed independent platform/store/account identities, dedicated product/order/customer/inventory/expense routes and authenticated product media. It reports 80 products, 120 variants, 81 product images, 160 stock units, 3,760 movements, 400 customers, 2,000 orders, 3,999 order items, 250 expenses, 6 notifications. All 80 products reportedly have images.
- Reported checks: frontend build, 33 focused Django tests, git diff --check, frontend and backend health HTTP 200. Latest browser automation not rerun (Playwright runtime unavailable); independent DB/API/UI reconciliation not claimed.
- These are repository-reported results, not independent execution by the supervisor. Recheck affected evidence at current local revision. No hosted deployment is authorized.
- Initial queue not yet executed. Next: SUP-01 after owner approval.

## Checkpoint template (append or update compactly per task)
- Task ID / status:
- Date / branch / starting SHA:
- Changes / files:
- Tests executed (command, actual counts/results):
- Browser evidence / report path:
- Data reconciliation / preservation:
- Failures, fixes and retests:
- Remaining blockers / next exact action:
- Code commit SHA(s) / push ref:
- Deploy trigger status / hosted modifications (expected none):
- Review status: pending / accepted / changes requested

## SUP-01–SUP-04 initial batch checkpoint (2026-12-05)
- Task IDs / status: SUP-01, SUP-02 and SUP-03 `IMPLEMENTED_UNVERIFIED`; SUP-04 `READY_FOR_REVIEW`.
- Date / branch / starting SHA: 2026-12-05, `main`, `7fbab8816cef30da948bbe3c4d6c241ac6721e2f`.
- Changes / files: dashboard and analytics request cancellation/version guards; `docs/testing/final-ui-analytics-verification.md` reconciliation evidence; task/checkpoint state updates. Existing branding, media and routed-detail implementation was rechecked rather than recreated.
- Tests executed: `npm run build` passed; `manage.py check` passed; `manage.py migrate --plan` reported no operations; `manage.py test apps.analytics apps.profit --keepdb` passed 30 tests; prior focused inventory/catalog suite remains 33/33 passed at the same source revision.
- Browser evidence: localhost dashboard shell and protected direct product/order/customer/inventory/expense routes were opened with the in-app browser. Guest authorization states, navigation and responsive dashboard shell rendered. Authenticated data UI could not be captured without exposing or resetting the private local demo password.
- Data reconciliation / preservation: verified local database `selleros_dev`, store `Rupkotha`, `Asia/Dhaka`. Latest 60-day period matched 0 events / 0 units / BDT 0.00 with coverage unknown. 2026-08-01..2026-08-31 matched 76 delivery events, 296 units, BDT 467,850.32 net sales, BDT 84,250.00 expenses and BDT 186,051.26 estimated profit across independent ORM, services, authenticated API and dashboard response. No database rows were mutated.
- Failures, fixes and retests: identified stale filter response race in dashboard/analytics; added AbortController and request-version guards; frontend build and analytics/profit tests passed after the fix.
- Remaining blocker / next exact action: owner must complete one authenticated browser review (or provide a controlled local sign-in takeover) for numeric UI screenshot and upload/media persistence evidence. Do not expose the password in chat or source.
- Code commit SHA / push ref: `e3d9e0d` (SUP-01), `43df6b5` (SUP-03), `3ba94ac` (SUP-04 evidence); local branch `codex/sup-01-04-local-only`. No main push.
- Deploy trigger status / hosted modifications: no Render deploy, hosted migration or hosted database write. `render.yaml` remains unchanged.
- Review status: pending supervisor review; push remains blocked until the owner verifies that this non-main ref is excluded from provider auto-deploy.

Record exact evidence, not just a completion percentage. Do not store credentials or private customer information. Do not amend commits just to make the progress file self-reference its own final SHA; record implementation SHA or use the next checkpoint.

## Review 01 correction batch checkpoint (2026-12-05)
- Task/status: Review 01 R01-01 through R01-12 implemented locally; `IMPLEMENTED_UNVERIFIED` pending authenticated owner browser evidence.
- Branch/starting SHA: `codex/sup-01-04-local-only`, `9990bf1`.
- Changes: analytics semantics and empty-history disclosure; atomic product gallery API; trusted synthetic forecast provenance; local-date frontend presentation; routed product/media workflows; identity refresh; current dashboard/forecast smoke selectors; review docs.
- Tests: focused Django command for analytics, catalog image API and forecast API — 15 tests, OK. `npm run build` — passed (`tsc --noEmit`, Vite build). Connected localhost browser checked signed-out Dashboard, Forecast and Products routes; console error log empty. `node tests/dashboard-smoke.cjs` remains blocked by missing `playwright` module and was not falsely marked passed.
- Reconciliation/preservation: existing documented local ORM/API values retained; no migrations, reseed, database writes or hosted access. No database-derived values were fabricated.
- Fixes/retest: corrected immediate primary-image uniqueness ordering on delete, primary demotion guard, multipart PUT parser support and frontend dashboard type contract; focused suite rerun 15/15.
- Remaining blocker: authenticated browser evidence for numeric dashboard/UI and media persistence still requires owner-controlled local sign-in; no password was exposed or reset.
- Commit/push/deploy: commits `22263ed`, `945da77`, `d5323bf`, `4ddbc6b`, `cb77af4`; working tree clean. No remote push was performed because LOCAL_ONLY policy requires an explicitly confirmed non-deploying authorized ref; no Render deploy or hosted DB modification occurred.

## Supervisor Review 01 final verification and handoff (2026-12-05)
- Task/status: SUP-04 / R01-11–R01-12 `VERIFIED_LOCAL`; all applicable R01 findings accepted locally. No Render deployment or hosted database access.
- Branch/starting SHA: `codex/sup-01-04-local-only`, `8d99e10` before the final handoff changes.
- Changes: pinned dev-only Playwright 1.57.0; current signed-out and authenticated smoke scripts; binary image renderer negotiation fix and explicit Accept-header regression; desktop/mobile synthetic dashboard screenshots; evidence updates.
- Tests: catalog/analytics/forecast focused suite 15/15 after fix; authenticated Playwright route sweep PASS (11 routes, 375/1440 widths, zero console errors/unexpected responses); dashboard smoke PASS; forecast smoke PASS; fresh ORM/service/API/UI August reconciliation all differences zero; `manage.py check` PASS; `migrate --plan` reports no operations; frontend typecheck/build PASS; API-client tests 7/7 PASS; `git diff --check` PASS.
- Browser evidence: `frontend/tests/review-authenticated.cjs`; `docs/testing/review-01-dashboard-375.png`; `docs/testing/review-01-dashboard-1440.png`. Temporary local token was deleted after use.
- Data preservation: local `selleros_dev` Rupkotha records were read-only during reconciliation and browser verification; no reseed, migration, persistent mutation, hosted write or Render access.
- Failure and fix: authenticated browser initially exposed HTTP 406 for private image content under `Accept: image/*`; `ProductImageContentView` now provides an image renderer and the explicit regression passes.
- Remaining limitations: persistent branding/gallery mutations were not run against Rupkotha rows; isolated Django tests cover those writes. RETURNED/REFUNDED reversal accounting and live ML release restrictions remain unchanged.
- Push/deploy: repository/provider trigger review found no `.github` deployment workflow and no branch-specific Render setting in `render.yaml`; verified commits are pushed to `origin/codex/sup-01-04-local-only` at `44ed2c2`. `origin/main` remains unchanged and no deployment hook was invoked.

## Supervisor Review 02 targeted closure checkpoint (2026-12-05)
- Task/status: R02-01 through R02-06 `IN_PROGRESS`; starting SHA `3ec684cef6d77fbf70387642720fddba34092fc8`.
- Branch: `codex/sup-01-04-local-only`; `origin/main` and hosted services remain out of scope.
- Required work: trusted synthetic coverage evidence, stale-media invalidation, partial-save recovery, independent branding fallback, interactive dashboard comparisons, and strengthened authenticated Playwright evidence.
- Preservation boundary: no migrations, reseeds, hosted writes, or Rupkotha mutation except isolated temporary verification records created and removed by the browser regression.

### Supervisor Review 02 completion checkpoint
- Task/status: R02-01 through R02-06 `VERIFIED_LOCAL`.
- Focused verification: Django 18/18, frontend `npm run typecheck`, frontend `npm run build`, `node --check tests/review-authenticated.cjs`, Playwright PASS, and `git diff --check` PASS.
- Browser evidence: authenticated route/detail sweep, all 4xx/5xx rejection, no console errors, decoded media, chart daily/weekly/keyboard tooltip, equal-period analytics reconciliation, isolated cross-store/media/branding mutations and cleanup, screenshots `docs/testing/review-02-dashboard-375.png` and `docs/testing/review-02-dashboard-1440.png`.
- August reconciliation: net sales BDT 467,850.32; delivered orders 76; estimated profit BDT 186,051.26. No persistent Rupkotha rows, hosted database, Render deployment, or `main` push was changed.
- Next action: commit verified R02 changes and push only to `origin/codex/sup-01-04-local-only`.

## Supervisor Review 03 final acceptance checkpoint (2026-12-06)
- Task/status: R03-01 through R03-03 `VERIFIED_LOCAL`; execution mode `LOCAL_ONLY`.
- Branch/starting SHA: `codex/sup-01-04-local-only`, `49f9356e2efba7ed0c00af0badcdff8e3dd94b62`.
- Changes: immutable synthetic forecast manifest and full seed-window verification; synchronized authenticated Playwright evidence with explicit August assertions, empty-state coverage disclosure, isolated UI media/branding mutations, detail-content checks, chart interactions and redaction.
- Tests executed: focused Django forecast/catalog image suite `16/16 OK`; `node --check frontend/tests/review-authenticated.cjs` PASS; authenticated Playwright `PASS` (11 routes, August dashboard/Analytics, 375/1440 screenshots, isolated temporary fixtures, explicit cross-store 404, no console errors/unexpected 4xx/5xx); screenshot inspection confirmed completed dashboards/Analytics and redacted settings.
- Reconciliation/preservation: August dashboard/API values matched existing ORM/service evidence (net BDT 467,850.32; 76 orders; 296 units; estimated profit BDT 186,051.26). Latest 60-day result remains `coverage_unknown`. Temporary fixtures were removed; Rupkotha rows were read-only.
- Reports/evidence: `docs/testing/final-functional-testing-report.md`, `docs/testing/final-ui-analytics-verification.md`, and `docs/testing/review-03-*.png`.
- Remaining limitation: trusted research forecasts require protected deployment-time store/product UUID configuration; absent or altered evidence fails closed. Production ML restrictions remain unchanged.

## Final visual finishing and acceptance freeze checkpoint (2026-12-06)
- Task/status: final visual freeze `VERIFIED_LOCAL`; no further implementation task should be initiated from this checkpoint.
- Branch/starting SHA: `codex/sup-01-04-local-only`, `c027a7eb13a5fa659760072d3683d88162110b22`.
- Changes: responsive dashboard/analytics/catalogue/detail polish; dashboard preview limited to 8 rows with a full-report link; settled and sanitized Playwright screenshot evidence; read-only synthetic image/category audit manifest.
- Tests: `npm run typecheck` PASS; `npm run build` PASS; authenticated `node frontend/tests/review-authenticated.cjs` PASS with August 2026 populated metrics, latest-60-day unknown coverage, 375/1440 chart geometry, loaded media/detail assertions and zero unexpected responses/console errors.
- Evidence: `docs/testing/review-03-dashboard-375.png`, `review-03-dashboard-1440.png`, `review-03-analytics-1440.png`, `review-03-products-1440.png`, `review-03-product-detail-1440.png`, `review-03-order-detail-1440.png`, `review-03-settings-1440.png`.
- Data preservation: 80 products/81 images were audited read-only; no Rupkotha rows, hosted database, migrations or seed commands were changed. Category/image corrections remain a proposed owner-approval manifest only.
- Remaining limitation: generated catalogue illustrations are generic rather than semantic product photography, and 68/80 repeated seed category assignments are proposed for review. Forecast fail-closed and production ML restrictions remain unchanged.

## Owner acceptance intelligence completion (2026-12-06)
- Task/status: OA-01 through OA-06 implemented and locally verified on `codex/sup-01-04-local-only`; execution remains LOCAL_ONLY.
- Changes: product reactivation; persistent independent seller avatar presentation; 365-day dashboard default with monthly aggregation; evidence-backed advisor prompts; debounced server-side segmentation search; forecast product/SKU search with observed history and evaluation evidence.
- Tests: `manage.py check` PASS; focused Django `apps.forecast apps.advisor apps.catalog` 79/79 OK; `npm run typecheck --prefix frontend` PASS; `npm run build --prefix frontend` PASS; `git diff --check` PASS.
- Browser: existing accepted Playwright evidence remains valid; this run did not rerun authenticated Playwright because review credentials were not present in the environment. No persistent Rupkotha rows were changed.
- Remaining limitation: authenticated browser rerun requires the owner-controlled local review token; production ML/provider restrictions remain unchanged.

## OA-FIX-01–OA-FIX-05 forecast and segmentation correction (2026-12-06)
- Branch/start: `codex/sup-01-04-local-only`, `3afa8d7`; LOCAL_ONLY.
- Effective local configuration: deterministic baseline enabled in the local server process with `FORECAST_BASELINE_API_ENABLED=true`; protected store UUID, exact local product UUID manifest and owner scope supplied from local environment only. Production default remains false.
- Owner scenario evidence via safe in-process authenticated API: `RUP-SYN-P-037` / Kitchen Accessories 2 at `2026-08-23` returned `available`, `complete`, 578 observed days, method `trailing_7_day_mean`, values `[0, 0, 0, 0, 0, 0, 0]`; 74 chronological folds, baseline/selected MAE `0.4117484832`, RMSE `0.7896531666`. `2026-08-31` correctly returned unavailable with `outside_verified_history_window`.
- Segmentation evidence: server-side Ayesha search located Ayesha Rahman 131 beyond the first page; `2026-08-23T06:00:00Z` returned `INACTIVE`, 4 purchases, recency 233 days, trailing spend BDT 9,181.66. No customer or product rows were changed.
- Tests: `manage.py check` PASS; focused Django `apps.forecast apps.segmentation apps.advisor` 48/48 OK; frontend typecheck/build PASS. Authenticated browser verification is not claimed because no owner token was available.
- Next action: supervisor visual acceptance review; freeze implementation afterward.

## Final synthetic catalogue correction (2026-12-06)
- Task/status: authorized local Rupkotha catalogue data-quality correction `VERIFIED_LOCAL`.
- Branch/starting SHA: `codex/sup-01-04-local-only`, `c4c876d`.
- Changes: added a dry-run-by-default, exact `selleros_dev`/owner/store scoped correction command; corrected all 72 verified category mismatches; replaced 80 generated generic PNG primaries with deterministic original semantic WebP illustrations; preserved the existing Aloe Vera user-uploaded WebP; updated future seed/image-population logic; added focused regression tests and ignored private rollback manifests.
- Data evidence: products 80, images 81, unique hashes 81, variants 120, customers 400, orders 2,000, order items 3,999, status events 7,350, stock units 160, inventory movements 3,760, expenses 250 (BDT 2,275,875.00) before and after. Category mismatches 72 → 0. Aloe hash `8cd6dc5b…db8a82d` unchanged. No historical snapshots or financial rows were rewritten.
- Tests: focused Django `apps.catalog.tests.test_synthetic_catalogue apps.catalog.tests.test_product_image_api --keepdb` passed 9/9; command dry-run before apply reported 72/80 and after apply reported 0/0; authenticated `node frontend/tests/review-authenticated.cjs` passed 11 routes, 375/1440 checks, decoded media, August metrics and zero unexpected responses/console errors; `git diff --check` passed.
- Evidence/report: `docs/testing/synthetic-catalogue-image-audit.md`, refreshed `docs/testing/review-03-products-1440.png` and `review-03-product-detail-1440.png`; private rollback manifest remains ignored under `backend/var/catalogue-correction/`.
- Commits: implementation `675d709`; verification/docs/evidence `31d45b1`. Both are pushed to `origin/codex/sup-01-04-local-only`; no hosted DB, Render deployment or `main` merge.
- Remaining limitation: imagery is synthetic representative illustration, not licensed product photography; hosted data remains unchanged.

## Owner feedback OA-07–OA-10 (2026-12-06)
- Task/status: implemented locally on `codex/sup-01-04-local-only`; execution remains LOCAL_ONLY.
- Changes: added reusable accessible pagination across Products, Customers, Orders, Inventory/movement history, Expenses and Notifications; added allow-listed detail return paths/back controls; added pre-pagination expense aggregates; added inventory stock-state summary counts and filter-aware expense summary cards.
- Reconciliation: local Rupkotha ORM expense totals were 250 records, BDT 2,275,875.00, average BDT 9,103.50; authenticated in-process API returned the same count and summary with page size 10. `Office supplies` independently reconciled as DB 21 / BDT 188,589.00 / average BDT 8,980.43 and API 21 / BDT 188,589.00 / average BDT 8,980.43 while returning one page row.
- Tests: `manage.py test apps.expenses apps.inventory --keepdb --verbosity 1` PASS (34/34); `npm run typecheck --prefix frontend` PASS; `npm run build --prefix frontend` PASS. Authenticated browser rerun was not claimed because no owner review token was available; prior accepted browser evidence remains unchanged.
- Files: `frontend/src/components/Pagination.tsx`, `frontend/src/navigation/listState.ts`, affected workspace components/API decoders/styles, expense/inventory API views and focused tests.
- Remaining limitation: full browser verification of all page-size controls and back/forward preservation requires owner-controlled review credentials. No persistent Rupkotha rows were modified.

## Final intelligence feature corrections (2026-12-06)
- Branch: `codex/sup-01-04-local-only`; LOCAL_ONLY. No hosted DB, Render deploy, migration, reseed or `main` push.
- Forecast root cause was missing protected UUID manifest in the normal local process; the old fallback misreported provenance failures as `history_before_product_record`. Ignored `backend/.env` now persists the exact local manifest and store scope. `RUP-SYN-P-037` at `2026-08-23` returns HTTP 200 `available`, `complete`, 578 observed days and seven computed values; 27 products have genuine nonzero seven-day totals. Provenance failures now report explicit unconfigured, mismatch or out-of-window codes.
- Advisor UI/API now expose executive summary, BDT revenue/expense/profit/margin cards, period deltas, daily comparison bars, product leaders, expense categories, stock attention, links, warnings and methodology diagnostics. Actual owner-period values: Aug 1–31 revenue BDT 467,850.32, expenses BDT 84,250.00, estimated profit BDT 186,051.26; Aug 1–Dec 5 revenue BDT 467,850.32, expenses BDT 304,393.00, estimated profit BDT -34,091.74. Causation is not asserted.
- Simulator supports product search/autofill, baseline versus modified results, KPI cards, comparison chart and reset without mutation. Supplied inputs independently return revenue BDT 2,900.00, cost BDT 1,330.00, estimated profit BDT 1,570.00.
- Tests: focused Django forecast/advisor/analytics 58/58 PASS; scenario API/arithmetic 8/8 PASS; `manage.py check` PASS; frontend typecheck/build PASS; local `/health/` 200. Owner-authenticated browser verification remains blocked without review credentials.
## Complete demand intelligence, advisor and smart search (2026-12-06)
- Branch: `codex/sup-01-04-local-only`; LOCAL_ONLY boundary preserved.
- Added store-scoped paginated catalogue forecast overview with exact manifest/history checks, product stock/image metadata, eligibility reasons and historical-demo cutoff selection. At `2026-08-23`: 80 products; 70 available; 27 nonzero; 43 genuine zero; 10 unavailable; 30 stock-attention.
- Forecast page now separates catalogue planning from product detail. Advisor defaults to 12 months, adds reporting presets and deterministic guided questions. Shared cancellable keyboard Autocomplete is used by Products, Customers, Segments, Forecast and Simulator.
- Tests: focused Django `apps.forecast apps.advisor` 40/40 PASS; frontend typecheck/build PASS; `git diff --check` PASS. Read-only authenticated catalogue API returned HTTP 200 with the counts above.
- Owner-authenticated browser run remains blocked because no review credentials are available. No database rows, hosted services, Render, migrations, reseed or main branch changed.

### Smart-search follow-up coverage (2026-12-06)
- Orders and Inventory now show bounded, debounced, store-scoped suggestions while typing.
- Expense list API search matches description/category/vendor/receipt and preserves existing filters; `apps.expenses` focused suite passed 10/10.

## Premium sidebar, store identity and account navigation (2026-12-06)
- Status: IMPLEMENTED_UNVERIFIED on `codex/sup-01-04-local-only`; no backend or database changes.
- AppLayout now presents the fixed SellerOS mark, live store card/dropdown, grouped navigation, notification count and independent seller account menu. Store logo and profile image remain sourced from their existing authenticated APIs.
- `npm run typecheck` and `npm run build` passed. Authenticated browser verification remains blocked by missing review credentials; local Playwright launch also lacked an installed browser executable.

## Store-centric topbar and independent personal profile (2026-12-06)
- Implemented on `codex/sup-01-04-local-only` with no backend or database changes. The global topbar now presents the persisted store logo/name, `My store`, chevron and notification count; its menu links to Store profile, Settings, Notification preferences and Sign out.
- Settings now has accessible Store profile and Personal profile tabs. Store branding and personal avatar editors remain independent and use the existing authenticated APIs.
- Evidence: `npm run typecheck --prefix frontend`, `npm run build --prefix frontend` and `git diff --check` passed. Authenticated browser evidence remains owner-credential/browser-executable dependent; no screenshot or end-to-end browser pass is claimed.

## Final store-centric navigation and settings design (2026-12-06)
- Removed the sidebar store card, store identity, authorization note and Manage group. The sidebar now contains only the fixed SellerOS brand and Workspace/Intelligence routes.
- Added Personal profile to the top-right store dropdown while keeping Store profile, Settings, Notification preferences, sign-out, notification count and accessible dismissal behavior intact.
- `npm run typecheck --prefix frontend`, `npm run build --prefix frontend` and `git diff --check` passed. No backend or persistent data changed; browser evidence remains blocked by missing owner credentials and browser executable.

## Final navigation placement correction (2026-12-06)
- Restored the MANAGE sidebar group with Store Settings and Notifications per the owner-finalized layout. Store logo/name and personal identity remain absent from the sidebar.
- The store-centric topbar and dropdown shortcuts remain unchanged. No backend, database, hosted service or business functionality changed.

## Critical inventory loading regression fix (2026-12-06)
- Confirmed root cause on localhost: duplicate stale Django processes served an older `/api/v1/inventory/` response. The response was HTTP 200 with `count=160` and 20 rows but no `summary`, causing `decodeStockUnitPage` to reject it.
- After stopping only the verified local `runserver 127.0.0.1:8000` processes and starting the current revision, authenticated HTTP returned `count=160`, `results=20`, and `summary={matching_stock_units:160, low_stock_units:19, out_of_stock_units:35, without_threshold_units:0}`. No persistent records were changed.
- Fixed user-facing error classification and added complete-summary pagination/filter regression coverage. Inventory 26/26 and related API 33/33 passed; frontend typecheck/build and diff checks passed. Browser E2E remains blocked by missing owner credentials/browser executable.

## Fixed sidebar and professional scrolling behaviour (2026-12-06)
- Implemented in `AppLayout` and shared shell styles only. Desktop sidebar is fixed to the left at 100dvh with internal nav scrolling and the topbar remains sticky; the app body retains normal document scrolling and table horizontal scrolling.
- Mobile navigation retains the existing drawer/scrim behavior and now prevents background scroll while open, restoring it when closed. Store identity remains topbar-only and MANAGE remains visible in the sidebar.
- Evidence: `npm run typecheck --prefix frontend`, `npm run build --prefix frontend`, and `git diff --check` passed. Browser viewport/long-page verification is not claimed because the known local Playwright executable and owner credentials remain unavailable.
- Post-run fix: desktop `.app-body` now explicitly occupies grid column 2; localhost Vite serves the rebuilt shell with HTTP 200.

## Recent synthetic Rupkotha dataset extension (2026-12-06)
- Task/status: completed and verified locally on `codex/sup-01-04-local-only`; LOCAL_ONLY remains in force.
- Changes: added `extend_rupkotha_data` with exact database/store/product-manifest guards, deterministic date-keyed order/expense generation, dry-run/apply/idempotent behavior and ignored rollback metadata. Trusted forecast provenance now checks exact references and contiguous observed delivery days through the configured cutoff; late synthetic catalogue timestamps anchor to immutable first deliveries.
- Applied evidence: existing counts are now 80 products, 120 variants, 400 customers, 2,300 orders, 4,584 items, 160 stock units, 4,318 movements, 279 expenses and 7 notifications. Extension added 300 orders, 585 items, 558 deductions and 29 expenses through 2026-12-05; no negative stock and no delivery-day gaps.
- Reconciliation: Sep 1–Dec 5 ORM/API values match exactly (269 delivered orders, 773 units, gross BDT 1,319,612.00, discounts BDT 14,069.60, net BDT 1,305,542.40; delivery BDT 26,885.00; operating expenses BDT 388,546.00). Catalogue forecast API: 74 available, 26 nonzero, 48 genuine zero, 6 unavailable; RUP-SYN-P-037 is available at the Dec 5 cutoff.
- Tests: `manage.py check` PASS; focused forecast/analytics/profit suite 24/24 PASS; `git diff --check` PASS. Browser evidence is not claimed because owner credentials and a local Playwright executable are unavailable. No hosted DB, Render deployment, migration, reseed or `main` push.
- Report: `docs/testing/recent-dataset-extension-report.md`. Private rollback data is ignored under `backend/var/recent-dataset-extension/`.

## Final dashboard, sticky header and financial data integrity corrections (2026-12-06)
- Status: IMPLEMENTED_LOCAL; LOCAL_ONLY on `codex/sup-01-04-local-only`.
- Root cause: 36 recent `RUP-SYN-ORD-*` delivered orders each contain one missing immutable product-cost snapshot. The four source products were intentionally seeded with unknown unit cost; seller delivery cost is present for all affected records. No historical row was rewritten.
- Corrective implementation: future synthetic extension orders skip products with unknown unit cost when creating delivered evidence; profit serializers/services expose affected order/item counts and IDs; Dashboard, Profit Intelligence and Advisor use the same completeness semantics; sticky topbar, partial-month labels and status-cohort disclosures were improved.
- Actual reconciliation: 1,074 delivered orders, 3,927 units, BDT 6,512,226.28 net sales, BDT 103,395.00 seller delivery cost, 36 missing-cost orders/items, zero missing delivery-cost orders. Dashboard API matches the database/service exactly; estimated profit remains unavailable.
- Tests: `manage.py check` PASS; focused Django suite 19/19 PASS; frontend typecheck/build PASS; `git diff --check` PASS. Authenticated browser screenshots were not rerun because owner credentials and a local Playwright browser executable were unavailable.
- Report: `docs/testing/final-dashboard-financial-integrity-report.md`.

## Searchable order creation dropdowns and stock-aware product selection (2026-12-06)
- Status: IMPLEMENTED_LOCAL on `codex/sup-01-04-local-only`; execution remains LOCAL_ONLY.
- Added a server-filtered, paginated order-option API returning only active products with positive sellable stock and only active, positively stocked variants. Search covers product names, product SKUs and variant SKUs/names across the complete store catalogue.
- Replaced order creation selects with shared cancellable Autocomplete controls. Product suggestions include authenticated thumbnails, price, SKU and available stock; customer suggestions are store-scoped and support guest orders.
- Client-side duplicate-row demand checks are advisory only; confirmation still uses the existing server lock, aggregate stock demand and immutable price/cost snapshot transaction.
- Tests: focused catalogue/order/confirmation suite 21/21, including the new store-scoped order-options coverage; Django check PASS, frontend typecheck/build PASS, `git diff --check` PASS. Authenticated browser verification remains unavailable without owner credentials and a local Playwright executable; persistent Rupkotha data was unchanged.

## Premium Store Settings and Personal Profile Redesign (2026-12-06)
- Status: IMPLEMENTED_UNVERIFIED; LOCAL_ONLY on `codex/sup-01-04-local-only`.
- Reworked `frontend/src/stores/StorePages.tsx` and shared settings styles into a two-tab, single-panel settings workspace. Store Profile now has integrated branding, a responsive business-information form, compact regional disclosures and right-aligned Save/Reset actions. Personal Profile now has one prominent avatar, editable supported fields, read-only sign-in email and compact account information.
- Existing `getCurrentStore`, `updateStore`, store-logo, account and profile-image APIs remain authoritative. No schema, backend, database, persistent Rupkotha record, hosted service or production setting changed. Identity synchronization remains event-driven and independent.
- Evidence: `npm run typecheck --prefix frontend` PASS; `npm run build --prefix frontend` PASS; `git diff --check` PASS. Authenticated localhost read-only verification PASS on `/settings`: Store Profile loaded the single store logo, business form, compact actions and read-only BDT/Asia-Dhaka defaults; switching to `/settings#account` loaded the independent personal photo, supported fields, read-only sign-in email and associated-store metadata. No account or store data was mutated. Upload/replacement/removal persistence and committed screenshots remain unclaimed because those checks require isolated mutation fixtures and sanitized capture.

## Critical Profit Intelligence runtime crash and financial integrity fix (2026-12-06)
- Status: VERIFIED_LOCAL on `codex/sup-01-04-local-only`; LOCAL_ONLY preserved.
- Confirmed live root cause: the running `--noreload` Django process predated the current serializer and omitted `completeness` counts/IDs. After restarting with `backend\\.venv`, authenticated HTTP returned the complete documented response. Frontend now strictly decodes all nested fields and renders a recoverable protocol error for stale/malformed payloads; a route error boundary keeps the application shell available.
- Read-only financial evidence: Aug 1–31, 2026 ORM/API both report net BDT 509,935.32, 86 delivered orders, 324 units, product cost BDT 207,164.10, delivery BDT 8,250.00, expenses BDT 86,569.00, estimated profit BDT 207,952.22, margin 40.78%. Dec 6, 2025–Dec 5, 2026 both report net BDT 6,512,226.28, 1,074 delivered orders, 3,927 units, delivery BDT 103,395.00, expenses BDT 1,277,331.00, 36 missing immutable product-cost orders/items and unavailable profit. Sep 1–Dec 5, 2026 both report net BDT 1,305,542.40, 269 orders, 773 units, delivery BDT 26,885.00, expenses BDT 388,546.00 and the same unavailable status.
- Affected records are the recent synthetic `RUP-SYN-ORD-*` orders using products `RUP-SYN-P-075`, `077`, `079` and `080`, whose catalogue unit costs remain unknown. No historical rows were overwritten; the extension generator already fails safe for future delivered records.
- Evidence: `apps.profit` 11/11; Profit/Advisor/Analytics 46/46; frontend contract decoder, typecheck and build PASS; Django check PASS. Live API contract was verified authenticated; browser UI evidence remains blocked by missing owner credentials/local Playwright executable.

## Shared autocomplete selection and customer segmentation interaction (2026-12-06)
- Status: VERIFIED_LOCAL on `codex/sup-01-04-local-only`; execution remained LOCAL_ONLY.
- Changed `frontend/src/ui/Autocomplete.tsx` to separate query changes from entity selection, cancel stale searches, dismiss on outside interaction/Escape/blur/submit, expose stable option keys, and report recoverable suggestion-load errors. The selected item is now committed only through `onSelect`.
- Changed `frontend/src/segments/Segments.tsx` to keep one selected authorized customer object, remove duplicate/native selection and auto-first behavior, preserve context through calculation, and reject mismatched response customer IDs. Forecast/Simulator selection labels were updated for the shared contract.
- Verification: `node frontend/tests/autocomplete-segmentation-contract.cjs` PASS; `npm run typecheck --prefix frontend` PASS; authenticated localhost `/segments` flow PASS — searching `Sumaiya`, selecting `Sumaiya Khan 010` closed the suggestion list and enabled calculation; the server returned `High Value`, 6 eligible purchases, and BDT 12,344.00 trailing spend. No database mutation, migration, seed, hosted service or main-branch operation occurred.

## Final project QA and deployment checkpoint (2026-12-06)

Status: PARTIAL / BLOCKED_HOSTED_DATA

Local quality evidence:

- backend test apps/core — 304/304 PASS.
- makemigrations --check --dry-run, migrate --plan, and production check --deploy — PASS; no pending migrations or deploy warnings.
- API contracts — 7/7 PASS; autocomplete/segmentation, feedback, and form-primitives contracts — PASS.
- Frontend typecheck and production build — PASS (existing Vite chunk-size advisory only).
- Corrected browser harnesses auth, store setup, products, inventory, and dashboard — PASS. Expected 401/404/configuration diagnostics are classified explicitly.
- Orders, customers, expenses, and forecast smoke scripts remain stale against current selectors/strict fixtures and are not counted as passes; no production defect was inferred from those harness failures.

Hosted evidence:

- selleros-frontend.onrender.com — HTTP 200; SellerOS shell loads and protected routes show Sign in required when unauthenticated.
- selleros-api-kbc3.onrender.com/health/ — HTTP 200 status ok after cold start; /ready/ — HTTP 200 with app=ok and database=ok.
- /api/v1/stores/current/ without a session — expected 401 not_authenticated.
- No hosted database/operator credential, owner session, or Render API credential was present. Hosted identity inspection, backup, Rupkotha synchronization, authenticated live workflows, and hosted DB/API/UI reconciliation remain blocked/not verified. Hosted data was not modified.

Current local database snapshot (read-only): 80 products, 85 images, 120 variants, 400 customers, 2,301 orders, 4,586 order items, 8,479 status events, 160 stock units, 4,320 movements, and 279 expenses. Orders cover 2025-01-01 through 2026-12-06 UTC; 2,079 are delivered (2025-01-05 through 2026-12-05 Asia/Dhaka). These counts are current evidence only and do not imply hosted parity.

Production ML/provider restrictions remain fail-closed; no secrets, personal media, database dump, or credentials were committed.

Git handoff: commits 585a407 and 5efaa48 were pushed to the authorized
development branch, then integrated with a fast-forward into origin/main.
Final release revision is 880b599489cee4733f60ba8b32e92a041a20b8dd
(functional/test payload 5efaa4889c5adafd6b797c19325889617498bc22); working
tree clean.

## Complete Profit Intelligence data integrity and user experience (2026-12-06)
- Status: VERIFIED_LOCAL on `codex/sup-01-04-local-only`; execution remained LOCAL_ONLY.
- Root cause/data evidence: four seed products intentionally have `unit_cost=NULL`; they produce 36 missing delivered immutable snapshots (Phone Cover 4: 18, Kitchen Accessories 4: 6, Eid Gift Box 4: 6, Desk Organizer 4: 6) dated 2026-09-05–2026-12-05. The complete local history has 61 null snapshots (36 delivered, 20 cancelled, 5 pending). No trusted historical cost source exists, so no current cost or zero was substituted.
- Implementation: `period_profit`/Profit API now carry expense categories plus affected orders/products; the Profit workspace has server-driven Today/7/30/90/12-month/custom controls, timezone/date disclosure, six financial KPIs, daily/monthly trends, cost mix, profit bridge, actionable missing-cost review, pagination/search and expandable technical disclosure. Existing financial rules and unknown-vs-zero semantics are unchanged.
- Independent evidence: ORM and authenticated API/browser agree for Aug 1–31 (net BDT 509,935.32; product BDT 207,164.10; delivery BDT 8,250.00; expenses BDT 86,569.00; profit BDT 207,952.22; 86 orders; 324 units), Sep 1–Dec 5 (net BDT 1,305,542.40; delivery BDT 26,885.00; expenses BDT 388,546.00; 269 orders; 773 units; 36 missing items; profit unavailable), and the default Dec 7, 2025–Dec 6, 2026 window (net BDT 6,478,100.22; delivery BDT 103,060.00; expenses BDT 1,277,331.00; 1,070 orders; 3,912 units; profit unavailable). Jan 1–31, 2020 correctly renders zero activity and zero chart points.
- Tests: `backend\.venv\Scripts\python.exe backend\manage.py test apps.profit --keepdb --verbosity 1` PASS (11/11); `manage.py check` PASS; `npm run typecheck --prefix frontend` PASS; `npm run build --prefix frontend` PASS; decoder regression PASS; `git diff --check` PASS. Authenticated Chrome localhost verification completed for all four periods with HTTP 200 responses; no persistent rows were mutated.
- Report: `docs/testing/final-dashboard-financial-integrity-report.md` now includes the Profit Intelligence reconciliation and evidence. Remaining limitation: the 36 synthetic missing-cost records remain intentionally incomplete and profit is unavailable for any period containing them until separately authorized evidence is supplied.
- Commits: `154c6ca` (implementation) and `2183f4d` (verification/docs), both pushed to `origin/codex/sup-01-04-local-only`; no deployment was triggered.

## Critical production stabilization and release recovery (2026-12-06)
- Status: **BLOCKED_PENDING_OPERATOR_ACCESS**.
- Compared the new stabilization brief with revision `0594a579b9b9304308153cffb0a500a7c541c067`; no new feature work, reseed or repeated audit was started.
- Confirmed and corrected the source-level Render defect: `render.yaml` now enables `FORECAST_BASELINE_API_ENABLED` and declares protected hosted synthetic provenance inputs. The backend still returns unavailable unless exact immutable store/product UUID evidence and verified history pass.
- Environment inspection found no Render API/service credential, hosted DB/operator credential, owner password or authenticated browser session. No hosted row, secret, backup, migration, seed or deployment was touched.
- Report: `docs/testing/production-stabilization-report.md`. Next action requires owner/operator access, then backup → dry-run mapping → transactional sync → deploy → authenticated DB/API/UI reconciliation.

## Final production recovery and release traceability (2026-12-07)
- Status: **PARTIAL / BLOCKED_HOSTED_DATA_ACCESS**.
- Read-only Render inspection confirmed `Idba1/SellerOS` on `main`, frontend and API `On Commit` deployment, the persistent `selleros-db` service, and live revision `1f320e9` for both public services. `/health/` and `/ready/` returned HTTP 200 with database readiness.
- Added safe release identity endpoints/build metadata (`GET /version/` and frontend `version.json`) with validated provider SHA and no sensitive configuration exposure. The endpoints are not yet present on the older live revision, so post-deploy parity must be checked after the next authorized deployment.
- Local verification: focused Django core `35/35 PASS`, frontend typecheck PASS, production build PASS, and `git diff --check` PASS.
- No hosted database, media, migration, seed, secret, or deployment hook was changed. A least-privilege hosted PostgreSQL/operator connection, recoverable backup, Rupkotha UUID manifest and owner-authenticated test session remain required before hosted synchronization and live acceptance can be claimed.
- Report: `docs/testing/production-recovery-release-report.md`.

## Final full-stack deployment and hosted synthetic seed (2026-12-09)
- Status: **DEPLOYED; HOSTED_AUTH_ACCEPTANCE_PENDING**.
- `origin/main` is at `b659fef402367895507b3e1e995f146347c32c43`. Render API deployment `dep-dcc6nv6q1p3s738imam0` and frontend deployment `dep-dcc6o86tlv9c73br6p90` completed from this commit. A follow-up environment update deployment `dep-dcc6q86tlv9c73brdhk0` reset `SELLEROS_RUN_HOSTED_SEED` to `false` and also completed successfully.
- The guarded hosted start command ran migrations and the authorized `seed_rupkotha_data --hosted-demo --confirm-rupkotha` path. Render startup logs reported the targeted persistent Rupkotha seed ready with **82 products, 120 variants, 401 customers, 2,000 orders, 4,008 items, 250 expenses, 3,760 movements and 6 notifications**. This is provider log evidence from the protected command, not a direct SQL export; no local database dump was uploaded.
- Public release checks after the final redeploy: frontend `/` 200, frontend `/version.json` = `b659fef402367895507b3e1e995f146347c32c43`, API `/version/` = the same SHA, `/health/` 200 and `/ready/` 200 with `app=ok` and `database=ok`.
- Local authenticated full-feature QA remains **309/309 Django business tests, 8/8 frontend API contracts, typecheck/build PASS, and Playwright PASS** for the supported core routes and responsive checks. Hosted authenticated feature acceptance, store isolation and DB/API/UI numerical reconciliation remain pending because the private SellerOS demo password/owner session was not available to this run. No credentials were guessed or exposed.
- Final main-parity redeploys were then completed from docs commit `76329b1128b09e1c3b37b69a24e4eee695e8fa67`: API `dep-dcc6spek1f9s73bqacj0` and frontend `dep-dcc6su6tlv9c73brl9fg`. Both public release identity endpoints now report that SHA.

## Responsive application shell correction (2026-12-09)
Status: VERIFIED_LOCAL_AND_DEPLOYED
- Root cause: the later premium-shell CSS reintroduced a `264px 1fr` grid after the original mobile drawer media query. At widths below 640px the fixed drawer was hidden, but `.app-body` remained in the second grid track, leaving the page compressed into the remaining pixels.
- Fix: added a final mobile cascade that switches `.app-shell` to a block flow and makes `.app-body`/`main` full-width while preserving the existing fixed drawer, scrim, independent nav scroll and body-scroll lock.
- Verification: authenticated-layout Playwright probe against localhost passed at 320, 375, 768, 1280, 1440 and 1920px. At 320/375px main width equals viewport, document overflow is 0, drawer opens and closes; all desktop/tablet widths have zero horizontal overflow. Frontend typecheck/build and `git diff --check` passed.
- The existing products/shell smoke scripts were not used as pass evidence because they fail on pre-existing stale selectors (`Add product` and `.profile`) unrelated to this CSS correction. No database or business data changed.
- Deployment: commit `89cd3659d1fd9ec151c690e0055a031fc12b3543` was pushed to `origin/main` and manually deployed through the authorized Render dashboard. API deployment `dep-dcc73s7avr4c738ai4hg` and frontend deployment `dep-dcc745m7bikc73e9idt0` succeeded. Cache-bypassed `/version/` and `/version.json` both report the new SHA; `/health/` and `/ready/` return 200 with app/database ready.

## Final production recovery deployment evidence (2026-12-07)
Status: PARTIAL / BLOCKED_AUTHENTICATED_HOSTED_ACCEPTANCE
- Owner-authorized manual deployments completed successfully for API `dep-dcar8au8bjmc73b57l0g` and frontend `dep-dcarb8vlk1mc73ba5jqg`, both serving `eb418b5645757d946a59c76dfa56b66d060be166`.
- Live `/version/` and `/version.json` now match exactly. API `/health/` and `/ready/` are HTTP 200 with app/database checks `ok`; the unauthenticated frontend shell renders and correctly requires sign-in for protected data.
- Render API startup logs show migrations and the guarded synthetic seed path reporting `81` products, `120` variants, `401` customers, `2,000` orders, `4,000` items, `250` expenses, `3,760` movements and `6` notifications. These are log totals only, not an independent hosted DB reconciliation or proof of account ownership.
- Hosted account login, store-level isolation, media persistence, authenticated feature workflows and DB/API/UI reconciliation remain unverified because no owner session or protected database/operator connection was available. No credentials were guessed; ML/provider restrictions remain unchanged.
- Evidence: `docs/testing/production-recovery-release-report.md`.

## Final functional enhancement, regression testing and production release (2026-12-09)
- Status: **VERIFIED_LOCAL; HOSTED_RELEASE_BLOCKED**.
- Implemented dedicated Add Product/Create Order routes, detailed customer purchase history, customer-facing store-branded invoice JSON/preview/PDF, separate customer delivery charge and seller delivery cost, and a transactional pre-shipment order-correction workflow with immutable audit evidence and net inventory movement.
- Current local Rupkotha counts remain 80 products, 85 images, 120 variants, 400 customers, 2,301 orders, 4,586 order items, 8,479 status events, 160 stock units, 4,320 movements and 279 expenses. No existing business rows were reseeded or rewritten.
- Evidence: Django `apps.inventory apps.orders apps.customers` **74/74 PASS**, isolated workflow **2/2 PASS**, frontend API contracts **7/7 PASS**, Django check/migration check/typecheck/build/diff check PASS, frontend HTTP 200, backend `/health/` HTTP 200. Authenticated Playwright passed all core routes with August 2026 API/UI KPI reconciliation, daily/weekly chart and keyboard tooltip checks, explicit empty-period unknown coverage, and 375px/1440px layout checks. A duplicate monthly axis key warning found by the browser run was corrected and the harness rerun cleanly.
- Evidence screenshots were refreshed and sanitized at `docs/testing/review-03-dashboard-375.png`, `review-03-dashboard-1440.png`, `review-03-analytics-1440.png`, `review-03-products-1440.png`, `review-03-product-detail-1440.png`, `review-03-order-detail-1440.png` and `review-03-settings-1440.png`. The legacy shell smoke remains uncounted; fixture-gated cross-store and temporary mutation branches were not run without isolated fixture credentials.
- Hosted phase-2 synchronization, deployment, and production DB/API/UI reconciliation remain unverified and were not attempted. Report: `docs/testing/final-functional-enhancement-and-release-report.md`.

## Invoice PDF download regression (2026-12-09)
- Status: **VERIFIED_LOCAL**; execution remained local-only.
- Confirmed root cause: the shared binary API client sent `Accept: image/*` for the invoice PDF request. DRF returned HTTP 406, which the invoice page surfaced as “The PDF could not be downloaded.”
- Corrected `requestBlob` to negotiate generic binary responses by default and added an explicit PDF renderer to the authenticated, store-scoped invoice endpoint. Product media remains compatible through the optional accept override.
- Evidence: invoice workflow Django test **2/2 PASS** including explicit PDF negotiation; frontend API contracts **8/8 PASS**; typecheck/build/diff checks PASS; authenticated localhost browser download returned `INV-0064C650DD2A.pdf` (HTTP 200, 997 bytes) with no page/console errors. No persistent records or hosted services changed.

## Estimated profit completeness correction (2026-12-09)
- Status: **VERIFIED_LOCAL**; the screenshot's unavailable state was traced to the original synthetic seed's four deliberate null-cost products: Phone Cover 4 (`RUP-SYN-P-075`), Kitchen Accessories 4 (`RUP-SYN-P-077`), Eid Gift Box 4 (`RUP-SYN-P-079`) and Desk Organizer 4 (`RUP-SYN-P-080`). This produced 4 missing catalogue costs, 61 missing order-item snapshots and 36 affected delivered orders.
- Added and executed `repair_rupkotha_profit_costs --apply --confirm-local` against the verified `selleros_dev`/Rupkotha target. The deterministic seed-formula costs were BDT 804.44, 857.56, 995.68 and 1,064.74 respectively. The command was idempotent, scoped to null costs on exact synthetic SKUs/order references, and emitted an ignored rollback manifest.
- After repair, a dry-run reports zero missing catalogue costs and zero missing snapshots. The seed generator now assigns costs to every future synthetic product without changing prices or historical order structure.
- Independent ORM and authenticated localhost UI verification for 2025-12-10 through 2026-12-09 matched: net revenue BDT 6,435,657.22; product costs BDT 2,598,766.82; delivery costs BDT 102,175.00; operating expenses BDT 1,260,116.00; estimated profit BDT 2,474,599.40; margin 38.45%; completeness `complete`; missing orders/items 0/0. Browser run reported no console or HTTP errors.
- Evidence: `manage.py test apps.profit --keepdb` **11/11 PASS**, targeted repair dry-run/apply/idempotence PASS, frontend typecheck/build PASS, diff check PASS. Hosted data and deployment configuration remain unchanged.

## Business-standard invoice PDF format (2026-12-09)
- Status: **VERIFIED_LOCAL**; the invoice PDF writer now produces a structured A4 business document instead of a plain text list. It includes SellerOS/store branding, invoice metadata, FROM/BILL TO sections, a readable item table, totals with a prominent amount-due block, payment status, disclosure and pagination/footer.
- Existing invoice payload semantics, authentication, store isolation, immutable order snapshots and seller-cost exclusion are unchanged. Multi-page output repeats the header and labels continuation pages.
- Evidence: focused invoice workflow **2/2 PASS** with format-marker assertions; PDF preview rendered as A4 (595×842 pt), a 60-line stress fixture rendered to 5 pages, and authenticated browser download returned `application/pdf` (4,129 bytes) with no page/console errors. Frontend typecheck/build and diff checks PASS. No business records changed.

## Full local release verification and hosted deployment gate (2026-12-09)
- Status: **VERIFIED_LOCAL; HOSTED_DATA_SYNC_BLOCKED**.
- Authenticated local browser verification passed Dashboard, Analytics, Products, product detail/gallery, Orders/order detail, Customers/customer detail, Inventory, Expenses, Settings, Notifications and Forecast at 375px and 1440px. August 2026 UI/API reconciliation remained BDT 509,935.32 delivered net sales, 86 delivered orders, 324 units and BDT 207,952.22 estimated profit; the latest-60-day state honestly reported unknown coverage. No unexpected page errors or HTTP responses were recorded.
- Business Django suite `manage.py test apps core --keepdb`: **309/309 PASS**. Dedicated ML research smoke in `.venv-ml`: **1/1 PASS**. Full discovery found 427 tests with one environment-only error because pandas is intentionally installed in the separate ML environment, not the application venv; no product/runtime assertion failed. Frontend API contracts **8/8 PASS**, typecheck PASS, production build PASS, and diff checks PASS.
- Observed local `selleros_dev` Rupkotha snapshot: 81 products, 86 images, 120 variants, 400 customers, 2,302 orders, 4,587 items, 8,483 status events, 161 stock units, 4,323 movements, 279 expenses and 12 notification events. These are local observations only and were not uploaded to a hosted database.
- Verified release commit `e332753` was pushed to `origin/main` as requested; Render's public `/version/` and `version.json` still served the previous `eb418b...` revision after bounded polling, so rollout completion is not claimed. Hosted synchronization remains blocked by the absence of a protected Render operator session/API credential and hosted PostgreSQL connection. No hosted seed, migration, backup, database write or secret change was attempted.

## Full-stack QA correction and release handoff (2026-12-09)
- Status: **LOCAL QA VERIFIED; HOSTED DB SYNC NOT CLAIMED**.
- Ran the current full smoke set after fixing a genuine Forecast React duplicate-key warning. `Forecast.tsx` now keys combined eligibility/warning diagnostics by reason plus index; forecasting eligibility, provenance and ML restrictions are unchanged.
- Evidence: `manage.py check` PASS; `migrate --plan` no operations; `manage.py test apps core --keepdb` **309/309 PASS**; ML research smoke **1/1 PASS** in `.venv-ml`; frontend API contracts **8/8 PASS**; typecheck/build/diff check PASS; browser smoke **10/10 PASS** (auth, dashboard, customers, expenses, forecast, inventory, orders, products, shell and store profile). Build emitted only the existing Vite large-chunk advisory.
- Read-only local identity: database `selleros_dev`; account `moniraislam793@gmail.com`; Rupkotha UUID `174435ed-28a8-4a96-ae4b-a049e21d5875`. Counts: 82 products, 87 images, 120 variants, 401 customers, 2,303 orders, 4,588 items, 8,487 status events, 162 stock units, 4,326 movements, 280 expenses and 16 notifications. No local rows changed in this run.
- Public Render checks before this source handoff: frontend `/version.json` and API `/version/` reported `89cd3659d1fd9ec151c690e0055a031fc12b3543`; `/health/` and `/ready/` returned 200 with database readiness. No protected hosted DB/operator session was available, so no raw DB upload or unverified hosted sync was attempted; hosted authenticated reconciliation is not claimed.
- Report: `docs/testing/full-stack-release-qa-2026-12-09.md`.

## Final main deployment and guarded hosted synchronization (2026-12-09)
- Status: **DEPLOYED; HOSTED AUTHENTICATED ACCEPTANCE PENDING**.
- `7522adaf8c4d847ec884256a950355aded72ff28` is live on the public frontend and API. Final public checks report matching release identities, API `/health/` 200 and `/ready/` 200 (`app=ok`, `database=ok`).
- Authorized guarded Render seed deployment `dep-dcc82bifngtc73dr4eg0` logged 82 products, 120 variants, 401 customers, 2,000 orders, 4,008 items, 250 expenses, 3,760 movements and 6 notifications for Rupkotha. No raw local DB dump was uploaded.
- Environment cleanup deployment `dep-dcc85s6tlv9c73bvv430` completed with `SELLEROS_RUN_HOSTED_SEED=false`; its startup log contains migrations and Gunicorn startup but no seed output. The earlier masked-value cleanup attempt (`dep-dcc83tnlk1mc73906d20`) repeated the idempotent seed and did not alter the target scope.
- Local QA remains 309/309 Django, 1/1 ML research smoke, 8/8 API contracts, 10/10 browser smoke, typecheck/build/diff checks PASS. Direct hosted SQL and authenticated owner UI reconciliation remain pending because the private demo password/DB console was unavailable.
