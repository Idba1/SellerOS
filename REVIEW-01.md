# SellerOS — Supervisor review 01

Review date: 2026-12-05. Mode: LOCAL_ONLY. Verdict: CHANGES_REQUESTED / runtime evidence required.
Reviewed remote revision: `7fbab8816cef30da948bbe3c4d6c241ac6721e2f`. Both `main` and `codex/product-media-branding` pointed to this revision when inspected. No root AGENTS.md, TASKS.md, PROGRESS.md or REVIEW.md was present in the inspected remote tree; the latest local supervisor batch may not have been pushed. Preserve newer local work and reconcile this addendum against it. This review is static source inspection, not execution of the local database/browser or a full security audit. No repository or deployment was changed by the supervisor.

## Evidence already available (do not repeat completed work)

- UI report: 80 products, 81 images, 120 variants, 160 stock units, 400 customers, 2,000 orders, 3,999 order items, 250 expenses, 3,760 movements, 6 notifications. These are reported counts, not independently observed DB values. It reports 33 focused tests and build pass; explicitly no latest browser automation or independent numerical reconciliation.
- Product media report: image bytes persist in PostgreSQL; all 80 products had a primary image at population; repeat seed created 0. Assets are illustrative, not verified photos. Do not reseed or overwrite user uploads.
- Intelligence report: deterministic assistant/advisor and synthetic baseline were implemented; retain existing provider and live ML gates. Hosted data is separate from local data.
- App.tsx has five dedicated record-detail routes; AppLayout.tsx has an independent fixed platform mark. Preserve these implementations.

## Findings

| ID | Priority | Evidence and required correction |
|---|---|---|
| R01-01 | P0 | Dashboard.tsx lines 26–35: default 60-day preset includes current incomplete day. Analytics.tsx reportDate/load uses midnight UTC instead of matching inclusive store-local dates. Both are individually valid API inputs but inconsistent business periods. Align date semantics using server-resolved timezone; Today separate; 60 completed days end yesterday. Keep existing timestamp API compatible. |
| R01-02 | P0 | dashboard.py lines 144–156: first_time_purchasers counts exactly one delivery within period, not first-ever eligible delivery. A returning buyer with one period purchase is mislabeled. Define first-time vs returning from pre-period eligible history, or accurately rename as one/multiple purchases in period if that is the approved metric. Test an older repeat buyer. |
| R01-03 | P0 | dashboard.py lines 158–167 checks missing threshold before zero quantity, so zero-stock units without thresholds are counted only as unconfigured. Dashboard.tsx line 38 calls first top product (ranked by units at dashboard.py 86–99) largest delivered-sales share and labels stock units as products. Correct semantics, distinguish configured-threshold count from mutually exclusive stock states. |
| R01-04 | P0 | Dashboard.tsx lines 23, 38–43 and dashboard.py 43–51: zero-filled observation buckets have no completeness disclosure in trend chart, null numeric values can become zero, minimum visual bar widths exaggerate small/zero values. Analytics.tsx uses first catalogue page only and lacks trend despite existing dashboard daily data. Explicitly label recorded facts vs unknown coverage; return correct names for all relevant rows; do not create unsupported history or fake comparisons. |
| R01-05 | P0 | catalog/api/views.py 186–225 and catalog/models.py 86–87: primary PATCH saves new primary before clearing old primary, violating the conditional unique constraint; upload count and primary checks occur outside atomic block; duplicate hash can raise integrity error; delete/promotion is non-atomic. Fix transactional concurrency and safe client errors. Verify one primary if gallery nonempty, maximum 5 and duplicate handling. |
| R01-06 | P0 | Products.tsx 115–141 create/edit forms lack image input; ProductGallery 155–159 has only add/remove, no primary or safe replace UI; ProductImageThumb 26–34 can retain a revoked URL on changes and shows indefinite ellipsis on failure. Complete existing media UX and retry without duplicate product; maintain private retrieval. |
| R01-07 | P0 | AppLayout.tsx 31–73, 155–178: fixed platform mark is correct; account fallback uses workspace name, not user name. Store logo is loaded only on account-id change. StorePages.tsx 159–198 updates storage/page-local state. Shell may remain stale after image change; prove with browser test and implement shared reactive invalidation if missing. No platform image replacement. |
| R01-08 | P0 | App.tsx 23–47 has dedicated routes; Products.tsx 102,147,174 still mounts old aside on list and reuses it for full route. Verify actual layout; remove redundant major-detail panels and preserve list state/back/refresh; make product media meaningful full-page gallery. Do not recreate router or working pages. |
| R01-09 | P0 | forecast/api/views.py 40–84 identifies synthetic history via editable store name and SKU prefix alone and marks coverage complete to arbitrary requested as_of. This is a provenance/eligibility weakness, not proof of cross-tenant data exposure. Bind exception to trusted server-controlled synthetic manifest/store/product IDs and evidenced date interval. Reject lookalike or beyond-coverage requests; preserve qualified flags and genuine research-only limitations. |
| R01-10 | P1 | Dashboard.tsx 40–47 uses static SVG line and bars, lacks meaningful tooltip/period comparison/weekly switching; product rank links go to generic /products. Improve existing charts, drill-down and empty states with actual data, not new decorative graphs. |
| R01-11 | P0 | Latest UI report explicitly lacks browser automation and independent reconciliation. frontend/tests/dashboard-smoke.cjs 41 expects outdated 'Load overview' label; test uses fake session/config error, not populated authenticated workflow. Correct stale tests and run real local E2E with secure temporary credentials and actual DB. |
| R01-12 | P0 gate | render.yaml exists and both branches point to same commit; remote repo cannot establish actual Render auto-deploy configuration. No deploy permitted. Verify deployment triggers before any push; if unverified, keep code local or push only to a verified non-deploying authorized branch. |

## Source references (immutable revision)

- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/frontend/src/dashboard/Dashboard.tsx
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/frontend/src/analytics/Analytics.tsx
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/backend/apps/analytics/services/dashboard.py
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/backend/apps/catalog/api/views.py#L175-L239
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/backend/apps/catalog/models.py#L69-L95
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/frontend/src/products/Products.tsx
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/frontend/src/app/AppLayout.tsx
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/frontend/src/stores/StorePages.tsx
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/backend/apps/forecast/api/views.py#L40-L85
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/frontend/tests/dashboard-smoke.cjs
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/docs/testing/final-ui-analytics-verification.md
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/docs/testing/product-media-branding-verification.md
- https://github.com/Idba1/SellerOS/blob/7fbab8816cef30da948bbe3c4d6c241ac6721e2f/docs/testing/final-intelligence-enhancement-report.md

Read TASKS-REVIEW-01.md for focused acceptance criteria. Do not infer that all old findings remain present in unpublished work; use current code/test evidence to close items already corrected.
