# SellerOS — supervisor review

## Initial review (2026-12-05)
Reviewed source: https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/docs/testing/final-ui-analytics-verification.md

Status: CHANGES / EVIDENCE REQUIRED, not a claim that implementation is broken.
- R-01 (P0): independent database/API/UI reconciliation is explicitly absent from the report. Verify SUP-01. UTC query format may be legitimate; confirm actual store-local range semantics before changing.
- R-02 (P0): browser automation was not rerun for the latest UI pass. Verify SUP-02 and SUP-04; do not equate HTTP 200 with functional correctness.
- R-03 (P1): dashboard report says previous chart components were preserved. Evaluate actual screenshots and improve only where needed (SUP-03).
- R-04: local-only boundary remains active. Do not deploy or modify hosted DB. Check auto-deploy before push.

No source changes or local tests were performed by the supervisor during this initial report review. Owner must approve the initial batch. Do not repeatedly audit already verified unrelated work.

## Review entry template
- Review ID / date / reviewed revision:
- Scope and evidence inspected:
- Finding / severity / file and line or test reference:
- Required correction and acceptance:
- Verdict: ACCEPTED / CHANGES_REQUESTED / BLOCKED / NOT_REVIEWED
- Linked task ID:

## Implementation response — SUP-01–SUP-04 (2026-12-05)
- R-01 / SUP-01: addressed with independent ORM, service, authenticated API and dashboard-response reconciliation documented in `docs/testing/final-ui-analytics-verification.md`. Zero-sales coverage remains explicitly unknown.
- R-02 / SUP-02 and SUP-04: direct protected route and guest authorization behavior was checked in the localhost browser. Authenticated upload/persistence and numeric UI screenshot evidence remain owner-review items because the private local demo password was not exposed or reset.
- R-03 / SUP-03: existing dashboard chart system and responsive CSS were inspected; stale range responses were fixed with request cancellation/version guards. Build and regression tests passed.
- R-04: LOCAL_ONLY boundary preserved. No Render deployment, hosted migration, hosted database write, or main push was performed.
- Supervisor verdict: NOT_REVIEWED. Owner/supervisor should review the evidence and complete the controlled authenticated-browser step before marking the batch VERIFIED.

## Review 01 correction response (2026-12-05)
- Reviewed revision: local `codex/sup-01-04-local-only` after `9990bf1`; supervisor files `REVIEW-01.md` and `TASKS-REVIEW-01.md` were preserved.
- R01-01/R01-02: corrected delivered customer-growth classification and zero-stock precedence; `test_dashboard_api` focused coverage passes.
- R01-03/R01-06: corrected product gallery locking, duplicate handling, primary invariants, atomic PUT replacement and primary-delete promotion; product-image tests pass.
- R01-04: synthetic forecast eligibility now requires server-configured owner/store/SKU/date provenance; lookalike and out-of-manifest tests pass.
- R01-05/R01-07/R01-08/R01-09/R01-10: corrected local-date disclosures, identity refresh event, routed product details, empty-history warning and forecast cutoff wording.
- R01-11/R01-12: current smoke selectors were updated; `npm run build` passed and focused Django suite passed 15/15. Playwright execution is blocked because the repository has no installed `playwright` module; localhost signed-out routes were manually checked with empty browser error logs.
- Data preservation: no local database writes, migrations, reseeds, Render deployment or hosted database access.
- Verdict: NOT_REVIEWED pending owner-controlled authenticated browser evidence for numeric UI and media persistence.

## Supervisor Review 01 final verification response (2026-12-05)
- Scope: final local-only handoff after the R01 correction commits; no duplicate implementation audit was performed.
- R01-11: accepted locally. `playwright@1.57.0` is pinned as a development-only dependency. Signed-out dashboard/forecast smoke and authenticated localhost route sweep pass. The authenticated run covers dashboard, analytics, products, routed product detail, orders, customers, inventory, expenses, settings, notifications and forecast, with zero console errors/unexpected responses and no horizontal overflow at 375px/1440px.
- R01-12: accepted locally. Fresh ORM/service/API/UI reconciliation for 2026-08-01..2026-08-31 reports 76 delivery events, 296 units, BDT 467,850.32 net sales, BDT 84,250.00 expenses and BDT 186,051.26 estimated operational profit; all reported differences are zero. The 31 dashboard revenue buckets sum to the same net sales value.
- Defect resolved during handoff: browser image requests with `Accept: image/*` returned 406; `ProductImageContentView` now negotiates the binary response and its regression test passes.
- Evidence: `docs/testing/final-ui-analytics-verification.md`, `docs/testing/final-functional-testing-report.md`, `frontend/tests/review-authenticated.cjs`, and the two synthetic dashboard screenshots under `docs/testing/`.
- Data and deployment safety: the temporary local review token was deleted; Rupkotha rows were not mutated; no hosted database, Render service, production configuration, or main branch was touched. Persistent branding/gallery mutations remain covered by isolated store-scoped tests rather than risking the demo records.
- Verdict: `VERIFIED_LOCAL / HANDOFF_READY`; remaining production restrictions are unchanged. The authorized non-main branch is pushed; `origin/main` and hosted services remain untouched.

## Supervisor Review 02 targeted closure response (2026-12-05)
- Reviewed revision: `3ec684cef6d77fbf70387642720fddba34092fc8` on `codex/sup-01-04-local-only`.
- Scope: only R02-01 through R02-06. Accepted Review-01 work and Rupkotha records remain preserved.
- Status at start: R02-01 through R02-06 `IN_PROGRESS`; evidence and verdicts will be recorded after the focused implementation and verification pass.
- Execution boundary: LOCAL_ONLY; no hosted database, Render deployment, migration, reseed, or `main` push.

### Review 02 final local verdict
- R02-01 through R02-06: `VERIFIED_LOCAL`.
- Evidence: forecast provenance regression coverage, product media duplicate/replacement tests, partial-save retry implementation, identity fallback correction, interactive dashboard period comparison, and the strengthened authenticated Playwright run all passed.
- Actual browser evidence: August 2026 dashboard and analytics values matched (net sales BDT 467,850.32; 76 delivered orders; estimated profit BDT 186,051.26); daily/weekly chart tooltip controls, detail routes, decoded media, and isolated temporary-store mutation/cleanup passed at 375px and 1440px.
- Safety: no migrations, reseeds, hosted writes, Render deployment, or persistent Rupkotha mutation; production ML restrictions remain unchanged.

## Supervisor Review 03 final targeted acceptance (2026-12-06)

- R03-01: `review-authenticated.cjs` now waits for authorized dashboard/analytics APIs, completed KPI values, loaded Rupkotha identity, and chart content before capturing evidence. August desktop/mobile dashboard, Analytics, products, product detail/gallery, order detail, and settings screenshots were captured; account identifiers are masked. The latest-60-day empty state remains explicitly `unknown` coverage.
- R03-02: synthetic forecast eligibility binds the protected store manifest to exact seeded product UUIDs, exact generated order references, and a contiguous 600-day local delivery window. Lookalike, modified, missing, or late-catalogue products fail closed; first/last event heuristics alone are insufficient.
- R03-03: authenticated browser evidence treats unexpected 4xx/5xx as failures, asserts expected cross-store 404 separately, requires isolated fixtures, verifies distinct replacement bytes and UI retry/remove controls, and checks actual detail-page content and labeled August metrics. Temporary records/tokens were cleaned up; persistent Rupkotha rows were not mutated.
- Result: `VERIFIED_LOCAL`. Focused Django tests (16/16), frontend typecheck/build, and the authenticated Playwright run passed. No hosted database, Render deployment, migration, reseed, or `main` push occurred. Remaining limitation: trusted forecast deployment requires the protected UUID manifest and history configuration documented in `docs/demo-runbook.md`.

## Final Intelligence Feature Corrections (2026-12-06)
- Forecast correction: local ignored configuration binds the protected store UUID and exact product UUID manifest; API reasons distinguish unconfigured, mismatch and out-of-window provenance. `RUP-SYN-P-037` at 2026-08-23 is available with complete 578-day history; 27 products return nonzero deterministic totals. Production defaults remain disabled.
- Advisor/simulator correction: deterministic advisor now returns seller-facing KPI/comparison/chart/product/expense/inventory evidence and diagnostics; simulator adds product search/autofill, baseline comparison, KPI cards, chart and reset without record mutation.
- Verification: Django forecast/advisor/analytics 58/58, scenario API/arithmetic 8/8, `manage.py check`, frontend typecheck/build and local health pass. Authenticated browser screenshots are not claimed without owner review credentials. No hosted data or main branch changed.

## Final visual finishing and acceptance freeze (2026-12-06)

- Dashboard: chart controls wrap at 375px, the order-status donut remains circular, the product preview is limited to eight rows with a functional full-report link, and the desktop stock/report grid is aligned.
- Analytics: the existing daily/weekly trend is reused with compact report navigation and an actual delivered-product ranking visualization; period semantics and calculations are unchanged.
- Products/details: catalogue uses the available desktop width without a redundant side panel, rows align thumbnails and readable names without full UUIDs, and details expose a prominent primary image plus gallery thumbnails.
- Evidence: Playwright waits for settled API/UI/media/workspace state and sanitizes account identifiers before writing `docs/testing/review-03-*.png`. Dashboard 375px/1440px geometry checks pass; catalogue and order detail captures contain completed content.
- Catalogue audit: `docs/testing/synthetic-catalogue-image-audit.md` records 80/80 products with images, 81 image records, generic deterministic PNG limitations, no settled retrieval failures, and a proposed 68/80 category correction manifest. No persistent data was modified.
- Verification: `npm run typecheck`, `npm run build`, and authenticated Playwright pass. No backend code changed, so no backend tests were required for this finishing batch. Execution remains LOCAL_ONLY; no hosted DB, Render deploy, migration, reseed, or `main` push.

## Final synthetic catalogue correction response (2026-12-06)
- Scope: authorized local-only correction of the existing synthetic Rupkotha catalogue; no hosted database, Render deployment or `main` merge.
- Before/after: 80 scoped products; category mismatches verified as 72 → 0 (the previous 68 estimate omitted repeated suffix rows); image records 81 → 81; unique hashes 81 → 81; generated primary media 80 generic 720×480 PNGs → 80 deterministic semantic 960×640 WebP illustrations.
- Preservation: the extra user-uploaded Aloe Vera WebP retained hash `8cd6dc5b…db8a82`; product IDs/SKUs/names/prices/costs, 120 variants, 400 customers, 2,000 orders, 3,999 items, 7,350 status events, 160 stock units, 3,760 movements, 250 expenses and BDT 2,275,875.00 expense total are unchanged. No historical snapshots or financial rows were rewritten.
- Implementation: `correct_synthetic_catalogue` is dry-run by default, requires exact local DB/store identity plus `--apply --confirm-local`, is idempotent, rejects unexpected provenance, and writes private ignored rollback manifests. Shared family mappings/rendering are reused by future seed image population and corrected seed categories.
- Evidence: focused Django catalogue/media suite 9/9; pre-apply dry-run 72 category / 80 media changes; post-apply dry-run 0/0; authenticated Playwright 11-route PASS with decoded catalogue/detail media, 375/1440 checks, August metrics and no unexpected responses or console errors. Sanitized screenshots refreshed under `docs/testing/review-03-products-1440.png` and `review-03-product-detail-1440.png`.
- Verdict: `VERIFIED_LOCAL`; imagery is intentionally synthetic representative illustration (not licensed product photography), and hosted data remains untouched.

## Owner acceptance intelligence completion (2026-12-06)
- OA-01–OA-06 implemented on the authorized non-deploying branch without reopening accepted reviews or mutating persistent Rupkotha data.
- Product reactivation, independent seller-avatar presentation, annual/monthly dashboard view, deterministic advisor prompts, searchable segmentation, and forecast history/evaluation presentation are complete.
- Evidence: `manage.py check` PASS; focused Django 79/79 OK; frontend typecheck/build PASS; `git diff --check` PASS. Existing accepted authenticated browser evidence remains the source for end-to-end UI/data reconciliation; no review token was available for a second browser run in this session.
- Limitations: dashboard annual data remains bounded by the returned daily evidence; advisor remains provider-disabled and seller-review-only; forecast remains fail-closed when trusted coverage is unavailable; production ML restrictions are unchanged.

## OA-FIX-01–OA-FIX-05 targeted local completion (2026-12-06)

- OA-FIX-01/OA-FIX-02: the local process enables `FORECAST_BASELINE_API_ENABLED=true` while production defaults remain disabled. Protected provenance is bound to the exact local seeded product UUID manifest and verified history window. `RUP-SYN-P-037` (Kitchen Accessories 2) at `2026-08-23` returned `available`, complete coverage and seven computed values; `2026-08-31` returned `unavailable` with `outside_verified_history_window`.
- OA-FIX-03: forecast responses now expose observed daily history and selected evaluation metrics; the UI provides product/SKU search, 30/60/90-day history ranges, a combined observed/forecast chart, summary totals, horizon, accessible table and diagnostic disclosure.
- OA-FIX-04: segmentation uses Asia/Dhaka input converted to UTC, cancels stale calculations, keeps pagination outside labels, and retains selected-customer context. Ayesha Rahman at `2026-08-23T06:00:00Z` returned `INACTIVE`, four purchases, 233-day recency and BDT 9,181.66 trailing spend.
- OA-FIX-05: focused in-process authenticated API checks passed. A new authenticated Playwright owner run was not claimed because no owner-controlled review token was present; no persistent records were modified.

Verdict: `VERIFIED_LOCAL_WITH_OWNER_BROWSER_BLOCKER`; production ML restrictions and the LOCAL_ONLY boundary remain unchanged.

## Owner feedback OA-07–OA-10 — local implementation evidence (2026-12-06)

The requested navigation, pagination and filtered-financial-summary corrections are implemented on the authorized non-deploying branch. Shared accessible Pagination is wired to Products, Customers, Orders, Inventory/movement history, Expenses and Notifications. Detail routes use an allow-listed `return_to` query and canonical fallbacks. Expense aggregation runs before pagination with Decimal-string BDT precision; inventory state counts are server-derived after authorized filters.

Independent local reconciliation matched the API: all expenses 250 / BDT 2,275,875.00 / average BDT 9,103.50; filtered `Office supplies` 21 / BDT 188,589.00 / average BDT 8,980.43, while page size 1 still returned the complete filtered summary. Focused Django tests passed 34/34; frontend typecheck/build passed. No hosted database, Render deployment, migration, reseed, persistent Rupkotha mutation or `main` push occurred. Authenticated browser verification of the new controls remains owner-token dependent and is not claimed.
## Complete demand intelligence, advisor and smart search — local response (2026-12-06)
- Forecast overview evaluates the complete authorized catalogue server-side with exact synthetic UUID manifest, contiguous delivery evidence and product-history presence checks. Lookalike or missing-history products remain unavailable.
- Local authenticated API evidence for `2026-08-23`: 80 products, 70 available/eligible, 27 nonzero, 43 genuine zero, 10 unavailable, 30 stock-attention. `RUP-SYN-P-037` remains individually available with complete coverage.
- Forecast UI exposes catalogue planning, historical-demo/current context, pagination, stock, coverage and seller-facing reasons. Advisor presets/guided questions and shared cancellable autocomplete improve usability without provider calls or autonomous actions.
- Focused Django 40/40, frontend typecheck/build and diff checks pass. Browser owner verification is not claimed without credentials. LOCAL_ONLY, ML qualification and store isolation remain unchanged.

### Smart-search follow-up coverage
- Orders and Inventory now use the shared autocomplete for list search.
- Expense API search supports description/category/vendor/receipt matching with store isolation; focused tests pass.
- Owner-authenticated browser evidence remains unavailable without review credentials.

## Premium sidebar, store identity and account navigation (2026-12-06)
- Implemented locally without reopening prior analytics/ML work. Store identity is now prominent and actionable below the immutable SellerOS platform mark; profile and notification controls remain live and store-scoped.
- Frontend typecheck/build pass. Browser evidence is not claimed: this environment has neither review credentials nor an installed Playwright browser binary.

## Store-centric topbar and independent personal profile (2026-12-06)
- Status: IMPLEMENTED_UNVERIFIED; execution remains LOCAL_ONLY on `codex/sup-01-04-local-only`.
- AppLayout topbar now uses the persisted store logo/name and `My store` label instead of personal account identity. The existing notification bell/count and authenticated sign-out remain intact, and the menu exposes store profile, settings and notification preferences.
- Store settings are split into accessible Store profile and Personal profile tabs. Existing independent store logo and personal avatar upload/replacement/removal flows were preserved.
- `npm run typecheck --prefix frontend`, `npm run build --prefix frontend` and `git diff --check` passed. Browser evidence is not claimed because owner review credentials and a local Playwright browser executable are unavailable. No backend/database/hosted changes were made.

## Final store-centric navigation and settings design (2026-12-06)
- Status: IMPLEMENTED_UNVERIFIED; LOCAL_ONLY on `codex/sup-01-04-local-only`.
- Final shell correction removes all store/personal identity UI from the sidebar and leaves only SellerOS branding plus Workspace and Intelligence routes. Settings and notifications are reachable from the top-right dropdown/bell.
- The store dropdown now includes Store profile and Personal profile in addition to Settings, Notification preferences and Sign out. Existing authenticated image APIs and independent identity synchronization are unchanged.
- Focused frontend typecheck/build and diff checks pass. Browser evidence remains unclaimed because owner credentials and a local Playwright browser executable are unavailable. No backend/database/hosted changes were made.

## Final navigation placement correction (2026-12-06)
- Status: IMPLEMENTED_UNVERIFIED; LOCAL_ONLY on `codex/sup-01-04-local-only`.
- MANAGE is intentionally visible again in the sidebar with Store Settings and Notifications. The sidebar still contains no store logo/name, store card, personal information or authorization labels.

## Critical inventory loading regression fix (2026-12-06)
- Status: VERIFIED_LOCAL; LOCAL_ONLY on `codex/sup-01-04-local-only`.
- Live diagnosis found stale duplicate Django processes, not a backend source or database defect. The current backend source already emits the required four-field summary; a clean restart restored that contract to the actual HTTP endpoint.
- Frontend now reports network/auth/protocol/server failures clearly, and the duplicated `SellerOS could not load inventory inventory` fallback is gone. The new test verifies summary totals remain complete when only one paginated row is returned.
- Evidence: authenticated local HTTP 200 with 160 units and summary values 160/19/35/0; inventory tests 26/26; related API regressions 33/33; frontend typecheck/build/diff checks pass. No hosted or persistent Rupkotha data changed.

## Fixed sidebar and professional scrolling behaviour (2026-12-06)
- Status: IMPLEMENTED_UNVERIFIED; LOCAL_ONLY on `codex/sup-01-04-local-only`.
- Global shell now keeps the desktop sidebar fixed and full-height, gives navigation its own subtle scroll track, keeps the topbar sticky, and prevents mobile background scrolling while the drawer is open.
- The existing Workspace, Intelligence and Manage routes, active states, store dropdown, notifications and table scroll containers are preserved. Frontend typecheck/build/diff checks pass; multi-viewport browser evidence remains blocked by the known environment limitation.
- Follow-up regression fix explicitly assigns the fixed-sidebar shell's app body to grid column 2; this resolves the owner report that only the sidebar was visible.

## Recent synthetic Rupkotha dataset extension (2026-12-06)
- Scope: authorized local synthetic-history extension only; no hosted database, Render deployment, migration, reseed or `main` push.
- The new command verifies `selleros_dev`, the Rupkotha store and the protected 80-product UUID manifest before writes. It supports dry-run/apply/idempotent reruns and writes only ignored rollback metadata.
- Actual applied extension: 300 orders (279 delivered, 12 cancelled, 9 pending), 585 items, 558 inventory deductions and 29 expenses through the completed 2026-12-05 cutoff. Four bridge days (Aug 28–31) keep the trusted delivery window contiguous. Final stock balances are nonnegative.
- Independent ORM/API reconciliation for Sep 1–Dec 5 matched exactly: 269 delivered orders, 773 units, gross BDT 1,319,612.00, discounts BDT 14,069.60 and net BDT 1,305,542.40. The API correctly keeps profit unavailable for missing historical cost snapshots.
- Trusted `RUP-SYN-P-037` at Dec 5 is available with complete observed history; the catalogue API reports 74 available, 26 nonzero, 48 genuine zero and 6 unavailable forecasts.
- Verification: `manage.py check` PASS; focused Django suite 24/24 PASS; `git diff --check` PASS. Browser evidence remains unclaimed because owner credentials and a local Playwright browser executable are unavailable. See `docs/testing/recent-dataset-extension-report.md`.

## Final dashboard, sticky header and financial data integrity corrections (2026-12-06)
- Local review found no safe cost reconstruction for the 36 affected recent synthetic delivered orders: the four source catalogue products intentionally have `unit_cost=NULL` in trusted seed evidence. All affected order/item IDs are enumerated in `docs/testing/final-dashboard-financial-integrity-report.md`.
- The extension generator now fails safe for future delivered records by skipping costless products. Existing history remains preserved and profit remains unavailable rather than fabricated.
- Dashboard/Profit/Advisor completeness counts and messages are aligned; annual chart partial-month labels and order-status cohort disclosures are data-backed. The shell topbar is sticky while the fixed sidebar remains intact.
- Evidence: 1,074 delivered orders; 3,927 units; BDT 6,512,226.28 net sales; BDT 103,395.00 delivery costs; 36 affected orders/items; API/DB differences zero. Focused Django 19/19, frontend typecheck/build and diff checks pass. Browser verification remains owner-credential dependent.

## Searchable order creation dropdowns and stock-aware product selection (2026-12-06)
Status: IMPLEMENTED_LOCAL (LOCAL_ONLY; owner browser evidence unavailable)
- The new `products/order-options/` API is authenticated and store-scoped, searches the full catalogue with bounded pagination, orders suggestions A–Z, and excludes inactive/out-of-stock products and variants before pagination.
- Order creation uses the shared cancellable Autocomplete for product and customer selection, shows product media/price/SKU/stock, supports variants and line subtotals, and checks repeated stock-unit demand across rows before submission.
- Server-side order creation remains authoritative: serializer eligibility checks plus transaction-bound stock locks, aggregate demand validation, inventory ledger deduction and immutable snapshots are unchanged.
- Local evidence: catalogue/order/confirmation tests 21/21, including the order-options API regression; Django check, frontend typecheck/build and `git diff --check` passed. Browser tests require owner credentials and a locally installed Playwright executable; no persistent Rupkotha or hosted data changed.

## Premium Store Settings and Personal Profile Redesign (2026-12-06)
- The Settings workspace now uses one balanced content panel with two functional tabs instead of duplicated profile cards and technical guidance panels. Store Profile contains one logo preview, business fields, read-only regional preferences and compact actions; Personal Profile contains one circular photo, supported account fields, read-only sign-in email and associated-store metadata.
- Save/Reset behavior is dirty-state aware, prevents duplicate submissions, preserves drafts on request failure and restores the last loaded values. Existing owner-scoped APIs and independent platform/store/account identity rules are unchanged.
- Local evidence: frontend typecheck and production build PASS; `git diff --check` PASS. Authenticated localhost read-only verification PASS for `/settings` and `/settings#account`, including loaded store branding, business fields, regional defaults, personal profile, read-only email and associated store. No persistent data was changed. Upload/refresh mutation checks and multi-viewport screenshots remain pending because isolated mutation fixtures and sanitized capture were not available; this is an evidence limitation, not a claimed functional pass.

## Critical Profit Intelligence runtime crash and financial integrity fix (2026-12-06)
Status: VERIFIED_LOCAL (LOCAL_ONLY; browser acceptance evidence unavailable)
- Finding closed: the owner-facing no-reload Django process served an older profit serializer response. Authenticated live inspection showed `completeness` missing `missing_*` counts and `affected_order_ids`; the current process, restarted with `backend\\.venv`, now returns the full contract. The frontend no longer uses an unchecked cast and safely reports incompatible responses.
- Finding closed: complete nested validation covers period, totals, activity, completeness, calculation basis and included records. A shell-preserving route error boundary provides retry and dashboard navigation. Affected order links use readable short labels with UUIDs hidden under technical details.
- Financial reconciliation: ORM and authenticated API matched for all owner-requested periods. Aug 1–31: net BDT 509,935.32, 86 orders, 324 units, estimated profit BDT 207,952.22. Dec 6–Dec 5: net BDT 6,512,226.28, 1,074 orders, 3,927 units, 36 missing product-cost orders/items, profit unavailable. Sep 1–Dec 5: net BDT 1,305,542.40, 269 orders, 773 units, 36 missing product-cost orders/items, profit unavailable.
- Data decision: the 36 affected synthetic orders reference four catalogue products with `unit_cost=NULL`; no trusted original cost evidence exists. Existing rows remain unchanged, and the extension command already excludes costless products from new delivered evidence.
- Tests: Profit 11/11; Profit/Advisor/Analytics 46/46; frontend decoder checks, typecheck/build and Django check PASS. No browser screenshot claim due missing credentials and Playwright executable.

## Shared autocomplete selection and customer segmentation interaction (2026-12-06)
Status: VERIFIED_LOCAL (LOCAL_ONLY)
- Finding closed: the shared selector no longer invokes `onChange` after `onSelect`, eliminating the customer-ID clearing race. Cancellable/versioned requests and outside/Escape/blur/submit dismissal prevent stale suggestion menus from reopening.
- Customer Segmentation now uses one searchable selector with an independent selected record, no redundant native select/load-more/auto-first behavior, and response identity validation before rendering an assignment.
- Evidence: static contract regression PASS, frontend typecheck PASS, and authenticated localhost browser PASS for search → select → calculate (`Sumaiya Khan 010`, `High Value`, 6 purchases, BDT 12,344.00 trailing spend). No persistent records changed. Remaining scope is limited to broader browser matrix coverage outside this focused interaction.

## Final project QA / deployment review (2026-12-06)

Review status: PARTIAL — hosted data and authenticated live acceptance blocked.

The local release gate passed the relevant Django suite (304/304), migration/deployment checks, API contracts, frontend typecheck/build, and corrected dashboard/auth/store/products/inventory smoke coverage. The corrected harnesses wait for completed async states, satisfy strict API fixture contracts, and distinguish intentional protected-route 401/404 responses from unexpected failures. Four older smoke scripts still use stale selectors/fixtures and are recorded as not-tested rather than suppressed.

Render public health is healthy after cold start (health and ready HTTP 200), and unauthenticated protected access correctly returns 401. The public frontend shell and protected signed-out states load. The final brief authorized hosted synchronization and main integration, but the environment contains no Render API key, hosted database/operator credential, or owner-controlled authenticated test session. No hosted database or secret was touched; hosted record counts, authenticated workflows, persistence after redeploy, and production DB/API/UI reconciliation remain unverified.

The current read-only local Rupkotha snapshot is 80 products, 85 images, 120 variants, 400 customers, 2,301 orders, 4,586 items, 8,479 status events, 160 stock units, 4,320 movements, and 279 expenses through 2026-12-06. This supersedes older report counts for this checkpoint only. ML/provider restrictions remain unchanged and fail-closed.

Git handoff completed with a fast-forward push to origin/main. Final revision:
880b599489cee4733f60ba8b32e92a041a20b8dd (functional/test payload
5efaa4889c5adafd6b797c19325889617498bc22). The clean tree and both authorized
remote refs were verified after the push.

## Complete Profit Intelligence data integrity and user experience (2026-12-06)

- Status: VERIFIED_LOCAL; LOCAL_ONLY on `codex/sup-01-04-local-only`.
- The reported 36 delivered missing-cost snapshots are confirmed across the complete local history, not only one reporting period. Four intentionally costless seed products account for them; total null snapshots are 61 (36 delivered, 20 cancelled, 5 pending). No recoverable original evidence was found and no synthetic assumptions were applied.
- The Profit API and UI now provide affected-order/product evidence, expense categories, period presets, seller-facing KPIs, daily/monthly server-derived trends, cost mix, profit bridge, searchable affected-order review and technical disclosures. Unknown costs remain unavailable and are never plotted or reported as zero.
- Reconciled values: Aug 1–31 net BDT 509,935.32 / product cost BDT 207,164.10 / delivery BDT 8,250.00 / expenses BDT 86,569.00 / estimated profit BDT 207,952.22; Sep 1–Dec 5 net BDT 1,305,542.40 / delivery BDT 26,885.00 / expenses BDT 388,546.00 / 36 missing items / profit unavailable; default Dec 7, 2025–Dec 6, 2026 net BDT 6,478,100.22 / delivery BDT 103,060.00 / expenses BDT 1,277,331.00 / 36 missing items / profit unavailable. Empty Jan 1–31, 2020 is an honest zero-activity period.
- Evidence: authenticated localhost Profit Intelligence loaded and rendered default, August, Sep–Dec and empty periods; valid API responses were HTTP 200. Focused Django Profit 11/11, Django check, frontend decoder/typecheck/build and diff checks passed. No hosted DB, Render deployment, migration, reseed or main push.
- Remaining limitation: financial completeness is not achieved for periods containing the 36 delivered unknown-cost items. The four candidate seed-formula costs are documented as unapproved assumptions and require an explicit separate owner decision before any local correction.

## Critical production stabilization and release recovery (2026-12-06)

Review status: **BLOCKED_PENDING_OPERATOR_ACCESS**.

The accepted release was inspected against the stabilization findings. The
Render Blueprint's deterministic baseline flag was the only confirmed source
defect and is now enabled with protected synthetic provenance variables. This
does not weaken the forecast gate: missing or mismatched UUID manifests,
history evidence, or store identity still produce an honest unavailable result;
production ML inference and external providers remain disabled.

Hosted synchronization, backup, authenticated browser acceptance and DB/API/UI
reconciliation were not claimed because the required Render/operator/database
credential and owner session are absent. No hosted data or secret was changed.
The exact access checklist and continuation sequence are in
`docs/testing/production-stabilization-report.md`.

## Final production recovery and release traceability (2026-12-07)

The Render operator dashboard was inspected read-only. `selleros-frontend` and
`selleros-api` are linked to `Idba1/SellerOS` on `main` with `On Commit`
deployment; both currently serve revision `1f320e9`. The persistent
`selleros-db` service is present. Public `/health/` and `/ready/` checks passed
with application and database readiness. The live older revision does not yet
serve the new `/version/` or `/version.json` identity endpoints.

The local correction adds validated provider-SHA release identity for the
backend and frontend without exposing secrets, origins, UUIDs or records.
Focused Django core tests (35/35), frontend typecheck, production build and
diff checks passed. No hosted row, backup, migration, seed, media object,
secret or deployment hook was changed. Hosted synchronization and authenticated
acceptance remain blocked until protected database/operator access, the exact
Rupkotha identity manifest and an owner-authenticated test session are supplied.
See `docs/testing/production-recovery-release-report.md`.

## Final production recovery deployment evidence (2026-12-07)

Review status: PARTIAL — release parity verified; authenticated hosted
acceptance remains blocked.

The owner-authorized API and frontend deployments both completed successfully
from `eb418b5645757d946a59c76dfa56b66d060be166` (API
`dep-dcar8au8bjmc73b57l0g`, frontend `dep-dcarb8vlk1mc73ba5jqg`). `/version/`
and `/version.json` returned the same SHA, `/health/` and `/ready/` were healthy,
and the public frontend shell rendered its expected signed-out state. Render
startup logs recorded migrations plus the existing synthetic seed path with
81 products, 120 variants, 401 customers, 2,000 orders, 4,000 items, 250
expenses, 3,760 movements and 6 notifications.

Those seed totals are deployment-log evidence, not independent hosted
PostgreSQL reconciliation or proof of the requested account/store mapping.
Owner login, cross-store checks, media persistence, authenticated feature
walkthroughs and DB/API/UI reconciliation remain unverified until the protected
database/operator session and owner-authenticated browser session are available.
No credentials were guessed or exposed, and ML/provider restrictions remain
unchanged.

## Final functional enhancement, regression testing and production release (2026-12-09)

Review status: **VERIFIED_LOCAL — hosted release blocked**.

The final local batch adds dedicated product/order creation pages, detailed
customer purchase history, authenticated customer-facing invoice preview/PDF,
server-derived delivery-charge totals, and an audited pre-shipment correction
workflow that reconciles stock by net quantity difference. The isolated
reference order reconciles independently at BDT 2,900.00 merchandise subtotal,
BDT 2,800.00 net merchandise and BDT 2,880.00 customer payable; seller delivery
cost remains a separate internal value. Existing Rupkotha rows and ML/provider
restrictions remain unchanged.

Evidence: Django inventory/orders/customers **74/74**, dedicated workflow **2/2**,
frontend API contract **7/7**, Django check, migration check, frontend
typecheck/build and diff check all pass. Authenticated localhost Playwright passed
the core dashboard, analytics, catalogue, detail, operations, settings,
notifications and forecast routes with August API/UI KPI reconciliation, chart
interactions, explicit empty-period unknown coverage, and 375px/1440px geometry
checks. The run found and the implementation fixed a duplicate monthly axis key
warning; the rerun recorded no page errors or unexpected HTTP responses. Evidence
screenshots were refreshed and sanitized under `docs/testing/review-03-*.png`.
The old shell smoke test remains uncounted because it targets a retired fixture;
fixture-gated cross-store and temporary mutation branches were not run without
isolated credentials. Hosted phase-2 synchronization and production acceptance
remain blocked by missing owner/operator access. Full evidence is in
`docs/testing/final-functional-enhancement-and-release-report.md`.

## Invoice PDF download regression (2026-12-09)

Review status: **VERIFIED_LOCAL**.

The invoice download failure was reproduced against localhost as HTTP 406: the
shared binary client sent `Accept: image/*`, which is incompatible with the PDF
renderer. The client now defaults binary requests to `*/*` with an optional
override, and the invoice PDF view explicitly supports `application/pdf` while
preserving authenticated store scoping.

Focused invoice tests **2/2**, frontend API contracts **8/8**, typecheck/build and
diff checks pass. An authenticated browser download returned
`INV-0064C650DD2A.pdf` with HTTP 200, 997 bytes and no console/page errors. No
business data, hosted database or deployment configuration changed.

## Estimated profit completeness correction (2026-12-09)

Review status: **VERIFIED_LOCAL**.

The owner screenshot showed the expected incomplete-profit disclosure from four
deliberately incomplete synthetic products. Read-only inspection identified 4
null catalogue costs, 61 null synthetic order-item cost snapshots and 36
affected delivered orders across Phone Cover 4 (`RUP-SYN-P-075`), Kitchen
Accessories 4 (`RUP-SYN-P-077`), Eid Gift Box 4 (`RUP-SYN-P-079`) and Desk
Organizer 4 (`RUP-SYN-P-080`).

The owner-requested local repair used the reviewed seed formula and the exact
`selleros_dev`/Rupkotha target. It changed only those four null product costs
and 61 null `RUP-SYN-ORD-` snapshots; known costs, prices, orders, inventory
and non-synthetic rows were preserved. The idempotent command's post-apply
dry-run reports zero remaining missing costs, and future synthetic seeds no
longer omit these costs. A private rollback manifest is ignored by Git.

ORM and authenticated localhost UI values now reconcile for the default
2025-12-10 through 2026-12-09 period: product costs BDT 2,598,766.82,
delivery costs BDT 102,175.00, operating expenses BDT 1,260,116.00 and
estimated operational profit BDT 2,474,599.40 (38.45% margin), with complete
evidence and zero missing orders/items. Profit tests **11/11**, typecheck/build
and diff checks pass; no hosted data or deployment configuration changed.

## Business-standard invoice PDF format (2026-12-09)

Review status: **VERIFIED_LOCAL**.

The invoice PDF was upgraded from a plain text stream to a professional A4
layout with branded header, invoice metadata, seller/customer blocks, an
alternating-row item table, clear totals and amount due, payment status,
customer-facing disclosure and repeated headers for long documents. Existing
data semantics and authenticated store-scoped delivery remain unchanged.

The focused invoice workflow **2/2** passes, including format markers. A local
rendered preview is A4 (595x842 points), a 60-line stress fixture renders to
five pages, and an authenticated localhost browser download returned a 4,129
byte PDF with no console or HTTP errors.

## Full local release verification and hosted deployment gate (2026-12-09)

Review status: **VERIFIED_LOCAL — HOSTED_SYNC_BLOCKED**.

Authenticated local browser evidence passed Dashboard, Analytics, Products and
media details, Orders and order details, Customers, Inventory, Expenses,
Settings, Notifications and Forecast at 375px and 1440px. August values matched
the API (BDT 509,935.32 delivered net sales, 86 delivered orders, 324 units and
BDT 207,952.22 estimated profit), and the latest-60-day unknown-coverage state
remained honest. No unexpected page errors or HTTP responses were recorded.

The business suite passed 309/309 and the separate ML research smoke passed
1/1 in `.venv-ml`; the undifferentiated 427-test discovery has one expected
environment error because pandas is not in the application venv. Frontend API
contracts 8/8, typecheck, production build and diff checks passed.

The local `selleros_dev` Rupkotha snapshot contained 81 products, 86 images,
120 variants, 400 customers, 2,302 orders, 4,587 items, 8,483 status events,
161 stock units, 4,323 movements, 279 expenses and 12 notification events.
The Render dashboard reached its login page but no operator session, API key or
hosted PostgreSQL credential was available. Verified commit `e332753` was pushed
to `origin/main`, but the public API/frontend release identities continued
serving the prior `eb418b...` revision during bounded polling; rollout completion
is therefore not claimed. No hosted DB upload, backup, migration or seed was
performed.

## Final full-stack deployment and hosted synthetic seed (2026-12-09)

Review status: **DEPLOYED — HOSTED AUTHENTICATED ACCEPTANCE PENDING**.

The authorized `main` release `b659fef402367895507b3e1e995f146347c32c43` is live on both public services. Render deployment IDs are API `dep-dcc6nv6q1p3s738imam0`, frontend `dep-dcc6o86tlv9c73br6p90`, and environment-cleanup redeploy `dep-dcc6q86tlv9c73brdhk0`. Release identity, frontend shell, health and readiness checks all passed.

The protected hosted start command ran migrations and the guarded Rupkotha seed. Provider logs report 82 products, 120 variants, 401 customers, 2,000 orders, 4,008 items, 250 expenses, 3,760 movements and 6 notifications. The temporary hosted-seed switch was returned to `false` and a clean redeploy completed without repeating the seed. These are provider-log counts, not a direct SQL export; no local DB dump was uploaded.

Local full-feature QA remains independently verified. Hosted authenticated workflow, store-isolation and numerical DB/API/UI reconciliation remain unverified because the private SellerOS demo password/owner session was not available. This limitation is explicit and no credentials were guessed.

Final main-parity redeploys from `76329b1128b09e1c3b37b69a24e4eee695e8fa67`
completed as API `dep-dcc6spek1f9s73bqacj0` and frontend
`dep-dcc6su6tlv9c73brl9fg`; both release identity endpoints now match.

## Responsive application shell correction (2026-12-09)

Review status: **VERIFIED_AND_DEPLOYED**.

The owner screenshot exposed a cascade regression: the premium desktop shell
declared its two-column grid after the mobile drawer rules. The fix restores a
single full-width mobile flow at `max-width: 640px`; the existing fixed drawer,
scrim, close control and scroll lock remain intact. Local Playwright geometry
and interaction checks passed at 320, 375, 768, 1280, 1440 and 1920px with no
horizontal overflow. Typecheck, production build and diff check passed.

The legacy product/shell smoke scripts still contain stale selectors and were
not counted as responsive evidence. No business data or backend behavior was
changed. Commit `89cd3659d1fd9ec151c690e0055a031fc12b3543` is live on the
authorized Render services (`dep-dcc73s7avr4c738ai4hg` API and
`dep-dcc745m7bikc73e9idt0` frontend); cache-bypassed release identity checks,
health and readiness all pass.

## Full-stack QA correction and release handoff (2026-12-09)

Review status: **LOCAL QA VERIFIED — HOSTED DB SYNC UNVERIFIED**.

The current full browser smoke set found and corrected one genuine Forecast
presentation defect: duplicate React keys in the combined diagnostics list.
The fix uses reason-plus-index keys and does not alter forecast eligibility,
provenance or ML policy.

`manage.py check`, migration plan, Django business suite **309/309**, ML
research smoke **1/1**, frontend API contracts **8/8**, typecheck, production
build and diff checks pass. Current browser smoke is **10/10 PASS** across auth,
Dashboard, Customers, Expenses, Forecast, Inventory, Orders, Products, the
application shell and Store Profile, including responsive and browser-history
checks. Expected authorization responses are filtered explicitly; unexpected
console errors are not suppressed.

Read-only local verification selected `selleros_dev` / Rupkotha
(`174435ed-28a8-4a96-ae4b-a049e21d5875`) and observed 82 products, 87 images,
120 variants, 401 customers, 2,303 orders, 4,588 items, 8,487 status events,
162 stock units, 4,326 movements, 280 expenses and 16 notifications. No rows
were changed. Public Render health/readiness passed, but no protected hosted
operator/database credential or owner session was available; database upload
and hosted authenticated reconciliation are therefore not claimed.

Evidence: `docs/testing/full-stack-release-qa-2026-12-09.md`.

## Final main deployment and guarded hosted synchronization (2026-12-09)

Review status: **DEPLOYED — HOSTED AUTHENTICATED ACCEPTANCE PENDING**.

Release `7522adaf8c4d847ec884256a950355aded72ff28` is live on both public
services. API `/health/` and `/ready/` are 200 and the frontend/API release
identity endpoints match. The authorized guarded seed deployment
`dep-dcc82bifngtc73dr4eg0` logged 82 products, 120 variants, 401 customers,
2,000 orders, 4,008 items, 250 expenses, 3,760 movements and 6 notifications
for Rupkotha. No raw PostgreSQL dump was uploaded.

The temporary `SELLEROS_RUN_HOSTED_SEED` switch is now `false`. Final cleanup
deployment `dep-dcc85s6tlv9c73bvv430` completed with migrations and Gunicorn
startup but no seed output. A prior masked-value cleanup attempt repeated the
idempotent seed (`dep-dcc83tnlk1mc73906d20`); no out-of-scope store or destructive
operation was involved. Direct hosted SQL and authenticated owner UI
reconciliation remain unverified because the private session/database console
was unavailable.
