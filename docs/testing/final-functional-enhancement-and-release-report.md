# SellerOS final functional enhancement and release report

Date: 2026-12-09 (Asia/Dhaka)  
Execution mode: LOCAL_ONLY for implementation and verification

## Release status

**PARTIAL — VERIFIED_LOCAL, hosted release blocked.**

The final functional enhancement batch is implemented locally. The hosted phase-2
database synchronization and authenticated production acceptance were not claimed:
no protected Render operator/database credential or owner-authenticated browser
session is available in this environment. No hosted rows, secrets, migrations,
or deployment hooks were changed during this batch.

## Completed scope

- **FIN-01 / FIN-02:** Dedicated `/products/new` and `/orders/new` routes reuse the
  validated forms, preserve authenticated media and stock-aware selection, and
  navigate to the server-confirmed detail record after creation.
- **FIN-03:** Customer detail now exposes snapshot-derived purchased products and
  related eligible order history through a store-scoped details endpoint.
- **FIN-04 / FIN-05:** Store-scoped invoice JSON, preview, authenticated PDF
  download and print actions use stable invoice numbers and customer-facing
  snapshots only. Seller costs and internal notes are excluded.
- **FIN-06:** Customer delivery charge is distinct from seller delivery cost. The
  server derives merchandise subtotal, discount, net merchandise and customer
  payable using Decimal values and immutable selling-price snapshots.
- **FIN-07:** Confirmed/processing pre-shipment quantity and financial corrections
  use row locks, net stock movements and an immutable correction audit record.
  Shipment/delivery/return/refund lifecycle restrictions remain unchanged.
- **FIN-08:** Existing request-state/stale-response protection and routed page
  refresh behavior remain in place; no forced polling or browser reload was added.
- **Verification correction:** the dashboard trend axis now de-duplicates repeated
  single-period labels, eliminating the React duplicate-key warning observed by
  the authenticated browser run.
- **Invoice PDF correction:** binary requests now negotiate PDF responses without
  sending an image-only `Accept` header; the PDF endpoint also explicitly accepts
  `application/pdf` content negotiation while remaining authenticated and
  store-scoped.
- **Profit completeness correction:** the four reviewed synthetic products with
  intentionally omitted costs were repaired locally from the deterministic seed
  formula. Their 61 null `RUP-SYN-ORD-` item snapshots were filled without
  rewriting prices, orders or known costs; future seeds now assign all costs.

## Local data safety

The local `selleros_dev` Rupkotha store was inspected read-only before and after
the work. Current counts are unchanged: 80 products, 85 images, 120 variants,
400 customers, 2,301 orders, 4,586 order items, 8,479 status events, 160 stock
units, 4,320 inventory movements and 279 expenses. Order dates currently span
2025-01-01 through 2026-12-06 UTC. The only local schema changes are the nullable
customer-delivery-charge field and the new correction-audit table; no existing
business rows were reseeded or rewritten.

## Independent financial verification

The isolated reference order used Product A (BDT 1,200 × 2) and Product B
(BDT 500 × 1), discount BDT 100, customer delivery charge BDT 80 and seller
delivery cost BDT 60. Independent expected values are:

| Value | Expected | Verified |
| --- | ---: | ---: |
| Merchandise subtotal | BDT 2,900.00 | BDT 2,900.00 |
| Net merchandise | BDT 2,800.00 | BDT 2,800.00 |
| Customer payable | BDT 2,880.00 | BDT 2,880.00 |
| Seller delivery cost | BDT 60.00 | retained separately; not exposed in invoice |

The focused Django test also verified exactly-once stock deduction (A: 5→3,
B: 5→4), invoice line totals summing to BDT 2,800.00, valid `%PDF-1.4` output,
and a pre-shipment correction from quantity 2 to 1 restoring one stock unit and
creating one audit record.

The dependency-free PDF writer also produced a valid three-page `%PDF-1.4`
document for a 60-line synthetic stress fixture, with page objects and repeated
layout generation; no temporary file or private media was retained.

## Tests actually executed

- `backend\\.venv\\Scripts\\python.exe manage.py check` — PASS.
- `backend\\.venv\\Scripts\\python.exe manage.py makemigrations --check --dry-run` — PASS.
- `backend\\.venv\\Scripts\\python.exe manage.py test apps.inventory apps.orders apps.customers --keepdb` — **74/74 PASS** (including the 48 orders/customers tests).
- `backend\\.venv\\Scripts\\python.exe manage.py test apps.orders.tests.test_final_order_workflows --keepdb` — **2/2 PASS**.
- `node frontend/tests/run-api-tests.cjs` — **8/8 PASS**.
- `backend\\.venv\\Scripts\\python.exe manage.py test apps.profit --keepdb` — **11/11 PASS**.
- `backend\\.venv\\Scripts\\python.exe manage.py repair_rupkotha_profit_costs --dry-run` — PASS before repair (4 catalogue costs, 61 snapshots); post-apply dry-run PASS with 0/0 remaining.
- `npm run typecheck --prefix frontend` — PASS.
- `npm run build --prefix frontend` — PASS (Vite emitted only the existing large-chunk warning).
- `git diff --check` — PASS (only Git's LF→CRLF conversion warnings).
- Running local services returned frontend HTTP 200 and backend `/health/` HTTP
  200 `{"status":"ok"}`.
- `node frontend/tests/review-authenticated.cjs` — **PASS** with a protected
  temporary local token: authenticated dashboard, analytics, products, product
  detail, orders, customers, inventory, expenses, settings, notifications and
  forecast all rendered completed content; August 2026 KPI labels matched the
  API payload; daily/weekly controls and keyboard tooltip worked; the explicit
  2030 empty window disclosed unknown historical coverage; 375px and 1440px
  chart controls/donut geometry and horizontal-overflow checks passed; no page
  errors or unexpected HTTP responses were recorded. The token was deleted in
  the command's `finally` block and was never written to source or evidence.
- Authenticated browser invoice check — **PASS**: an order invoice rendered, the
  PDF download returned HTTP 200 `application/pdf`, produced
  `INV-0892FDA9503C.pdf` (4,129 bytes), and recorded no page or console errors.
- The focused invoice workflow test now covers both the default request and an
  explicit `Accept: application/pdf` request; frontend binary-client coverage
  passes with authenticated headers preserved.
- Invoice presentation verification — **PASS**: the generated PDF rendered as
  A4 (595×842 pt) with branded header, seller/customer blocks, structured item
  table, totals/amount-due block, status and footer. A 60-line stress fixture
  rendered successfully across five pages with repeated headers.
- Independent ORM summary and authenticated Profit Intelligence UI now reconcile
  for 2025-12-10 through 2026-12-09: net revenue BDT 6,435,657.22, product costs
  BDT 2,598,766.82, delivery costs BDT 102,175.00, operating expenses BDT
  1,260,116.00, estimated operational profit BDT 2,474,599.40 and margin 38.45%;
  completeness is `complete` with 0 missing orders/items.
- Completed evidence screenshots were refreshed at
  `docs/testing/review-03-dashboard-375.png`,
  `docs/testing/review-03-dashboard-1440.png`,
  `docs/testing/review-03-analytics-1440.png`,
  `docs/testing/review-03-products-1440.png`,
  `docs/testing/review-03-product-detail-1440.png`,
  `docs/testing/review-03-order-detail-1440.png` and
  `docs/testing/review-03-settings-1440.png`; account email values are redacted.

The legacy `shell-smoke.cjs` remains uncounted because it targets a retired
unauthenticated `.profile` fixture. Fixture-gated cross-store and temporary
mutation branches were not run because isolated fixture credentials were not
provided; they remain covered by focused backend tests and are not silently
claimed as browser evidence.

## Hosted release gate

The public Render URLs remain the previously verified services:

- Frontend: https://selleros-frontend.onrender.com/
- Backend: https://selleros-api-kbc3.onrender.com/

The live revision and phase-2 September–December 2026 hosted record counts were
not rechecked or changed here. A protected operator/database session is still
required for backup → dry-run mapping → idempotent synchronization → migration
and deployment → authenticated DB/API/UI reconciliation. Production ML and
external-provider restrictions remain fail-closed.

## Git handoff

Verified commits:

- `f270803` — `feat(orders): add authoritative invoices and audited corrections`
- `e8cf691` — `feat(customers): expose detailed purchase history`
- `5f78d1a` — `feat(frontend): add dedicated creation and invoice workflows`
- `47dd6e0` — `docs(release): record complete regression suite`
- `ac1a67b` — `fix(invoices): restore authenticated PDF downloads`

The verified commits were pushed to `origin/codex/sup-01-04-local-only`.
Local `main` remains ahead of `origin/main`; it was intentionally
not pushed because Render is configured for on-commit deployment and the hosted
release gate still lacks the protected operator/database session and owner
authenticated acceptance. No deployment was triggered.

## Full local release verification and hosted deployment gate (2026-12-09)

The current local release was verified against the authenticated localhost
application. Dashboard, Analytics, Products/product detail, Orders/order detail,
Customers/customer detail, Inventory, Expenses, Settings, Notifications and
Forecast all rendered successfully at 375px and 1440px. August API/UI values
remained 86 delivered orders, 324 units, BDT 509,935.32 delivered net sales and
BDT 207,952.22 estimated profit; latest-60-day coverage remained explicitly
unknown. No unexpected console/page errors or HTTP responses were recorded.

Verification commands and results:

- `manage.py test apps core --keepdb`: **309/309 PASS**.
- `.venv-ml\\Scripts\\python.exe -m unittest ml_research.tests.test_environment_smoke`: **1/1 PASS**.
- `node frontend/tests/run-api-tests.cjs`: **8/8 PASS**.
- `npm run typecheck --prefix frontend`: **PASS**.
- `npm run build --prefix frontend`: **PASS**.
- `git diff --check`: **PASS**.

The full undifferentiated Django discovery reported one `ModuleNotFoundError:
pandas` in `ml_research.tests.test_environment_smoke`; the test passes in the
dedicated `.venv-ml` environment required by the repository policy. This is not
a SellerOS business-runtime failure.

The observed local `selleros_dev` Rupkotha snapshot was 81 products, 86 images,
120 variants, 400 customers, 2,302 orders, 4,587 items, 8,483 status events,
161 stock units, 4,323 movements, 279 expenses and 12 notification events.
These counts are local-only and were not copied or written to Render.

The requested hosted DB upload remains blocked: the Render operator page required
sign-in, while no protected Render API key, operator session or hosted
PostgreSQL connection was available. Verified commit `e332753` was pushed to
`origin/main` as the requested deployment trigger, but both public release
identity endpoints continued serving the prior `eb418b...` revision during
bounded polling; rollout completion is not claimed. No hosted row, backup, seed,
migration, secret or database write was performed.

## Final full-stack deployment and hosted synthetic seed (2026-12-09)

The owner-authorized release was pushed to `origin/main` at
`b659fef402367895507b3e1e995f146347c32c43` and deployed through Render. The
API deployment `dep-dcc6nv6q1p3s738imam0` and frontend deployment
`dep-dcc6o86tlv9c73br6p90` completed. A follow-up environment update deployment
`dep-dcc6q86tlv9c73brdhk0` reset the temporary `SELLEROS_RUN_HOSTED_SEED` flag
to `false`; its startup ran migrations with no second seed message.

During the first API startup, the protected hosted seed command completed and
Render logs reported: 82 products, 120 variants, 401 customers, 2,000 orders,
4,008 order items, 250 expenses, 3,760 inventory movements and 6
notifications. This is exact provider-log evidence from the guarded
`--hosted-demo --confirm-rupkotha` path, not a claim of direct SQL access or a
local database dump upload.

Final public checks passed: frontend `/` HTTP 200; frontend `/version.json` and
API `/version/` both identify `b659fef402367895507b3e1e995f146347c32c43`;
API `/health/` HTTP 200; and `/ready/` HTTP 200 with `app=ok` and
`database=ok`. Local authenticated feature QA remains the source of the full
functional suite evidence. Hosted authenticated feature flows, cross-store
isolation and numerical DB/API/UI reconciliation remain pending a private
SellerOS owner session/password, which was not available to this run.

The final main-parity redeploys from `76329b1128b09e1c3b37b69a24e4eee695e8fa67`
completed as API `dep-dcc6spek1f9s73bqacj0` and frontend
`dep-dcc6su6tlv9c73brl9fg`. The public release identity endpoints now match
that SHA; the commit contains documentation-only changes after the verified
feature release.
