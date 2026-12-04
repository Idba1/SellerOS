# Dashboard layout and data contract

## Scope and period input

The authenticated SellerOS dashboard is a read-only store overview. It never accepts a store ID: every source resolves the owner/active-staff store server-side.

The dashboard filter is inclusive store-local `start_date` / `end_date` (`YYYY-MM-DD`). The dashboard composition layer converts those dates to the exact endpoint-specific form:

- profit summary receives the inclusive dates directly;
- base sales and product performance receive the matching timezone-aware half-open timestamps; and
- no widget silently applies a default date range.

## Wireframe

```text
+--------------------------------------------------------------+
| Dashboard                         [From date] [To date]     |
+----------------------+----------------------+---------------+
| Delivered net sales  | Delivered orders     | Estimated profit|
+----------------------+----------------------+---------------+
| Product sales rows (not a profit ranking)                   |
+--------------------------------------------------------------+
| Unavailable until a contract exists: daily chart, low stock |
+--------------------------------------------------------------+
```

## Widget contract

| Visual | Source / fields | Unit and period | Empty or incomplete state |
| --- | --- | --- | --- |
| Delivered net sales card | `GET /api/v1/analytics/sales-summary/`; `totals.delivered_net_sales_before_reversals` | BDT; original delivery events in the selected half-open period | Show BDT 0.00 only when the endpoint returns its documented zero base total; disclose coverage status. It is not retained sales or profit. |
| Delivered orders card | Sales summary `totals.delivered_order_count` | Count; selected delivery-event period | Show 0 only from the endpoint's explicit response; no estimate. |
| Estimated profit card | `GET /api/v1/profit/summary/`; `totals.estimated_operational_profit`, `completeness`, warnings | BDT; selected inclusive store-local dates | Show unavailable, status and warnings when cost inputs are missing; never render `null` as BDT 0.00. |
| Product sales table | `GET /api/v1/analytics/product-performance/`; product ID, delivered units, delivered gross sales | Count and BDT; selected delivery-event period | Show documented no-eligible-events state. It is descriptive sales data, not product profit, recommendation, or forecast. |
| Calculation-basis disclosure | Profit summary `calculation_basis` and `completeness.warnings` | Text, same selected period | Always visible beside/under profit value; identifies exclusions and estimate boundary. |
| Daily revenue chart | `GET /api/v1/analytics/dashboard/`; `visuals.daily_trend` | BDT and counts; delivered event days in the selected period | Render zero-valued days as zero observations. Never infer missing historical coverage. |
| Status distribution | `visuals.status_distribution` | Count; orders created in the selected period | Label the basis clearly; status counts are not delivery counts. |
| Product/category performance | `visuals.top_products`, `visuals.category_performance` | Units and delivered gross sales; delivery-event period | Empty means no eligible delivered events, not zero historical demand. |
| Expense breakdown | `visuals.expense_breakdown` | BDT; expenses incurred in the selected period | Show recorded expenses only; no cost or profit estimate is invented. |
| Customer growth | `visuals.customer_growth` | Counts; customer records and delivered orders in the selected period | Repeat-purchaser counts are bounded to delivered evidence in the selected period. |
| Inventory health | `visuals.inventory_health` | Current stock snapshot, not period sales | A missing threshold is unconfigured, never low stock. |

## Frontend response types

The dashboard needs these response concepts before rendering live data:

- `DashboardPeriod`: requested local dates, derived endpoint bounds, and store timezone.
- `DashboardSales`: delivered net sales, delivered order count, data completeness and return-adjustment labels from the sales summary.
- `DashboardProfit`: nullable estimated profit/margin, completeness status, warnings, and calculation basis from the profit summary.
- `DashboardProductSalesRow`: product ID, delivered units, delivered gross sales only.
- `DashboardUnavailableWidget`: title, reason, and no fabricated numeric value.

The types must preserve money as backend decimal strings; frontend rendering formats them only after validation. The dashboard must not invent retention-adjusted sales, profit allocation, daily data, forecasts, recommendations, or a low-stock threshold.

## Verification checklist

1. Every displayed number has an endpoint field, unit, date basis, and same-store source.
2. Profit always displays its warning/basis metadata.
3. Empty, loading, error and incomplete-cost states are visually distinct from zero.
4. Visual aggregates are read-only, same-store, and period-scoped; no client store selector is accepted.
5. No client query adds a tenant selector or bypasses authentication.
