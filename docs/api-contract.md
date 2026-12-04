# SellerOS API conventions — BACKEND-05 / OPS-02

10 October 2026, updated for authentication, password recovery, and owner/store profile metadata. This contract defines transport conventions and the approved account/store fields. Existing public `/health/` and `/ready/` retain their separate probe payloads. Existing direct-success and error-envelope behavior is preserved.

## Version and naming

Future business APIs use `/api/v1/`, trailing slash, lowercase plural resource nouns, and opaque string representations of IDs. Example future paths `/api/v1/products/` and `/api/v1/orders/{id}/` are planned names, not live endpoints. GET lists/details, POST creation (201), PATCH partial update (200), and DELETE only where an approved policy permits it (204, no body). Explicit lifecycle actions may use POST under the resource after rules are approved; never replace order transitions with arbitrary PATCH. No deletion/archival/business rule is selected here. Breaking contract changes require a new version or explicit migration agreement.

## AUTH-01 authentication routes

`POST /api/v1/auth/register/` and `POST /api/v1/auth/login/` are public JSON-only endpoints. Registration accepts optional `display_name` (120 chars) and `contact_phone` (normalized local or +880 form); login keeps the existing email/password payload. Successful responses directly return `{"account":{"id":"<opaque UUID>","email":"...","display_name":"...","contact_phone":"..."},"token":"<opaque bearer token>"}` with 201 or 200 respectively. `GET /api/v1/auth/me/` requires `Authorization: Token <token>` and returns the same account profile. `PATCH /api/v1/auth/me/` allows only `display_name` and `contact_phone`; email identity, password, role, store and token fields are read-only. These endpoints do not create stores or confer store access.

Auth validation errors use the established envelope. Duplicate registration is 400/`validation_error`; unknown email, wrong password, and inactive account are 401/`authentication_failed` with the same generic detail; missing token on `/me/` is 401/`not_authenticated`. AUTH-01's IP/cache-backed limits are registration 3/hour and login 5/minute; see [authentication setup](setup/authentication.md) for validation and token-lifecycle boundaries.

`POST /api/v1/auth/password-reset/` is public and accepts `{"email":"..."}`. It always returns 202 with `{"detail":"If an active account matches this email, a reset link has been sent."}` after valid email syntax, whether or not the account exists. This prevents account enumeration. It is throttled to 3/hour. For a matching active account, the server sends a time-limited Django-signed link to the configured `/reset-password` frontend URL. In local development, that link is printed to the backend terminal; approved production deployment must configure SMTP through environment variables.

`POST /api/v1/auth/password-reset/confirm/` is public and accepts exactly `{"uid":"...","token":"...","password":"..."}`. A valid active account, unexpired token, and password satisfying the existing password validators return 200 with a confirmation detail. The update invalidates the link through the changed password hash and revokes all existing API tokens for that account. Invalid, expired, replayed, or inactive-account links return 400/`validation_error` without revealing account details.

`POST /api/v1/auth/logout/` requires `Authorization: Token <token>` and returns 204 with no body. It revokes the current account's SellerOS API token; the frontend also clears its browser-tab session and returns to sign-in. Missing or revoked tokens return 401/`not_authenticated`.

## AUTH-02 store-profile route

`POST` and `GET /api/v1/stores/current/` use the authenticated token context rather than a client-supplied store or owner ID. `POST` accepts required `name`, optional IANA `timezone`, and optional `business_category`, `primary_channel`, `business_contact_email`, `business_contact_phone`, and plain-text `description`. The first store for an eligible account returns 201 with the same fields plus fixed `currency_code: "BDT"`. `GET` returns that restricted profile for an owner or active staff member. `PATCH /api/v1/stores/current/` allows only the owner to edit name and the optional business metadata; timezone, currency, owner, membership and client-selected store fields remain read-only. Staff receive 403 for the PATCH while retaining GET access.

An owner cannot create a second store (400/`validation_error`); any staff membership prevents store creation (403/`permission_denied`), including an inactive/revoked one. Accounts without a permitted store and revoked staff receive 404/`not_found` from read. Unsupported payload fields, including `owner_id` and `currency_code`, receive 400/`validation_error` rather than being silently ignored. See [store profile setup](setup/store-profile.md).

## AUTH-03 store-scope enforcement

Every future store-owned list, detail, mutation, count, filter, and aggregation must begin with the server-resolved store context and a store-scoped queryset. No client-supplied store/owner/role field can select a tenant. The existing `GET /api/v1/stores/current/` route accepts no query parameters; an attempted `store_id` selector receives 400/`validation_error`, not another store's profile. See [store permission setup](setup/store-permissions.md).

## PRODUCT-03 catalogue reads

`GET /api/v1/products/` and `GET /api/v1/products/{id}/` require token authentication and resolve the current owner/active-staff store server-side. The list is paginated with the standard envelope and returns only the current store's products. It accepts one each of `page`, `page_size`, `category`, `is_active`, and `ordering`; no `store_id` or owner selector is accepted. `category` is a non-blank case-insensitive exact match, `is_active` is `true` or `false` (case-insensitive), and `ordering` is one of `name`, `-name`, `created_at`, or `-created_at`. The default is case-insensitive name ascending followed by UUID ascending; every allowed ordering has UUID as a deterministic tie-breaker.

List rows serialize product catalogue fields only. Detail reads use the same scope, include only that product's variants, and accept no query parameters. A missing or foreign `{id}` has the same 404/`not_found` contract and discloses no product content.

`POST /api/v1/products/` creates a product for the server-resolved current owner/active-staff store and returns the direct serialized resource with 201. A standalone product also receives a same-store zero-balance stock unit atomically, so its opening balance can be recorded from Inventory. Variant products receive stock units only when their variant lifecycle is introduced. `PATCH /api/v1/products/{id}/` partially updates only a same-store product and returns it with 200. Both write routes accept the strict product write fields `name`, `category`, `selling_price`, `unit_cost`, `has_variants`, and `is_active`; `store_id`, ownership fields, and unknown fields return 400/`validation_error`. Setting `is_active` to false deactivates a product. There is no hard-delete route. An API update cannot set `has_variants` false while variant rows still exist; it must preserve a consistent variant-based representation until a separately approved lifecycle operation exists.

## INV-03 inventory reads and manual adjustment

`GET /api/v1/inventory/` requires token authentication, resolves the current owner/active-staff store server-side, and returns a standard paginated list of that store's stock units. It accepts `page`, `page_size`, optional case-insensitive `search` (product name, product SKU, variant name, or variant SKU), and optional `stock_state` (`in_stock`, `low`, `out`, or `no_threshold`). Results are ordered by case-insensitive product name then stock-unit UUID. Each row includes `id`, product/optional variant IDs and names, nullable product SKU, `quantity_on_hand`, nullable `low_stock_threshold`, `is_low_stock`, latest movement timestamp/type, and `updated_at`. It never includes a store selector or records from another store. `out` means zero quantity; `low` means positive quantity at or below a configured threshold; `in_stock` means quantity above the configured threshold.

`GET /api/v1/inventory/{stock_unit_id}/movements/` accepts only pagination parameters and returns the selected same-store stock unit's movement history, newest first with UUID as the tie-breaker. Rows include the movement ID, stock-unit ID, type, signed quantity delta, nullable reason, creating account ID, nullable reversal ID, nullable linked order ID, and occurrence timestamp. A missing or foreign stock-unit ID returns the same 404/`not_found` response and discloses no stock or movement content.

`POST /api/v1/inventory/{stock_unit_id}/adjustments/` accepts exactly `quantity_delta` (a nonzero whole-unit signed delta) and non-blank `reason`. The server selects `MANUAL_ADJUSTMENT`, the authenticated creator, store, and operation ID; client-supplied ownership, movement type, reversal, or operation fields are rejected as 400/`validation_error`. The route calls the atomic inventory service, returning the created movement directly with 201. An adjustment that would make stock negative returns 400/`validation_error` and changes neither the cached quantity nor movement history.

`PATCH /api/v1/inventory/{stock_unit_id}/` accepts only nullable nonnegative `low_stock_threshold`, with the current store unit resolved server-side. `POST /api/v1/inventory/{stock_unit_id}/opening-balance/` accepts only positive whole-number `quantity`; it writes one immutable `OPENING_BALANCE` movement and is allowed only while the stock balance is zero and has no previous movements. Both routes return 404 for missing/foreign IDs and reject unsupported fields. Neither accepts a direct quantity, store, creator, or movement-type selector.

## CUSTOMER-02 customer profiles

`GET /api/v1/customers/` requires token authentication, resolves the current owner/active-staff store server-side, and returns only that store's customer profiles in the standard pagination envelope. It accepts `page`, `page_size`, and optional case-insensitive `search` across display name, phone, and email, ordered by case-insensitive `display_name` then UUID. Rows include `id`, `display_name`, nullable `phone`/`email`, `acquisition_channel`, a non-authoritative `duplicate_contact_warning`, and creation/update timestamps; they never include a store selector.

`GET /api/v1/customers/{customer_id}/` reads one same-store profile. `POST /api/v1/customers/` creates a profile for the server-resolved store and returns it with 201. `PATCH /api/v1/customers/{customer_id}/` partially updates only a same-store profile and returns it with 200. Write payloads accept exactly `display_name`, optional `phone`, optional `email`, and optional `acquisition_channel` (`FACEBOOK`, `INSTAGRAM`, `WHATSAPP`, `MARKETPLACE`, `OTHER`, or `NOT_RECORDED`); the server rejects store/owner fields and unknown fields. Names must be non-blank; blank optional contact values normalize to `null`; email syntax is validated. Same-store duplicate contacts are permitted and surfaced only as a warning: this version has no automatic merge, block, delivery, or deletion operation. Missing/foreign detail IDs return indistinguishable 404/`not_found` responses.

`GET /api/v1/customers/{customer_id}/purchase-history/` accepts no query parameters and returns the current same-store derived summary directly: `purchase_count`, nullable `last_purchase_at`, and two-decimal string `total_spend`. It is calculated at request time from recorded eligible order snapshots; the customer table has no cached count, timestamp, or spend column. A freshly seeded eligible order is reflected by the next request, while returned/refunded orders do not add a current eligible purchase. A missing/foreign ID returns 404/`not_found` without profile or order details. This is read-only; order creation/lifecycle APIs are not part of CUSTOMER-05.

## SEGMENT-03 customer behavior assignment

`GET /api/v1/customers/{customer_id}/segment/?as_of=<ISO-8601 timestamp with offset>` requires token authentication and resolves both the store and the customer from the authenticated owner/active-staff context. `as_of` is required exactly once and must be timezone-aware; there is no implicit current-time, browser-timezone, store selector, or client-supplied feature value. An unknown/repeated query parameter, missing `as_of`, or timestamp without an offset returns 400/`validation_error`. Missing/foreign customers return the same 404/`not_found` envelope without customer or order data.

The direct read-only response contains `segment`, `rule_version` (`segment-v1`), echoed `as_of`, `store_timezone`, `values`, and an `explanation`. `values` includes only `recorded_purchase_count`, nullable `last_recorded_purchase_at`, nullable `recency_days`, and `trailing_365_day_spend_bdt` as a two-decimal BDT string. It never returns display name, phone, email, address, another-store evidence, a score, ranking, inferred trait, prediction, recommendation, or mutation result.

The server first uses the existing CUSTOMER-03 eligible current-status rule (`DELIVERED`/`RETURN_REQUESTED`) and immutable order-price snapshots, limited to records delivered at or before `as_of`. It then applies the documented SEGMENT-01 precedence: no recorded eligible purchase; inactive at 91+ local days; active repeat/high value with at least two purchases and BDT 10,000.00 trailing 365-day spend; then new/active one-time boundaries. These are explainable recorded-ledger labels, not verified lifetime history, clustering, churn probability, or customer treatment instructions. Returned/refunded records remain excluded under the current basis.

## EXPENSE-02 operating expenses

`GET /api/v1/expenses/` requires token authentication and returns a standard paginated list from only the server-resolved owner/active-staff store. It accepts `page`, `page_size`, case-insensitive exact `category`, inclusive ISO `incurred_from`, and inclusive ISO `incurred_to`. Blank categories, invalid dates, and a start date after the end date return 400/`validation_error`. Rows sort by newest incurred date, then newest creation timestamp and UUID descending. A client cannot use `store_id`, recorder, or another ownership selector.

`POST /api/v1/expenses/` accepts exactly `description`, `category`, positive BDT `amount`, and `incurred_on`; server context supplies the store and the authenticated `recorded_by` account. `GET /api/v1/expenses/{expense_id}/` and `PATCH` on the same path are restricted to the current store. PATCH may change only those four expense data fields; it preserves store ownership and the original recorder. Successful create returns 201 and successful reads/updates return the direct expense representation with opaque ID, description, category, amount, incurred date, and audit timestamps. Foreign/missing IDs are indistinguishable 404/`not_found` responses. There is no delete endpoint.

Closed reporting periods, edits to expenses already included in saved analysis, controlled category taxonomy, and category-level analytics remain **[DECISION REQUIRED]**. This API therefore makes no inferred period lock, allocation, tax, accounting, or automatic profit calculation.

## ANALYTICS-03 base sales summary

`GET /api/v1/analytics/sales-summary/` requires token authentication and resolves the store from the authenticated owner/active-staff account. It accepts exactly one each of required `period_start` and `period_end` query parameters. They are ISO 8601 timestamps with offsets and form the explicit half-open interval `period_start <= delivery_event < period_end`; the caller must supply the desired instant boundaries. No `store_id`, default range, date-only filter, browser-timezone conversion, bucket grouping, product filter, or pagination is accepted.

The direct response contains `period` (`start`, exclusive `end_exclusive`, and server-recorded `store_timezone`), `result_state`, `totals`, and product gross summaries. Totals are `delivered_order_count`, `delivered_units`, BDT decimal strings `delivered_gross_sales`, `delivered_order_discounts`, and `delivered_net_sales_before_reversals`, plus `data_completeness_status` and `return_adjustment_status`. Product rows contain only product ID, delivered units, and snapshot-based delivered gross sales. The server uses original immutable `DELIVERED` events and order-line snapshots, so a returned/refunded current status with original delivery evidence remains in base delivered totals. Foreign-store records are never selected.

When there are no eligible delivery events, the response has zero base totals, `products: []`, and `result_state: "no_eligible_events_coverage_unknown"`; it does not claim the range is known complete. `retained_net_sales`, return/refund adjustments, average order value, COGS, profit, margin, tax, forecasts, and recommendations are absent. Invalid/missing/non-aware bounds, an end not after start, repeated/unknown query keys, or duplicate delivery evidence return 400/`validation_error` without partial totals.

**[DECISION REQUIRED]** DR-04, DR-06, DR-07, and AC-01 still govern rounding, return/refund amount, public local-date/bucket/range semantics, reversal-period attribution, retained units/orders, and AOV. This endpoint deliberately exposes only the base-delivered contract from ANALYTICS-01.

## ANALYTICS-04 product performance

`GET /api/v1/analytics/product-performance/` requires the same authenticated server-resolved owner/active-staff store and required timezone-aware `period_start` / `period_end` parameters as the sales-summary endpoint. The interval is `period_start <= delivery_event < period_end`; it accepts no store selector, product filter, pagination, ranking control, local-date default, or grouping parameter.

The direct response contains the echoed period, `result_state`, `data_completeness_status`, `return_adjustment_status`, and `products`. Each product row has only `product_id`, `delivered_units`, and snapshot-based `delivered_gross_sales` as a BDT decimal string. It is deterministic comparison data, not a profitability ranking: it does not expose current product price/cost/name, allocated discount/net revenue, COGS, margin, profit, tax, forecasts, recommendations, or return-adjusted values. Original immutable delivery evidence determines eligibility, so a later returned/refunded current status remains visible in base results until the separate reversal contract is approved.

An empty response has `products: []` and `result_state: "no_eligible_events_coverage_unknown"`; it does not claim a complete period. Invalid/missing/non-aware/repeated bounds, unknown query parameters, and duplicate delivery evidence return 400/`validation_error` without partial performance rows. **[DECISION REQUIRED]** DR-04, DR-06, DR-07, and AC-01 remain unchanged.

## PROFIT-04 estimated operational profit

`GET /api/v1/profit/summary/` requires token authentication and resolves the owner/active-staff store only from the authenticated account. It requires exactly one each of `start_date` and `end_date` as inclusive ISO `YYYY-MM-DD` store-local business dates. The range cannot be reversed or exceed 366 days. It accepts no store selector, product/customer/category filter, pagination, or mutation input; unknown or repeated query parameters return 400/`validation_error`.

The direct response has `period`, `totals`, `activity`, `completeness`, `calculation_basis`, and `included_records`. `period` echoes dates, derived timezone-aware half-open instants, and the store timezone. `totals` contains two-decimal BDT strings or `null` for gross revenue before reversals, discounts before reversals, net revenue before reversals, `net_revenue`, `product_cost`, `seller_delivery_cost`, `recorded_operating_cost`, `estimated_operational_profit`, and `estimated_profit_margin_percent`. `activity` reports delivered order/unit counts and contribution-event count. Profit/margin become `null` if any included order item lacks a product-cost snapshot or any included delivery lacks seller delivery cost; the response provides a stable completeness status and warning rather than substituting zero.

`included_records.order_events` provides opaque event/order IDs, event time, delivery/reversal type, signed revenue/COGS/delivery-cost contributions, pre-expense contribution, and row completeness. `included_records.expenses` provides opaque expense IDs, incurred date, and amount. All records are same-store only. `calculation_basis` states the deterministic formula, snapshot, full-order reversal, expense, rounding, and excluded-component rules. The output is explicitly an estimated operational-profit view, not a tax, cash-flow, payout, or formal accounting statement.

## EXPENSE-06 operational metadata

`GET /api/v1/expenses/` accepts the existing category/date filters plus optional `vendor` text search and `payment_method` enum. `POST /api/v1/expenses/` and `PATCH /api/v1/expenses/{id}/` accept optional `vendor_label`, manual `payment_method`, and text-only `receipt_reference`. These fields are store-scoped seller metadata; they never represent a verified gateway payment, receipt upload, customer contact, or accounting classification.

## OPS-07 notifications

Notification routes require token authentication and always resolve the current owner/active-staff store server-side. `GET /api/v1/notifications/` returns paginated recipient receipts and accepts `unread=true|false` and the four event categories. `GET /api/v1/notifications/unread-count/` returns `{count}`. `PATCH /api/v1/notifications/{event_id}/read/` is idempotent for the current recipient; `POST /api/v1/notifications/mark-all-read/` applies a server-time cutoff. `GET/PATCH /api/v1/notifications/preferences/` controls future category delivery for the current account/store. Foreign or revoked event IDs return safe 404 responses. Event payloads contain only safe titles/messages, severity, category, opaque resource IDs and timestamps; no customer PII, raw errors, provider data or credentials are stored. Events are deduplicated by a store-scoped source-event key and created inside the order/inventory transaction boundary.

The endpoint has no tax, payment-gateway, customer-paid-shipping, unrecorded courier/cash/shrinkage/return-shipping calculation, product profit ranking, forecast, recommendation, LLM arithmetic, or write operation. Invalid event evidence returns 400/`validation_error` without partial totals.

## ASSISTANT-06 customer-reply draft request

`POST /api/v1/assistant/drafts/` requires token authentication and resolves the owner's or active staff member's store only from the authenticated account. It accepts exactly `{"customer_message":"<non-blank text up to 2,000 Unicode characters>"}` with no query parameters, store selector, customer ID, source ID, sender address, or send action. Unknown body fields, blank messages, oversize messages, and duplicate/unknown query parameters return 400/`validation_error`; unauthenticated access returns 401/`not_authenticated`; missing/revoked store access is the normal safe 404/`not_found` outcome. The route is throttled to 10 requests per hour per authenticated caller and discards a local context result if it exceeds its two-second construction limit.

Current PLAN-06 provider policy disables all generation, so a valid request returns 503 with `{"error":{"code":"assistant_unavailable","details":{"detail":"Assistant generation is unavailable.","state":"unavailable","warnings":["provider_execution_disabled"]}}}`. No provider, external send, retry, fallback, draft text, customer record, or raw message is accessed. The server creates one immutable same-store evaluation record with only request length, contact-redaction flag, fact/source IDs and timestamps, outcome, and warning codes. It never logs the message, prompt, generated text, credentials, customer contacts, inventory quantity, or provider error details.

## ORDER-05 order reads

`GET /api/v1/orders/` requires token authentication and returns only the server-resolved current store's orders in the standard pagination envelope. It accepts one each of `page`, `page_size`, stored `status`, `created_from`, `created_to`, and optional non-blank `search`. Search matches same-store customer display name, external order reference, or opaque order UUID. Status must be one approved stored order enum. The inclusive date filters use ISO `YYYY-MM-DD` against the server-recorded UTC `created_at` operational timestamp; they are not delivery-date financial/analytics grouping. `created_from` cannot follow `created_to`. Results are newest `created_at` first, then UUID descending.

List rows include opaque order/customer IDs, nullable customer display name, status, currency, order discount, nullable seller delivery cost, order channel, manual payment status/method, lifecycle timestamps, and audit timestamps. Detail responses additionally include seller-entered `external_order_reference`, `order_internal_note`, courier/tracking reference, and optional manual payment reference. `GET /api/v1/orders/{order_id}/` uses the same store scope and additionally includes immutable item snapshots, product/variant IDs, quantities, price/cost snapshots, and discount allocations. Neither endpoint accepts a store selector. Foreign/missing IDs return indistinguishable 404/`not_found` responses.

`POST /api/v1/orders/` accepts the strict server-priced order payload: optional same-store `customer_id`, one or more product/optional variant lines with positive integer quantities, nonnegative `order_discount`, optional nonnegative `seller_delivery_cost`, bounded `order_channel`, bounded manual `payment_method`/`payment_status`, and optional plain-text `external_order_reference`, `order_internal_note`, courier, and tracking fields. It creates and confirms the order in one transaction: current catalogue price/cost snapshots, the order, status audit event, stock deduction, and inventory movement all commit together or all roll back. Insufficient or unconfigured stock and foreign/inactive catalogue records return 400/`validation_error`; no partial order is retained. Payment fields are seller-entered metadata only; no gateway verification, charge, refund, or automated payment transition occurs. There is no arbitrary order edit or analytics write route.

## ORDER-06 order-status action and audit evidence

`POST /api/v1/orders/{order_id}/status/` requires token authentication and resolves the order only from the caller's server-authorized store scope. It accepts exactly `{"status":"<stored enum>"}`; query parameters, a `store_id`, actor identifiers, and unknown body fields are rejected as 400/`validation_error`. A missing or foreign ID returns the same 404/`not_found` envelope as order detail, without disclosing the foreign order.

On an accepted transition, the response is `200` with `{"order":{...},"status_event":{"id":"<opaque UUID>","from_status":"...","to_status":"...","initiated_by_id":"<opaque UUID>","occurred_at":"<ISO-8601>"}}`. The event is immutable evidence of the accepted state change; it stores no secrets and there is no edit/delete event route. PENDING to CONFIRMED uses the existing atomic stock-deduction flow and records its event in the same transaction.

This increment safely supports DRAFT→PENDING, DRAFT→CANCELLED, PENDING→CANCELLED, PENDING→CONFIRMED, CONFIRMED→PROCESSING, PROCESSING→SHIPPED, SHIPPED→DELIVERED, and DELIVERED→RETURN_REQUESTED. Confirmation requires order items and configured available stock. It deliberately rejects same-state changes and any transition with unimplemented financial or inventory effects, including cancellation after confirmation, return acceptance, refunds, and the unresolved shipped-origin return paths. Those routes cannot claim success until the reversal and revenue rules from the order decision record are implemented. No external notification is sent.

## Success and pagination

Detail/create/update success returns the serialized resource directly, with no success wrapper. Future collection APIs use StandardPagination (DRF generic-view default): page-number pagination, default 20, optional page_size integer 1–100. List shape:

```json
{"count":1,"next":null,"previous":null,"results":[{"id":"example"}]}
```

count is the total authorized filtered result count, not total across stores. next/previous are nullable URL strings; clients must validate origin/allowed API path before following rather than forwarding credentials to arbitrary URLs. Existing paginator emits absolute links. page starts at 1; invalid/out-of-range pages produce 404/not_found; DRF's last alias is supported. Invalid page_size produces 400/validation_error rather than silent fallback. Lists need deterministic order with a unique tie-breaker; each module specifies supported sort keys and its ordering before shipping. Page-number lists can shift under concurrent mutations; no snapshot/cursor consistency guarantee. Empty collection: count 0, results [], both links null.

## Filtering

Each endpoint declares allowlisted query parameters and typed value validation, using validate_query_parameters before filtering its already-authorized queryset. Unknown or repeated parameters produce 400/validation_error. page/page_size must be explicitly allowed for paginated views. No implicit store_id/owner_id filter grants access. Filter names, enums, search/sort fields and date boundaries remain per-module contracts; no universal automatic ORM filtering or django-filter dependency is added. Tests use category as a synthetic fixture only. Never pass arbitrary query keys to ORM lookups; permission/store scoping precedes filters, counts and serialization. Lists must not expose foreign records through search/counts.

## Error shape

```json
{"error":{"code":"validation_error","details":{"quantity":["Use a positive quantity."]}}}
```

Stable required fields: error object, string code, details containing nested string/list/object messages. Non-field validation uses non_field_errors; nested serializer errors retain nesting. Client logic uses status/code, not human message text. No universal resource schema or per-field machine error-code contract is invented. Examples are synthetic, not exact business validations.

| HTTP | Code | Details convention |
| --- | --- | --- |
| 400 | validation_error | Field/non-field nested messages |
| 400 | parse_error | detail string |
| 403 | permission_denied | detail string |
| 401 or 403 | not_authenticated / authentication_failed | detail string; DRF status depends on chosen authentication scheme |
| 404 | not_found | detail string (missing object or invalid page) |
| 405 | method_not_allowed | detail string; Allow header preserved |
| 415 | unsupported_media_type | detail string |
| 429 | throttled | detail string; Retry-After preserved |
| 503 | assistant_unavailable | safe unavailable state and warning list; no provider detail |

Token authentication is now the global DRF authentication class. Public registration/login views explicitly opt out of token parsing; other protected DRF views return 401/`not_authenticated` with `WWW-Authenticate: Token` when no valid token is supplied. Authenticated same-store permissions are future authorization work. Future scoped object lookup returns 404 for inaccessible foreign IDs rather than disclosing existence; actual permission failure on an authorized context is 403. Existing handler preserves status and protocol headers.

The envelope applies to DRF-handled exceptions only. Resolver 404, middleware errors and unexpected 500s may have non-JSON bodies today; clients must handle non-JSON failure safely. Never display raw HTML/trace output. Unknown failures are not serialized from exception text. Do not place secrets/private inputs in validation messages. Wider global failure wrapping is not implemented by this task.

## Frontend consumption and business boundaries

`frontend/src/api/types.ts` contains prefix, pagination/query and recursive error-detail types. `contract-examples.ts` checks list/validation/permission/not-found examples with TypeScript satisfies; it is not loaded into the shell or an API client. Actual network validation and query building belong to FRONTEND-02. Future dates/decimal-money serialization need explicit resource contracts; financial timestamps, return rules and forecast thresholds remain [DECISION REQUIRED] in earlier planning records. SML-24 separately approves its fixed-volume BDT scenario inputs and rounding. No numeric money/ID/date type is silently imposed on business models.

## SML-12 product-demand forecast

`GET /api/v1/forecasts/products/{product_id}/?as_of=YYYY-MM-DD` requires token authentication and resolves the store solely from the authenticated account. `product_id` is looked up through the scoped catalogue queryset, so a missing or foreign ID returns the standard 404 envelope. The route accepts exactly one required `as_of` query parameter. It must be an ISO date for a completed store-local day before today; current/future dates, malformed/missing values, repeats, and unknown parameters return 400/`validation_error`.

The direct response contains `product_id`, `as_of`, fixed `horizon_days: 7`, observed-history start/end/coverage metadata, `eligibility`, `model` provenance, nullable `interval`, warnings, source, and estimates. It returns no number for unknown/incomplete coverage, ineligible history, unavailable artifacts, or a disabled baseline. Existing order rows do not establish complete demand coverage: absent order records are never treated as zero demand. Synthetic-trained ML artifacts are research-only and always reported unavailable for seller requests.

The only numeric response currently allowed is the already approved deterministic `forecast-v1-daily` baseline, and only after the server has complete history, passed its existing eligibility gate, and an operator explicitly enables `FORECAST_BASELINE_API_ENABLED`. It is not an ML artifact, confidence interval, recommendation, stock adjustment, or automated business action.

## SML-17 synthetic customer-prediction research demonstration

`GET /api/v1/customers/ml-research/predictions/` requires token authentication and resolves the current owner/active-staff store server-side. It accepts no query parameters, customer ID, store selector, artifact ID, feature vector, date, or mutation payload. An unauthenticated caller receives 401; unknown query parameters receive 400. The server never reads a customer profile, order, segment, contact field, or another store record for this route.

When the separately scoped `CUSTOMER_PREDICTION_RESEARCH_DEMO_ENABLED` flag is enabled, the route trains approved synthetic per-store research methods in memory and returns generic fictional subjects. Each score provides numeric probability, `synthetic_research_estimate` probability type, horizon (30-day repeat purchase or 90-day inactivity risk), model/baseline identity, and `research_unqualified` state. The top-level response declares `synthetic_research` provenance, fixed-fixture freshness/as-of metadata, in-memory/not-persisted artifact state, eligibility, and limitations. It explicitly states that output is not seller customer data, not live-qualified/calibrated for seller use, and cannot trigger targeting or outreach.

The same synthetic response also contains an `estimated_90_day_revenue` field. It is an actual nonnegative in-memory SML-18 prediction or retained baseline result, represented as a two-decimal BDT string with fixed 90-day horizon, target definition `estimated_90_day_eligible_delivered_revenue`, model identity, and `research_unqualified` state. It is never labelled lifetime value, profit, margin, actual historical spend, or a seller-customer prediction.

The response may include `rfm_clustering` synthetic research evidence: neutral exploratory A–D labels, selected K-Means k, original-scale profiles, cluster counts, silhouette, Davies–Bouldin and seed/temporal stability. Assignments concern only fictional fixture subjects and are stable only within the response's model version. They do not replace `segment-v1`, describe real customers, or authorize customer actions.

`CUSTOMER_PREDICTION_ENABLED` remains false: this route does not expose live customer scores. If the research-demo flag is off, it returns 503/`customer_prediction_research_demo_disabled` with no customer data. Larger noisy approved datasets, independent evaluation, signed generic customer artifacts, calibration and ML-DR-07 release qualification are required before live inference.

## SML-24 deterministic what-if scenario

`POST /api/v1/analytics/scenario/` requires token authentication and resolves an authorized store server-side. It accepts no store selector and creates, updates, or deletes no record. The JSON body requires nonnegative finite `price_bdt`, `unit_cost_bdt`, and `volume`; optional nonnegative `discount_bdt`, `delivery_cost_bdt`, and `operating_expense_bdt` default to zero. Discount may not exceed `price_bdt * volume`.

The response is always `state: "hypothetical"`, with two-decimal BDT `revenue_bdt = price × volume − discount`, `cost_bdt = unit_cost × volume + delivery_cost + operating_expense`, and `estimated_profit_bdt = revenue − cost`. It is fixed-volume sensitivity arithmetic—not a demand forecast, actual result, accounting statement, persistence operation, or automated action.

## SML-25 forecast-assisted scenario input

The scenario request may additionally contain a `forecast_reference` with exactly `product_id`, `as_of`, `policy_version: "forecast-v1-daily"`, and `horizon_days: 7`; it may contain an optional nonnegative `forecast_volume_override`. The server resolves the product only within the authorized store, checks the completed local `as_of` date, requires the exact policy and horizon, and accepts only a fresh (at most seven days old), eligible, available deterministic-baseline response. It never accepts a client-supplied estimate, artifact, model path, or store selector.

When verified, `input_mode` is `forecast_assisted`; the response provides the forecast provenance, derived seven-day volume, editable assumed volume, manual baseline, and calculated comparison. Price and cost changes leave that volume fixed: SellerOS makes no demand, price-elasticity, conversion, or causal claim. An unavailable or stale verified reference produces `input_mode: "manual_fallback"` using the submitted manual volume and safe warning codes; a foreign product remains 404. Neither mode creates or changes any record.

## SML-28 inventory risk insight

`GET /api/v1/inventory/{stock_unit_id}/risk/` requires token authentication and resolves the stock unit within the authorized store. It is read-only and returns actual cached stock separately from read-only reconstructed-stock evidence, fixed seven-day horizon, nullable estimated demand/days-of-cover/stockout day, risk type, source identity, uncertainty and unavailable reason codes. `risk_probability` is always `null`; no deterministic flag is presented as a probability.

Current tenant data lack verified inbound supply, supplier lead time, complete demand coverage and mature stockout labels. The response therefore reports unavailable evidence rather than assuming zero inbound supply or loading a live model. It never mutates stock, places an order, contacts a supplier, or triggers replenishment.

## SML-30 eligible product suggestions

`GET /api/v1/products/suggestions/` requires token authentication and resolves the current store server-side. It accepts no query parameters, store selector, customer identifier, cart input, or mutation body. The response is read-only and returns only products from that authorized store.

No qualified in-domain recommendation artifact is active. SellerOS therefore uses the explicit `delivered_product_popularity_baseline_v1` fallback only: active products with positive recorded stock are ranked by delivered units, then delivered-order count, then case-insensitive product name and UUID. It includes the evidence type/timestamp, rank, and availability; it returns an explicit unavailable state when eligible delivery evidence or eligible current catalogue candidates are missing. It is not a purchase-intent prediction, causal claim, customer message, cart modification, price/discount change, or automated action.

## SML-34 deterministic Business Advisor

`GET /api/v1/advisor/summary/?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD[&product_id=UUID]` requires token authentication and derives the one authorized store from the requester. It accepts no store selector, customer identifier, free-text request, model selector, forecast input, or mutation. `start_date` and `end_date` are required inclusive store-local dates subject to the existing profit-period validation; `product_id`, when present, must be a same-store UUID or returns the standard indistinguishable 404 response.

The route reuses the verified sales, profit, product-performance, and inventory services and returns `state`, fixed `method: deterministic_evidence_templates_v1`, `provider_state: disabled`, the requested period, nullable explanation, evidence sources/fields/scopes, warnings, and limitations. It calls no provider or LLM. The response may describe base delivered sales, an optional product delivery snapshot, estimated-profit completeness, and current configured-threshold stock state only. It does not produce a forecast, recommendation, ranking, causal explanation, customer-specific claim, mutation, or autonomous action. If required deterministic evidence cannot be obtained, it returns an `unavailable` body with no numeric advisor claim and no provider diagnostic.

## Verification evidence

Initial branch backend; pre-existing changes to docs/setup/environment.md and untracked postgresql.md were preserved. Inspected DRF handler/settings/tests and frontend tsconfig; no existing business contract or business routes found. New test views are not registered publicly.

Verified using the backend virtualenv Python and config.settings.test, with the existing local environment loaded without printing values:

- Django management `check`: no issues.
- Django management `test core.tests core.test_settings core.test_environment core.test_api core.test_health core.test_contract core.test_database.DatabaseConfigurationTests`: 23 tests passed. This selection checks database configuration without creating a database.
- After adding the oversized page_size guard, `test core.test_contract --verbosity 1`: all 3 tests passed again.
- `npm run typecheck --prefix frontend`: passed.
- `npm run build --prefix frontend`: passed on retry outside the restricted sandbox; the first attempt hit filesystem EPERM while resolving index.html.
- `git diff --check`: passed; Git reported only line-ending conversion warnings.

No dependency added, database schema change, secret, frontend feature screen or commit. Next dependency is the Master Plan's frontend/schema/API design work; no next task started.
