# Final dashboard, sticky-header and financial-integrity verification

Date: 2026-12-06  
Mode: LOCAL_ONLY  
Database: local `selleros_dev` / synthetic Rupkotha store

## Root cause

The 2025-12-06 through 2026-12-05 period contains 1,074 delivered orders, 3,927 delivered units and BDT 6,512,226.28 delivered net sales. Estimated profit is correctly unavailable because 36 recent extension orders contain one missing immutable product-cost snapshot each. All 36 records are extension references `RUP-SYN-ORD-2027` through `RUP-SYN-ORD-2300`; seller delivery cost is present for every affected order and totals BDT 103,395.00 for the period.

The four source products (`RUP-SYN-P-075`, `RUP-SYN-P-077`, `RUP-SYN-P-079`, and `RUP-SYN-P-080`) intentionally have unknown seed unit costs. Their historical snapshots cannot be reconstructed from trusted evidence, so no current catalogue price/cost was copied and no zero was substituted. The extension generator now excludes costless products from new delivered synthetic orders while retaining them for non-delivered demonstration records.

## Actual API/DB evidence

| Measure | Database/service | Dashboard API | Difference |
|---|---:|---:|---:|
| Delivered orders | 1,074 | 1,074 | 0 |
| Delivered units | 3,927 | 3,927 | 0 |
| Delivered net sales | BDT 6,512,226.28 | BDT 6,512,226.28 | BDT 0.00 |
| Seller delivery cost | BDT 103,395.00 | BDT 103,395.00 (profit service) | BDT 0.00 |
| Missing product-cost orders | 36 | 36 | 0 |
| Missing product-cost items | 36 | 36 | 0 |
| Missing seller delivery costs | 0 | 0 | 0 |

Profit remains `unavailable_missing_product_cost`, with no fabricated estimated profit. Dashboard, Profit Intelligence and Business Advisor now use the same completeness counts and status semantics.

## Affected synthetic records

| Order reference | Order ID | Order-item ID | SKU | Product |
|---|---|---|---|---|
| RUP-SYN-ORD-2027 | d7648199-72ce-4108-9927-c558bd865db0 | d2bcdf24-51f4-4f1c-b5d3-6d30c8b483de | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2030 | 89fb5da0-210d-4d37-afab-1eb64591c218 | 7550e1b0-7782-4dd9-b1ae-6db672c43cde | RUP-SYN-P-080 | Desk Organizer 4 |
| RUP-SYN-ORD-2038 | 45802c6e-8030-4d06-b640-8fae2b5519b2 | 960cda70-c4fe-42cc-83b5-e71109441380 | RUP-SYN-P-079 | Eid Gift Box 4 |
| RUP-SYN-ORD-2046 | 7c3032e4-b116-48e5-afde-a3448c7ff418 | 3fdfc5d2-b627-4884-9432-bf629ba2d456 | RUP-SYN-P-077 | Kitchen Accessories 4 |
| RUP-SYN-ORD-2078 | 4c7cdb0c-e2ef-4b07-b3fa-ca560c44397e | 0bd2c0e7-70f4-41a0-aa6d-a7fc0457aaf2 | RUP-SYN-P-080 | Desk Organizer 4 |
| RUP-SYN-ORD-2086 | 22ff130d-b639-4999-951f-588f8e88248b | bcbca50d-7681-4cf4-a5e0-d2e02eebe171 | RUP-SYN-P-079 | Eid Gift Box 4 |
| RUP-SYN-ORD-2094 | fe823331-c448-4816-8387-b7787cc6574a | 6b7fd3fe-e30a-4a04-a357-edb4fd00356d | RUP-SYN-P-077 | Kitchen Accessories 4 |
| RUP-SYN-ORD-2123 | fa3a8076-9629-4169-8b2c-a5a4851e81a9 | 46f66d3a-0e3a-4084-9238-53d48889e1b0 | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2126 | 93fe855b-cfc7-41b6-9e67-60b619964edf | a3689797-0af3-48ff-95f4-290e8ef3f6d6 | RUP-SYN-P-080 | Desk Organizer 4 |
| RUP-SYN-ORD-2134 | 7cc6ec55-062d-444a-8327-4dffa64f3778 | 9e4796b4-577c-45f1-b0e7-6e97508b7b1d | RUP-SYN-P-079 | Eid Gift Box 4 |
| RUP-SYN-ORD-2142 | 65e72974-dd6b-4cae-b209-d617911ca9ca | f44f0d3e-6b86-4017-8ed9-430a801b4d3e | RUP-SYN-P-077 | Kitchen Accessories 4 |
| RUP-SYN-ORD-2171 | 378edf64-7633-4023-a72e-7f4cba10b0b1 | 2a196482-e29b-4d24-8e9d-73ba841091d2 | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2174 | dd995777-c630-4284-9ee9-112c92b6fdb9 | 75213e2f-e96a-4119-8802-5511ab4a4679 | RUP-SYN-P-080 | Desk Organizer 4 |
| RUP-SYN-ORD-2182 | c05a10e7-9858-43ea-9d80-d14e92b47bb6 | 75fa512a-5bb9-4e2e-8595-51ada91de0ad | RUP-SYN-P-079 | Eid Gift Box 4 |
| RUP-SYN-ORD-2190 | de69286c-9389-4942-a718-0a25c7937e36 | e622336b-bf6d-4022-9bc8-29cc2b57b06e | RUP-SYN-P-077 | Kitchen Accessories 4 |
| RUP-SYN-ORD-2222 | df283d06-afc9-4b2c-aeca-d681de830329 | 08316e6a-30a3-4095-b489-58314d787007 | RUP-SYN-P-080 | Desk Organizer 4 |
| RUP-SYN-ORD-2230 | 1bf0df21-0d4e-4711-ad68-e9e5f3c6657a | f5240541-5b87-4970-95c4-f4894e83323d | RUP-SYN-P-079 | Eid Gift Box 4 |
| RUP-SYN-ORD-2238 | 704fd0a5-6d5e-4ab9-98f5-329967f829dc | 606db48a-1d05-4e0e-8d43-59b8389dbc18 | RUP-SYN-P-077 | Kitchen Accessories 4 |
| RUP-SYN-ORD-2263 | 5413a07c-d714-4ea8-ad9c-faaab92a6639 | 3f8e82b6-86f4-4cc7-b344-7b74802576cb | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2264 | 86303f01-8dcf-4379-a1d9-c9fded936415 | 1cc54375-3b51-4c07-ab1e-0ae7afb25b67 | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2265 | fb09dd66-2d0d-4e03-81b6-f7e612e8b4d9 | cf93dbb6-4524-4265-9074-c0f44abba29c | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2266 | 0b3de96f-b59b-4b88-9fac-a392968e2534 | 6509a940-30de-41d9-a49d-c47e7c90366a | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2267 | 5aea7753-79f9-42d6-86ed-478736cc6a9d | f33c7e2b-c84f-4487-aafc-b3ca0a81a42e | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2268 | 2ddb8f10-de8c-424b-b0d3-f46e4052f0a3 | 18c0f9d7-eee0-414e-9ec2-a21a813ceb2e | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2269 | a298cfb3-b561-4676-a1cf-f0d357e2c37e | b27dd8c9-e7d1-455c-8b95-9840cb8712c4 | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2270 | 2272c320-e29e-49b3-a053-dc5e02973ec8 | 7101ae74-fca2-4887-aafc-b3ca0a81a42e | RUP-SYN-P-080 | Desk Organizer 4 |
| RUP-SYN-ORD-2271 | 67a57da9-5535-4174-b432-bc68e9b63aa2 | 3c9b1bdd-152e-4c7c-8b96-d4ec5f4e52db | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2274 | 32249227-25c5-4292-9978-b1ba30dfb4e6 | bed26473-6e2e-45a8-b8e2-dd176e326ddc | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2275 | f66a5d45-8e67-4bc9-9b5b-5afddb0cc6bd | cc7b792d-4987-47e0-ab47-f5ef4368d1a4 | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2277 | 791838bd-f985-4ab7-ad7e-db8d7ac824d0 | 694f3e70-03ee-44a7-9b39-6cdcccd9b948 | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2278 | 95ede33b-9f61-4d33-8f49-1ffc4cf548f1 | d80345c9-22e9-4c5a-92a6-6a16700dd43a | RUP-SYN-P-079 | Eid Gift Box 4 |
| RUP-SYN-ORD-2280 | ae7ca360-dbd2-4433-81bc-4342b24eb46c | 76965ee8-08ae-49d2-a516-a74839d2bbb2 | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2283 | b4b24124-e367-47f3-84d0-dce8d1e9cf01 | 7849aad0-7553-4660-8c71-ecc072c424dc | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2286 | a5e50b5d-b471-4e90-a6bb-02d04d14549c | f752f9ee-4126-4793-b029-616863dde835 | RUP-SYN-P-077 | Kitchen Accessories 4 |
| RUP-SYN-ORD-2297 | 94b4eda2-9653-4460-8199-377effc1d20b | 97e1cfb6-aa11-4a4e-8718-5c3e75a1885e | RUP-SYN-P-075 | Phone Cover 4 |
| RUP-SYN-ORD-2300 | ca3fed7f-fa0e-4f5e-990a-c88653cfd071 | 1792a351-15e0-431b-8553-6057e997d44f | RUP-SYN-P-075 | Phone Cover 4 |

## UI and verification changes

- The application shell keeps the topbar sticky with a safe stacking context, backdrop and no nested horizontal scroll container; the fixed sidebar and all three navigation groups remain unchanged.
- Dashboard financial warnings now show affected-order/item counts and link to Profit Intelligence.
- Profit Intelligence shows actionable counts, affected order IDs and a clear no-substitution disclosure.
- Advisor diagnostics and explanations use the same completeness status and counts.
- Annual chart labels are month-readable, preserve all 13 valid boundary months, mark partial boundary months, and keep daily/weekly/monthly tooltips/data alignment.
- Order-status legend shows genuine count/percentage values and distinguishes current-status cohorts from delivered-event evidence.

## Tests

- `manage.py check`: PASS
- Focused Django profit/advisor/dashboard suite: **19/19 PASS**
- `npm run typecheck --prefix frontend`: PASS
- `npm run build --prefix frontend`: PASS
- `git diff --check`: PASS
- Authenticated browser screenshots were not rerun in this session because owner review credentials and a local Playwright browser executable were unavailable. No hosted database, Render deployment, migration, reseed or `main` push was performed.

## Profit Intelligence completion evidence (2026-12-06)

The local Profit Intelligence workspace was extended without changing the approved accounting policy. The API now returns affected order/product evidence and expense categories; the frontend uses server-derived period presets, KPI cards, trend/cost breakdowns, an unavailable-safe profit bridge and a searchable affected-order review.

Independent ORM/API/browser values matched:

| Period | Net revenue | Product cost | Delivery cost | Operating expenses | Estimated profit | Delivered orders / units | Completeness |
|---|---:|---:|---:|---:|---:|---:|---|
| 2026-08-01 – 2026-08-31 | BDT 509,935.32 | BDT 207,164.10 | BDT 8,250.00 | BDT 86,569.00 | BDT 207,952.22 | 86 / 324 | complete |
| 2026-09-01 – 2026-12-05 | BDT 1,305,542.40 | unavailable | BDT 26,885.00 | BDT 388,546.00 | unavailable | 269 / 773 | 36 missing product-cost items |
| 2025-12-07 – 2026-12-06 | BDT 6,478,100.22 | unavailable | BDT 103,060.00 | BDT 1,277,331.00 | unavailable | 1,070 / 3,912 | 36 missing product-cost items |
| 2020-01-01 – 2020-01-31 | BDT 0.00 | BDT 0.00 | BDT 0.00 | BDT 0.00 | BDT 0.00 | 0 / 0 | empty period |

Authenticated localhost Chrome verification loaded all four ranges. August rendered the complete KPI set, negative daily bars where applicable, cost mix and profit bridge. September–December rendered the compact missing-cost warning with all four affected products and 36 order links. The empty range rendered zero activity and zero trend points without claiming a financial loss. No valid request returned an unexpected error; one transient 400 occurred only while manually editing a date field before submitting the final range and is not part of the application result.

The original synthetic seed intentionally leaves the four catalogue costs unknown. Candidate formula values were recorded for review only; no historical snapshot, catalogue cost, order, price, discount or database record was changed. Focused Profit tests passed 11/11, Django checks passed, frontend typecheck/build and contract decoder checks passed, and `git diff --check` passed. Hosted data, Render, migrations, reseeding and `main` remain untouched.
