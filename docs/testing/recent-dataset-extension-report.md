# Recent synthetic Rupkotha dataset extension

## Scope and safety

This was a LOCAL_ONLY extension of the existing `selleros_dev` PostgreSQL
database for the synthetic Rupkotha workspace. The command verified the local
database name, store identity, BDT/Asia-Dhaka settings, the protected
SKU-to-UUID manifest and the contiguous legacy order references before any
write. It never resets, deletes or reseeds existing records.

The requested September 1–December 8 period was bounded to the latest
completed store-local day, December 5, 2026. Four bridge days (August 28–31)
were included so the trusted delivery evidence remains contiguous after the
reviewed August 23 seed cutoff.

## Implementation

- Added `extend_rupkotha_data`, a deterministic, idempotent management command.
- Supports explicit `--start`, `--end`, `--dry-run`, `--apply`,
  `--confirm-rupkotha` and private `--rollback-path` options.
- New order and expense keys are date-derived; rerunning the command plans zero
  duplicate rows. Existing products, variants, customers, stock units,
  snapshots, expenses and notifications are preserved.
- Added private rollback metadata under the ignored
  `backend/var/recent-dataset-extension/` directory.
- Trusted provenance now verifies exact order references and complete observed
  delivery days through the requested cutoff. Synthetic products whose
  catalogue timestamp is later than their immutable first delivery are
  anchored to that verified delivery evidence; lookalike identities still
  fail closed.

## Actual applied data

| Entity | Count after extension |
| --- | ---: |
| Products | 80 |
| Variants | 120 |
| Customers | 400 |
| Orders | 2,300 |
| Order items | 4,584 |
| Stock units | 160 |
| Inventory movements | 4,318 |
| Expenses | 279 |
| Notifications | 7 |

The extension itself added 300 orders (279 delivered, 12 cancelled and 9
pending), 585 order items, 558 deduction movements and 29 expenses. Delivered
events cover every local day from January 5, 2025 through December 5, 2026
(700 observed days, no gaps); no stock balance is negative.

## Analytics and forecast evidence

For September 1–December 5, 2026, an independent ORM calculation and the
authenticated API agreed exactly:

- 269 delivered orders and 773 units
- gross sales BDT 1,319,612.00
- discounts BDT 14,069.60
- net sales before reversals BDT 1,305,542.40
- seller delivery cost BDT 26,885.00
- recorded operating expenses BDT 388,546.00

The profit API correctly reports profit unavailable when historical order-line
cost snapshots are missing; no cost was fabricated. At the December 5 cutoff,
`RUP-SYN-P-037` returned an authenticated HTTP 200 available deterministic
baseline forecast with complete trusted history. The catalogue endpoint
returned 80 products, 74 available forecasts, 26 nonzero seven-day estimates,
48 genuine zero forecasts and 6 unavailable products.

## Verification

- `manage.py extend_rupkotha_data ... --dry-run`: 300/585/29 planned; no write.
- Apply completed successfully; an idempotent rerun planned 0 records and
  repaired only extension chronology timestamps from the initial bulk insert.
- `manage.py check`: passed.
- Focused Django tests (`apps.forecast.tests.test_forecast_api`,
  `apps.forecast.tests.test_pipeline`, `apps.analytics.tests.test_sales_api`,
  `apps.profit.tests.test_profit_api`): **24/24 passed**.
- `git diff --check`: passed.

Browser screenshots were not claimed in this run because owner review
credentials and a local Playwright browser executable are unavailable. The
authenticated in-process API checks above are reproducible and store-scoped.
Production ML qualification, live customer targeting and automated actions
remain disabled; hosted databases and Render were not touched.
