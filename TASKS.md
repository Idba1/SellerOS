# SellerOS — approved-task queue template

## Final Intelligence Feature Corrections — owner acceptance (2026-12-06)
Status: VERIFIED_LOCAL (owner-authenticated browser evidence remains unavailable in this session)
- Forecast: normal local configuration now persists the protected store/product UUID manifest; fail-closed reasons distinguish unconfigured provenance, manifest mismatch and out-of-window coverage. Kitchen Accessories 2 (`RUP-SYN-P-037`) is available at `2026-08-23`; 27 seeded products produce genuine nonzero seven-day totals.
- Advisor: evidence-backed KPI metrics, period deltas, daily chart series, expense categories, product and stock findings, executive summary and expandable methodology diagnostics.
- Simulator: searchable product selection/autofill, baseline comparison, KPI cards, comparison bars and reset, preserving read-only arithmetic.
- Verification: focused backend/API and frontend checks pass; local Django and Vite services are running. Owner-authenticated screenshots remain a credential-dependent follow-up; production/provider restrictions unchanged.

Mode: LOCAL_ONLY. Owner must approve the initial batch with the bootstrap prompt. Do not treat this draft as permission to execute until then. Priority P0 before P1. Reference GitHub main observed at 7fbab8816cef30da948bbe3c4d6c241ac6721e2f (2026-12-05); reconfirm HEAD locally. Existing implementations should be verified, not recreated.

## SUP-01 — Independent analytics reconciliation (P0)
Status: IMPLEMENTED_UNVERIFIED
- Read only affected analytics/dashboard/profit APIs, frontend filters, chart transformations and existing report. Verify local DB identity and authorized synthetic store via local config.
- Test actual authenticated browser and API for default latest 60 completed store-local calendar days and custom/short/zero-sales ranges. Inspect UTC API boundary conversion against Asia/Dhaka contract; UTC transport itself is not a defect. Test filter race, range validity, chart buckets and period comparisons.
- Independently reconcile eligible delivery-event counts, delivered units, net sales before reversals, costs, expenses, estimated profit/margin and relevant product/inventory metrics against API and UI. Unknown coverage/costs or unresolved reversal policy must remain explicit. Current stock is not period stock. Preserve definitions/precision; fix only evidenced defects.
- Acceptance: report expected/API/UI values, dates, basis, differences and statuses; tests and UI evidence. No invented time series. Commit if changed: `fix(analytics): reconcile reporting periods and business metrics`.

## SUP-02 — Branding, product media and dedicated routes (P0)
Status: IMPLEMENTED_UNVERIFIED
- Reuse existing platform/store/account identity components, product media and routed details. Verify actual browser upload/replace/remove using isolated test tenant; store logo and account avatar cannot change SellerOS platform mark/favicon or each other. Verify unauthorized access, persistence and authenticated image requests.
- Verify current demo catalogue image coverage (previous report: 80/80 products, 81 images), representative suitability and licensing; fix missing/broken associations only, preserve user images, no full reseed. Use authorized images only.
- Test product/order/customer/inventory/expense detail navigation, direct URL refresh, browser back/forward and delivery timeline; preserve list filters where supported. Major details should be full routed pages, not drawers. Verify scoped retrieval. Fix actual defects only.
- Acceptance: actual browser evidence, image count/failed loads, permission tests, data preservation. Commit as applicable: `fix(frontend): resolve media and detail navigation regressions`.

## SUP-03 — Dashboard visual finishing (P1)
Status: IMPLEMENTED_UNVERIFIED
- Inspect real localhost screenshots at 1440 and 375/390px; use connected Figma if accessible, report if not. Prioritize large revenue trend, compact KPI row, readable financial comparisons and horizontal product rankings, meaningful tooltips and current-stock labels. Reuse chart library/components. No fabricated series, overdecorated chart or inert controls.
- Test interactions and responsive layout, ensure verified SUP-01 numbers remain unchanged. Do not refactor unrelated modules. Commit if changed: `feat(dashboard): refine responsive business analytics visualizations`.

## SUP-04 — Consolidated review handoff (P0, after SUP-01–03)
Status: READY_FOR_REVIEW
- Update `docs/testing/final-ui-analytics-verification.md` with current evidence, failures, defect fixes, test counts, independent reconciliation and remaining restrictions. If browser tooling unavailable, use authorized existing local capability or a minimal approved test dependency; otherwise explicitly mark blocked, not pass.
- Run affected regression checks, verify no unintended DB changes and no deploy, commit meaningful changes and push only to verified non-deploying authorized ref. Record source and tested revision, commit/push status and next review action in PROGRESS.md. Commit if changed: `test(project): verify local UI and analytics workflows`.

## Next task template
### SUP-XX — Title (P0/P1)
Status: PENDING
Owner authorization: pending / approved
Problem and evidence:
Scope and non-goals:
Implementation requirements:
Acceptance criteria:
Verification commands and evidence:
Suggested commit subject:

## Owner acceptance intelligence completion (2026-12-06)
Execution: `LOCAL_ONLY` on `codex/sup-01-04-local-only`; no hosted database, Render deployment, reseed or main push.
- OA-01 `VERIFIED_LOCAL`: product detail now supports authenticated reactivation with explicit status and historical-record preservation.
- OA-02 `VERIFIED_LOCAL`: seller avatar is shown independently in profile, account menu and settings; removal dispatches identity refresh without affecting store/platform branding.
- OA-03 `VERIFIED_LOCAL`: dashboard defaults to 365 completed store-local days (12-month overview), groups daily evidence into daily/weekly/monthly chart modes, and preserves unknown comparison coverage wording.
- OA-04 `VERIFIED_LOCAL`: advisor auto-loads deterministic, evidence-backed seller-review prompts with metric evidence, limitations and no autonomous actions/provider calls.
- OA-05 `VERIFIED_LOCAL`: customer segmentation search uses debounced, cancellable server-side `customers/?search=` requests and remains store-scoped/responsive.
- OA-06 `VERIFIED_LOCAL`: forecast supports product/SKU search, server-returned observed history, chronological evaluation evidence, cutoff context and honest unavailable states.
- Verification: frontend typecheck/build pass; focused Django advisor/catalog/forecast suite 79/79 OK; `manage.py check` PASS; `git diff --check` PASS. Authenticated Playwright was not rerun because no review token was present in the environment; existing accepted browser evidence remains unchanged.

## OA-FIX-01–OA-FIX-05 — Forecast activation and segmentation completion (2026-12-06)
Status: IMPLEMENTED_LOCAL; authenticated browser evidence remains owner-controlled.
- OA-FIX-01: local `FORECAST_BASELINE_API_ENABLED=true` is effective only in the local process; protected Rupkotha UUID/product manifest was loaded from local configuration. Kitchen Accessories 2 (`RUP-SYN-P-037`) at `2026-08-23` returned seven computed values and complete coverage.
- OA-FIX-02: availability reasons now distinguish disabled execution, unknown/out-of-window coverage, insufficient demand activity, duplicate/return evidence and provenance; technical codes are expandable. Verified-period action no longer substitutes the first observation.
- OA-FIX-03: forecast UI now shows 30/60/90-day observed ranges, combined historical/forecast chart, seven-day totals/average, date horizon, accessible table and selected-method evaluation metrics.
- OA-FIX-04: segmentation uses store-local Asia/Dhaka input converted to UTC, stale requests are cancelled, result invalidation is explicit, pagination is outside labels, and selected-customer context is visible.
- OA-FIX-05: in-process API scenarios were verified; authenticated Playwright owner scenarios remain blocked because no owner token was available. No persistent records were changed.

## Review 01 correction batch (2026-12-05)
Status: VERIFIED_LOCAL (LOCAL_ONLY; no deployment or hosted database access)
- R01-01 analytics period and customer-growth semantics: implemented; focused dashboard test passes.
- R01-02 dashboard zero-stock precedence: implemented; focused dashboard test passes.
- R01-03 product media gallery invariants: implemented; 5-image, duplicate, primary-switch, demotion, replacement and delete tests pass.
- R01-04 trusted synthetic forecast provenance: implemented; lookalike/out-of-manifest test passes.
- R01-05 dashboard and analytics store-local presentation: implemented; build passes and report updated.
- R01-06 routed product detail/media workflow: implemented; atomic replacement API and routed UI controls added.
- R01-07 identity refresh after branding changes: implemented; identity event wiring added.
- R01-08 list/detail navigation: implemented; catalogue list now uses routed detail links.
- R01-09 honest dashboard empty-history disclosure: implemented; zero-event warning and coverage wording added.
- R01-10 forecast cutoff wording: implemented; Asia/Dhaka completed-date picker and disclosure added.
- R01-11 stale smoke selectors: corrected for current dashboard/forecast UI; pinned Playwright 1.57.0 smoke and authenticated route sweep pass.
- R01-12 repository tests/docs: implemented; focused Django tests 15/15, image Accept-header regression, browser smoke, typecheck/build and reconciliation pass.
- Final evidence: `frontend/tests/review-authenticated.cjs`, `docs/testing/review-01-dashboard-375.png`, `docs/testing/review-01-dashboard-1440.png`, and `docs/testing/final-ui-analytics-verification.md`.
- Remaining boundary: persistent Rupkotha branding/gallery mutation was not used in the browser; store-isolated mutation coverage remains in the isolated Django suite to protect the demonstration dataset.

## Supervisor Review 02 targeted closure (2026-12-05)
Status: VERIFIED_LOCAL (LOCAL_ONLY; authorized branch only)
- R02-01 P0: bind synthetic forecast eligibility to exact server-controlled store/product identities and evidenced observation boundaries; remove personal-email defaults.
- R02-02 P0: invalidate replaced product media safely, preserve authenticated content behavior, and close duplicate/metadata validation gaps.
- R02-03 P0: keep product forms open after partial image failures and provide exact-gallery retry without resubmitting product data.
- R02-04 P1: separate account initials from store identity and guard identity refresh/logout transitions.
- R02-05 P1: finish interactive dashboard aggregation, comparison, tooltip/accessibility, and honest coverage presentation using existing aggregates.
- R02-06 P0: strengthen the existing Playwright review script for authenticated media, analytics, detail IDs, chart controls, isolated mutations, cleanup, and cross-store rejection.
- Verification boundary: no hosted database, Render deployment, migrations, reseed, or `main` push.
- Evidence: focused Django suite 18/18; frontend typecheck/build pass; Playwright authenticated PASS with no 4xx/5xx or console errors, 375/1440 screenshots, decoded product media, August dashboard/analytics reconciliation, chart keyboard/touch interaction, isolated temp-store media/branding mutations, cross-store rejection, and cleanup.
- All R02 findings are verified locally. No persistent Rupkotha rows, hosted database, Render service, or main branch were changed.

## Supervisor Review 03 targeted acceptance closure (2026-12-06)
Status: VERIFIED_LOCAL (LOCAL_ONLY; pushed only to `codex/sup-01-04-local-only`)
- R03-01: Playwright waits for the selected August 2026 API response, completed KPI values, store identity and chart points before capture. It verifies the latest-60-day `coverage_unknown` empty state and captures completed desktop/mobile dashboard, Analytics, catalogue, product detail, order detail and settings evidence with redacted account fields.
- R03-02: Forecast eligibility is bound to a protected store UUID, exact SKU-to-product UUID manifest, exact 2,000 generated order references and all 600 expected store-local delivery dates. Modified/lookalike products and partial windows fail closed to an unavailable forecast.
- R03-03: The browser regression treats only the fixture cross-store 404 as expected, requires isolated fixtures, verifies distinct replacement bytes through authenticated content retrieval, and drives product/branding upload, replacement and removal through UI controls. Temporary fixtures are deleted in the same run.
- Evidence: `docs/testing/review-03-dashboard-375.png`, `review-03-dashboard-1440.png`, `review-03-analytics-1440.png`, `review-03-products-1440.png`, `review-03-product-detail-1440.png`, `review-03-order-detail-1440.png`, `review-03-settings-1440.png`.
- Actual browser values: August 2026 delivered net sales BDT 467,850.32; 76 delivered orders; 296 units; estimated profit BDT 186,051.26. Latest 60-day coverage remains honestly unknown.
- No persistent Rupkotha rows, hosted database, Render deployment, migration, reseed, or `main` push was performed.

## Owner feedback OA-07–OA-10 — Navigation, pagination and filtered financial totals (2026-12-06)
Status: IMPLEMENTED_LOCAL (LOCAL_ONLY; authenticated browser rerun requires owner review credentials)
- OA-07: shared accessible Pagination is now used by products, customers, orders, inventory, movement history, expenses and notifications. It provides authoritative ranges/counts, first/previous/numbered/next/last controls, 10/20/50/100 page sizes where supported, responsive layout, and filter/page-size resets.
- OA-08: routed detail pages use a safe allow-listed `return_to` path and visible back controls. Product, customer and order rows preserve the originating list query when opened through the routed action; direct routes fall back safely to the canonical list.
- OA-09: expense summaries aggregate the complete filtered queryset before pagination and expose Decimal-string BDT totals, averages and matching counts. The UI distinguishes full filtered totals from current-page subtotal and applied filter state.
- OA-10: inventory exposes server-derived matching, low-stock, out-of-stock and no-threshold counts; existing product/customer/order counts remain authoritative API counts and order labels retain filtered-record semantics.
- Verification boundary: no hosted database, Render deployment, migration, reseed or `main` push.

## Final visual finishing and acceptance freeze (2026-12-06)
Status: VERIFIED_LOCAL (LOCAL_ONLY; implementation frozen after this handoff)
- Corrected responsive chart wrapping and donut geometry, dashboard product preview length, desktop stock/report grid alignment, analytics trend/ranking presentation, catalogue width/thumbnail alignment, and routed product-detail media hierarchy.
- Updated Playwright evidence to wait for settled workspace identity, decoded/settled product media, complete detail content, and sanitized account headers.
- Read-only synthetic catalogue audit: 80/80 products have images and 81 image records; 80 are generic deterministic PNG illustrations and one existing Aloe Vera WebP was preserved. Proposed category correction manifest: `docs/testing/synthetic-catalogue-image-audit.md`; no data changed.
- Verification: frontend typecheck/build and authenticated Playwright PASS. No backend code changed; no Django rerun was necessary. No hosted database, Render deployment, migration, reseed, or `main` push.

### Smart-search follow-up coverage
- Orders and Inventory list search fields now use the shared cancellable autocomplete against store-scoped server queries.
- Expense list API accepts a bounded `search` query matching description, category, vendor label or receipt reference; cross-store behavior is covered by focused tests.

## Critical Profit Intelligence runtime crash and financial integrity fix (2026-12-06)
Status: VERIFIED_LOCAL (LOCAL_ONLY; authenticated browser screenshots remain credential/browser dependent)
- Root cause confirmed against the running localhost process: the no-reload Django server was stale and returned only `status`, `profit_available` and `warnings` under `completeness`, while the current serializer contract includes counts and `affected_order_ids`. The strict frontend decoder now rejects that incompatible response into a recoverable error state instead of allowing `affected_order_ids.length` to crash the page.
- Added complete runtime validation for period, totals, activity, completeness, calculation basis and included-record fields; added a route-level error boundary that preserves the shell and offers Retry/Dashboard actions.
- Profit Intelligence now links affected orders using readable short references and keeps full UUIDs inside expandable technical details. Missing values remain `Unavailable`/`null`; no zero or current catalogue costs are substituted.
- Actual local Rupkotha ORM/API reconciliation after restarting with `backend\\.venv`: Aug 1–31, 2026 net BDT 509,935.32, 86 delivered orders, 324 units, product cost BDT 207,164.10, delivery BDT 8,250.00, expenses BDT 86,569.00, estimated profit BDT 207,952.22 (complete); Dec 6, 2025–Dec 5, 2026 net BDT 6,512,226.28, 1,074 orders, 3,927 units, 36 missing product-cost orders/items and profit unavailable; Sep 1–Dec 5, 2026 net BDT 1,305,542.40, 269 orders, 773 units, same 36 missing product-cost orders/items and profit unavailable. ORM and authenticated API values matched exactly.
- The 36 affected synthetic orders are `RUP-SYN-ORD-2027` through `RUP-SYN-ORD-2300` (non-contiguous references) and involve four intentionally costless catalogue products (`RUP-SYN-P-075`, `077`, `079`, `080`). Trusted historical cost evidence was not available, so no records were mutated. The extension command already skips costless products for new delivered evidence.
- Verification: focused `apps.profit` suite 11/11, focused Profit/Advisor/Analytics suite 46/46, frontend contract decoder checks PASS, frontend typecheck/build PASS, `manage.py check` PASS. Browser screenshots were not claimed because owner credentials and a local Playwright executable remain unavailable.

## Recent synthetic Rupkotha dataset extension (2026-12-06)
Status: VERIFIED_LOCAL (LOCAL_ONLY; authorized non-deploying branch)
- Added an idempotent, deterministic `extend_rupkotha_data` command with explicit local database/store verification, dry-run/apply modes and ignored rollback metadata.
- Extended the existing Rupkotha history with 300 orders, 585 items, 558 inventory deductions and 29 expenses through the completed local cutoff 2026-12-05; four bridge days preserve contiguous trusted forecast evidence.
- Updated trusted provenance to use exact configured identities and observed-day coverage through the requested cutoff, and anchored late catalogue timestamps to immutable first delivery evidence.
- Evidence/report: `docs/testing/recent-dataset-extension-report.md`; Django check and focused forecast/analytics/profit tests passed 24/24; independent ORM/API reconciliation matched.
- No hosted database, Render deployment, migration, reseed, `main` push or production ML activation occurred.

## Premium sidebar, store identity and account navigation (2026-12-06)
Status: IMPLEMENTED_UNVERIFIED (LOCAL_ONLY; authenticated browser evidence is environment-blocked)
- Repositioned live store identity directly beneath the fixed SellerOS platform mark with persisted logo/initials fallback and a functional store-management menu.
- Refined grouped navigation, active states, mobile drawer behavior, topbar profile presentation, notification badge and account dropdown while preserving existing routes and independent branding storage.
- Frontend typecheck/build passed. Playwright could not launch in this environment because the required browser executable is unavailable; no credentials or persistent records were used.

## Store-centric topbar and independent personal profile (2026-12-06)
Status: IMPLEMENTED_UNVERIFIED (LOCAL_ONLY; authenticated browser evidence is environment-blocked)
- Topbar identity is now the live store logo/name with a `My store` label; the notification bell/count remains available and the dropdown exposes Store profile, Settings, Notification preferences and Sign out.
- Settings now separates Store profile and Personal profile tabs while preserving the existing store-logo and account-avatar upload, replacement and removal APIs.
- Frontend typecheck/build and `git diff --check` passed. No backend, database, hosted service or production configuration changed. Browser verification remains blocked by missing owner credentials and the unavailable local Playwright browser executable.

## Final store-centric navigation and settings design (2026-12-06)
Status: IMPLEMENTED_UNVERIFIED (LOCAL_ONLY; browser evidence remains environment-blocked)
- Simplified the sidebar to the fixed SellerOS platform mark plus Workspace and Intelligence navigation only; store cards, store identity, authorization labels and bottom profile space are removed.
- Expanded the top-right store dropdown with Store profile, Personal profile, Settings, Notification preferences and Sign out. Store identity remains persisted and account identity remains confined to settings.
- Frontend typecheck/build and `git diff --check` passed. No backend, database, hosted service or production configuration changed.

## Final navigation placement correction (2026-12-06)
Status: IMPLEMENTED_UNVERIFIED (LOCAL_ONLY; browser evidence remains environment-blocked)
- Restored the permanently visible MANAGE group with Store Settings and Notifications, while retaining the identity-free sidebar and store-centric topbar.
- Existing routes, active states, permissions, settings tabs and independent platform/store/personal identities remain unchanged.

## Critical inventory loading regression fix (2026-12-06)
Status: VERIFIED_LOCAL (LOCAL_ONLY; authenticated browser evidence remains environment-blocked)
- Root cause confirmed through live HTTP inspection: multiple stale Django runserver processes were sharing port 8000; the owner-facing response was HTTP 200 with rows but omitted `summary`, so the strict frontend decoder correctly rejected it.
- Restarted the exact local runserver processes and verified the current backend response includes complete store-scoped summary fields. Improved network, authorization, protocol and server error messages, removing the duplicated `inventory inventory` wording.
- Added regression coverage proving summary values describe the complete filtered population across pages and stock-state filters. Focused inventory suite passed 26/26; related Products/Orders/Customers/Expenses API suites passed 33/33; frontend typecheck/build and diff checks passed.

## Fixed sidebar and professional scrolling behaviour (2026-12-06)
Status: IMPLEMENTED_LOCAL; authenticated browser evidence remains environment-blocked.
- Anchored the desktop sidebar to the viewport at 100dvh with a subtle independently scrollable navigation area; the three Workspace, Intelligence and Manage groups remain available.
- Made the topbar sticky within the shell and locked body scrolling while the mobile navigation drawer is open, restoring the prior overflow state on close.
- Frontend typecheck/build and `git diff --check` passed. No page components, APIs, database records, hosted services or business calculations changed.
- Follow-up correction explicitly places the app body in desktop grid column 2 after the sidebar becomes fixed, preventing the content from rendering underneath the sidebar.

## Final dashboard, sticky header and financial data integrity corrections (2026-12-06)
Status: IMPLEMENTED_LOCAL; authenticated browser evidence remains environment-blocked.
- The topbar remains sticky above the fixed sidebar without creating a nested horizontal scroll container; Workspace, Intelligence and Manage navigation remain intact.
- Local 12-month evidence identified 36 recent extension delivered orders and 36 order items with unknown immutable product costs. Seller delivery costs are complete; no current catalogue values or zeroes were substituted.
- Profit, Dashboard and Advisor now expose consistent completeness status/counts. Dashboard and Profit Intelligence provide actionable review links and affected IDs. Annual charts preserve valid 13-month boundary periods, mark partial months, and status charts distinguish current-status and delivery-event cohorts.
- Future extension generation excludes costless products from new delivered synthetic orders; existing unknown history remains unchanged and unavailable honestly.
- Verification: focused Django suite 19/19, frontend typecheck/build, `manage.py check` and `git diff --check` passed. See `docs/testing/final-dashboard-financial-integrity-report.md`.
## Complete demand intelligence, advisor and smart search (2026-12-06)
Status: IMPLEMENTED_LOCAL; owner-authenticated browser evidence remains credential-dependent.
- Added authenticated, store-scoped paginated catalogue forecasting with exact provenance/history checks, stock/image metadata, eligibility reasons, estimates and summary counts.
- Forecast UI separates catalogue planning from product detail; advisor adds 30/90/365-day presets and deterministic guided questions.
- Shared debounced/cancellable keyboard Autocomplete is used by Products, Customers, Segments, Forecast and Simulator.
- Local cutoff 2026-08-23: 80 products, 70 available/eligible, 27 nonzero, 43 genuine zero, 10 unavailable, 30 stock-attention.
- Focused Django forecast/advisor tests 40/40; frontend typecheck/build pass; no persistent records, hosted services or main branch touched.

## Searchable order creation dropdowns and stock-aware product selection (2026-12-06)
Status: IMPLEMENTED_UNVERIFIED (LOCAL_ONLY; authenticated browser evidence remains environment-blocked)
- Added a store-scoped `products/order-options/` endpoint with bounded pagination, case-insensitive product/SKU/variant search, A–Z ordering, positive-stock filtering and active product/variant filtering.
- Order creation now uses cancellable shared Autocomplete controls for products and customers, shows thumbnails, prices, SKU, variant stock and line subtotals, and prevents duplicate rows from exceeding the same stock unit.
- Existing server-side transaction locking, stock-ledger deduction and order snapshot rules remain authoritative; no persistent Rupkotha records were changed.
- Verification: focused catalogue/order/confirmation suite 21/21 (including the new order-options coverage), Django check PASS, frontend typecheck/build PASS and `git diff --check` PASS. Browser workflow evidence remains blocked by unavailable owner credentials/local Playwright executable.

## Premium Store Settings and Personal Profile Redesign (2026-12-06)
Status: IMPLEMENTED_UNVERIFIED (LOCAL_ONLY; read-only authenticated browser evidence recorded)
- Replaced the duplicated Settings presentation with a focused Store Profile and Personal Profile workspace. Store branding, business information and regional preferences now use the available content width without redundant identity cards or developer-oriented guidance panels.
- Added compact dirty-state-aware Save/Reset actions, inline store-name validation, read-only currency/timezone disclosure, and failure-preserving form behavior while reusing the existing store/account APIs and permission boundaries.
- Integrated one prominent store logo and one personal profile image with the existing upload, replacement and removal operations. Platform branding, store identity and personal identity remain independent; successful store-logo changes still dispatch the existing topbar synchronization event.
- Frontend `typecheck`, production build and `git diff --check` passed. Authenticated localhost read-only verification loaded both tabs and the expected store/personal identity boundaries without mutation. Upload/replacement/removal persistence and screenshot evidence remain unclaimed because they require isolated mutation fixtures and sanitized capture; no backend, database, hosted service or production configuration changed.

## Shared autocomplete selection and customer segmentation interaction (2026-12-06)
Status: VERIFIED_LOCAL (LOCAL_ONLY; no persistent records changed)
- Corrected the shared `Autocomplete` contract so selecting a suggestion calls `onSelect` without a second `onChange` that can clear the selected entity. Pending searches are cancellable/versioned, outside pointer, blur, Escape and form-submit dismissal are handled, stable keys are supported, and load errors can surface through the caller.
- Simplified Customer Segmentation to one searchable authorized-customer selector with an independent selected `Customer` object. Removed the redundant native select, load-more control and automatic first-customer selection; calculation requests verify the response customer ID and invalidate stale results when the query/date changes.
- Updated affected Forecast and Simulator selection handlers to preserve their displayed entity labels under the new contract; list autocomplete keys now use stable record IDs where available.
- Focused checks: `node frontend/tests/autocomplete-segmentation-contract.cjs` PASS; `npm run typecheck --prefix frontend` PASS; authenticated localhost browser verified search suggestions, menu dismissal, preserved `Sumaiya Khan 010` selection, enabled calculation, and a returned `High Value` assignment with 6 purchases and BDT 12,344.00 trailing spend. Existing local Django process returned HTTP 200 for the authorized segmentation request.

## Final project QA, production deployment and live acceptance (2026-12-06)
Status: PARTIAL / BLOCKED_HOSTED_DATA (owner-authorized deployment batch)
- Local quality gates and public service health checks completed. The hosted frontend/backend are reachable, but no authorized Render database/operator credential or owner test session is available to inspect, synchronize, or authenticate against the hosted Rupkotha workspace.
- Current local selleros_dev Rupkotha counts are recorded in docs/testing/final-production-qa-report.md; they supersede older count claims without mutating the database.
- Test-only browser harness corrections were made for strict response fixtures, async store setup loading, expected protected-route 401s, and current control labels. The remaining order/customer/expense/forecast smoke scripts still contain stale selectors/fixtures and are explicitly not counted as passes.
- No hosted database write, seed, migration, secret change, or live authenticated workflow is claimed until the missing operator credential/session is supplied.

## Complete Profit Intelligence data integrity and user experience (2026-12-06)
Status: VERIFIED_LOCAL (LOCAL_ONLY; authorized non-deploying branch)
- Investigation: local `selleros_dev` Rupkotha contains four intentionally costless synthetic catalogue products (`RUP-SYN-P-075` Phone Cover 4, `RUP-SYN-P-077` Kitchen Accessories 4, `RUP-SYN-P-079` Eid Gift Box 4, `RUP-SYN-P-080` Desk Organizer 4). They account for 36 missing delivered order-item cost snapshots from 2026-09-05 through 2026-12-05 (18/6/6/6 respectively). Across all history there are 61 null snapshots: 36 delivered, 20 cancelled and 5 pending.
- No trustworthy original cost evidence exists. Candidate seed-formula values (BDT 804.44, 857.56, 995.68 and 1,064.74) were recorded as unapproved assumptions only; no historical costs, prices, orders or database rows were changed. Future extension logic continues to skip costless products for delivered evidence.
- Profit API now exposes affected order/product evidence and expense categories. Profit Intelligence was rebuilt around server-derived period presets, KPI cards, daily/monthly trends, compact missing-cost review, readable affected-order links and expandable methodology details. Unknown profit remains unavailable rather than zero.
- Independent ORM/API/browser reconciliation: Aug 1–31, 2026 net BDT 509,935.32, product cost BDT 207,164.10, delivery BDT 8,250.00, operating expenses BDT 86,569.00, estimated profit BDT 207,952.22, 86 delivered orders and 324 units; Sep 1–Dec 5 net BDT 1,305,542.40, delivery BDT 26,885.00, operating expenses BDT 388,546.00, 269 orders/773 units and 36 missing items, profit unavailable; default Dec 7, 2025–Dec 6, 2026 net BDT 6,478,100.22, delivery BDT 103,060.00, operating expenses BDT 1,277,331.00, 1,070 orders and 3,912 units, profit unavailable. Empty Jan 1–31, 2020 returns zero activity and no trend points.
- Verification: `apps.profit` 11/11; `manage.py check` PASS; frontend contract decoder, typecheck and production build PASS; authenticated localhost Profit Intelligence checks PASS for default, August, Sep–Dec and empty periods; `git diff --check` PASS. No hosted database, Render deployment, migration, reseed or `main` push.

## Critical production stabilization and release recovery (2026-12-06)
Status: BLOCKED_PENDING_OPERATOR_ACCESS
- Inspected the accepted revision and deployment configuration. The Render Blueprint had the approved deterministic forecast baseline disabled; `render.yaml` now sets `FORECAST_BASELINE_API_ENABLED=true` and declares protected store/product provenance variables without embedding UUIDs or secrets.
- Protected forecast eligibility remains fail-closed: numerical output still requires the exact hosted store UUID, complete product UUID manifest and immutable verified history. ML inference, customer prediction and external LLM providers remain disabled.
- No Render API key, hosted database/operator credential, owner password or authenticated browser session is available in this environment. No hosted synchronization, backup, seed, migration, deployment, secret change or authenticated acceptance was attempted.
- Exact required operator access and the safe backup/dry-run/sync/deploy sequence are recorded in `docs/testing/production-stabilization-report.md`.

## Final production recovery and release traceability (2026-12-07)
Status: PARTIAL / BLOCKED_HOSTED_DATA_ACCESS
- Render read-only inspection verified the linked `Idba1/SellerOS` `main` services, `On Commit` deployment mode, persistent `selleros-db`, live revision `1f320e9`, and healthy `/health/` plus `/ready/` responses.
- Added non-sensitive backend `/version/` and frontend `version.json` release identity checks. They fail closed to `unknown` when the provider SHA is absent or malformed and expose no secrets or private record identifiers.
- Local focused verification passed: Django core 35/35, frontend typecheck, frontend production build, and diff check.
- Hosted data synchronization, backup, authenticated owner workflows and post-deploy reconciliation remain pending because no protected hosted PostgreSQL/operator connection, exact Rupkotha manifest or owner test session is available. No hosted state was mutated.
- Evidence: `docs/testing/production-recovery-release-report.md`.

## Final functional enhancement, regression testing and production release (2026-12-09)
Status: VERIFIED_LOCAL (hosted release BLOCKED)
- FIN-01/02 dedicated product and order creation routes, FIN-03 detailed customer purchase history, FIN-04/05 store-scoped invoice preview/PDF, FIN-06 server-authoritative customer delivery calculations, and FIN-07 audited pre-shipment correction are implemented using existing permissions and services.
- Local focused backend tests passed 74/74 (including the isolated two-product reference calculation: BDT 2,900.00 subtotal, BDT 2,800.00 net merchandise, BDT 2,880.00 customer payable), with a dedicated workflow rerun at 2/2. Frontend API contracts 7/7, typecheck, build, Django check, migration check and diff check passed.
- Authenticated localhost Playwright passed across dashboard, analytics, products, product detail, orders, customers, inventory, expenses, settings, notifications and forecast. August KPI labels matched the API, daily/weekly chart interactions worked, the explicit empty period disclosed unknown coverage, 375px/1440px geometry checks passed, and no page errors or unexpected HTTP responses were observed. A duplicate monthly axis key found by this run was fixed and retested.
- Completed evidence screenshots were refreshed and sanitized under `docs/testing/review-03-*.png`. Fixture-gated cross-store and temporary mutation branches were not run without isolated fixture credentials and are not claimed as browser evidence.
- Local Rupkotha data was preserved; only the new nullable charge field and correction-audit table were migrated. Verified commits are on `origin/codex/sup-01-04-local-only`; local `main` was not pushed because Render is on-commit and hosted operator/database access remains unavailable. See `docs/testing/final-functional-enhancement-and-release-report.md`.

## Invoice PDF download regression (2026-12-09)
Status: VERIFIED_LOCAL (hosted release boundary unchanged)
- Root cause: `requestBlob` sent `Accept: image/*` for every binary endpoint, so Django REST Framework rejected the PDF invoice with HTTP 406 before the browser could download it.
- Fix: binary requests now default to `Accept: */*` with an optional caller override; the invoice PDF view explicitly negotiates `application/pdf` while retaining authentication and store scoping.
- Verification: focused invoice workflow **2/2 PASS**, frontend API contract suite **8/8 PASS**, typecheck/build/diff check PASS, and authenticated localhost browser download PASS (`INV-0064C650DD2A.pdf`, HTTP 200, 997 bytes, no console errors). No business records changed.

## Profit completeness correction (2026-12-09)
Status: VERIFIED_LOCAL (hosted release boundary unchanged)
- Confirmed the screenshot's unavailable state was caused by four intentionally incomplete seed products: Phone Cover 4 (`RUP-SYN-P-075`), Kitchen Accessories 4 (`RUP-SYN-P-077`), Eid Gift Box 4 (`RUP-SYN-P-079`) and Desk Organizer 4 (`RUP-SYN-P-080`). Before repair: 4 missing catalogue costs, 61 missing synthetic order-item snapshots, and 36 affected delivered orders.
- Added the idempotent `repair_rupkotha_profit_costs` command. It requires the exact local `selleros_dev`/Rupkotha target and `--confirm-local`, checks reviewed seed prices/names, changes only null costs on the four synthetic products and their `RUP-SYN-ORD-` items, and writes an ignored private rollback manifest. Known costs, prices, orders, inventory and non-synthetic records are not rewritten.
- Applied the authorized local repair: 4 product costs and 61 snapshots. A post-apply dry-run reports zero remaining missing catalogue costs and zero missing snapshots. The seed generator now assigns the deterministic cost formula to every future synthetic product.
- Independent store-local summary for 2025-12-10 through 2026-12-09 now reports complete evidence: net revenue BDT 6,435,657.22, product costs BDT 2,598,766.82, delivery costs BDT 102,175.00, operating expenses BDT 1,260,116.00, estimated operational profit BDT 2,474,599.40 and margin 38.45%; missing orders/items are 0/0. Authenticated localhost UI matched these values with no console or HTTP errors.
- Verification: `manage.py test apps.profit --keepdb` **11/11 PASS**, targeted repair dry-run/apply/idempotence PASS, frontend typecheck/build PASS, and `git diff --check` PASS. No hosted database or deployment was touched.

## Business-standard invoice PDF format (2026-12-09)
Status: VERIFIED_LOCAL (hosted release boundary unchanged)
- Replaced the plain text PDF stream with a dependency-free A4 invoice layout: SellerOS/store header, invoice number/date/status, FROM and BILL TO blocks, structured description/quantity/unit/discount/amount table, totals and amount-due emphasis, payment status, customer-facing disclosure and page footer.
- Preserved the existing immutable invoice payload, customer-facing fields, seller-cost exclusion, authenticated download route and store scoping. Long invoices paginate with repeated headers and continuation labels.
- Verification: focused invoice workflow **2/2 PASS** including format markers (`INVOICE`, `AMOUNT DUE`, BDT total), rendered preview inspected as A4 (595×842 pt), five-page stress fixture rendered successfully, and authenticated localhost browser download returned a 4,129-byte PDF with no console or HTTP errors. Frontend typecheck/build and diff check PASS.

## Full local release verification and hosted deployment gate (2026-12-09)
Status: PARTIAL (local release verified; hosted DB synchronization blocked)
- Authenticated browser regression passed all core business routes and responsive checks at 375px/1440px with August API/UI KPI reconciliation and honest latest-60-day coverage.
- `manage.py test apps core --keepdb` passed **309/309**; the dedicated `.venv-ml` research smoke passed **1/1**. Full discovery's single pandas import error is an environment separation issue, not a runtime feature failure. Frontend API contracts **8/8**, typecheck, production build and diff checks passed.
- Local `selleros_dev` Rupkotha evidence at verification: 81 products, 86 images, 120 variants, 400 customers, 2,302 orders, 4,587 items, 8,483 status events, 161 stock units, 4,323 movements, 279 expenses and 12 notifications.
- Verified code commit `e332753` was pushed to `origin/main`; both public release identity endpoints continued serving the prior `eb418b...` revision during bounded polling, so Render rollout completion is not claimed. Hosted DB upload remains blocked: no protected Render operator/database credential or authenticated Render session was available. No hosted rows, seed, migration, backup or secret was changed.

## Final production recovery deployment verification (2026-12-07)
Status: PARTIAL / BLOCKED_AUTHENTICATED_HOSTED_ACCEPTANCE
- Verified live API and static frontend deployments from commit `eb418b5645757d946a59c76dfa56b66d060be166` (Render deployment IDs `dep-dcar8au8bjmc73b57l0g` and `dep-dcarb8vlk1mc73ba5jqg`).
- Verified matching `/version/` and `/version.json` identities, API health/readiness, and the public signed-out frontend shell.
- Recorded the API startup seed log totals as deployment evidence only: 81 products, 120 variants, 401 customers, 2,000 orders, 4,000 items, 250 expenses, 3,760 movements, 6 notifications.
- Independent hosted database counts, exact Rupkotha ownership, authenticated acceptance, media/hash reconciliation and persistence-after-redeploy remain blocked by missing protected operator/database access and owner session. No unsupported success claim is made.
- Evidence: `docs/testing/production-recovery-release-report.md`.

## Final full-stack deployment and hosted synthetic seed (2026-12-09)
Status: DEPLOYED (hosted authenticated acceptance pending)
- `origin/main` and both Render services now serve commit `b659fef402367895507b3e1e995f146347c32c43`. API deployment `dep-dcc6nv6q1p3s738imam0` and frontend deployment `dep-dcc6o86tlv9c73br6p90` completed; the follow-up environment cleanup deployment `dep-dcc6q86tlv9c73brdhk0` also completed.
- The guarded hosted seed path completed during the API startup and logged 82 products, 120 variants, 401 customers, 2,000 orders, 4,008 items, 250 expenses, 3,760 movements and 6 notifications for the persistent Rupkotha demo. `SELLEROS_RUN_HOSTED_SEED` was then reset to `false`; the cleanup startup ran migrations with no second seed log.
- Public `/`, `/version.json`, `/version/`, `/health/` and `/ready/` checks passed. Local authenticated feature QA remains verified; hosted authenticated feature and DB/API/UI reconciliation are pending a private SellerOS owner session/password and are not claimed.
- Final docs-parity redeploys from `76329b1128b09e1c3b37b69a24e4eee695e8fa67` completed: API `dep-dcc6spek1f9s73bqacj0`, frontend `dep-dcc6su6tlv9c73brl9fg`. Both public services now serve the same SHA.

## Responsive shell regression (2026-12-09)
Status: VERIFIED_AND_DEPLOYED
- Corrected the mobile cascade so the fixed navigation drawer no longer leaves a 264px desktop grid track on 320–640px screens. Main content now uses the complete viewport while the drawer remains independently accessible.
- Focused Playwright viewport probe passed at 320/375/768/1280/1440/1920px with zero horizontal overflow; mobile open/close interaction passed. Frontend typecheck, production build and diff check passed.
- No APIs, database rows, product records or business calculations changed.
- `origin/main` commit `89cd365` is live on Render after API deployment `dep-dcc73s7avr4c738ai4hg` and frontend deployment `dep-dcc745m7bikc73e9idt0`; release identity, health and readiness checks passed.

## Full-stack QA correction and release handoff (2026-12-09)
Status: READY_FOR_REVIEW (local QA complete; hosted DB sync not claimed)
- Corrected the only runtime defect found by the current smoke pass: Forecast diagnostic list items could share React keys when a reason was present in both eligibility and warnings. Stable reason-plus-index keys now prevent reconciliation warnings without changing calculations or eligibility.
- Current checks: Django `check` PASS, migration plan empty, `apps core` **309/309 PASS**, ML research smoke **1/1 PASS**, frontend API contracts **8/8 PASS**, typecheck/build/diff check PASS, and **10/10** current browser smoke scripts PASS across core routes, responsive widths and shell interactions.
- Read-only local Rupkotha snapshot: 82 products, 87 images, 120 variants, 401 customers, 2,303 orders, 4,588 items, 8,487 events, 162 stock units, 4,326 movements, 280 expenses, 16 notifications. No persistent data mutation occurred.
- Render health/readiness and release identity were checked before handoff. Hosted authenticated DB/API/UI reconciliation and database upload remain unverified because no protected operator/database credential or owner session was available; no unsafe sync was attempted.
- Report: `docs/testing/full-stack-release-qa-2026-12-09.md`.

## Final main deployment and guarded hosted synchronization (2026-12-09)
Status: DEPLOYED (hosted authenticated acceptance pending)
- Pushed `7522adaf8c4d847ec884256a950355aded72ff28` to `origin/main`; frontend `/version.json` and API `/version/` match, and API health/readiness are 200 with database readiness.
- Ran the explicitly authorized guarded hosted Rupkotha sync. Provider logs from `dep-dcc82bifngtc73dr4eg0` report 82 products, 120 variants, 401 customers, 2,000 orders, 4,008 items, 250 expenses, 3,760 movements and 6 notifications. This was application-level idempotent seeding, not a raw DB upload.
- Reset `SELLEROS_RUN_HOSTED_SEED` to `false` and completed clean deployment `dep-dcc85s6tlv9c73bvv430`; no seed output appeared in its startup log. Authenticated hosted DB/API/UI reconciliation is not claimed without the private owner session/database console.
