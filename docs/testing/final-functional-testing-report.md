# SellerOS final functional testing report

Date: 2026-12-04  
Environment: Windows 11, Python 3.12.14, Django 5.2.17, Node 22.14.0, npm 10.9.x, PostgreSQL 17.4  
Database: `selleros_dev` (local development only)  
Demo store: Rupkotha  

## Executive summary

The persistent Rupkotha synthetic dataset was verified and the core authenticated read workflow was exercised against the running Django and Vite services. Product, inventory, customer, order, expense, analytics, profit, intelligence, settings, and notification routes rendered with store-scoped data. The browser test account was removed after verification. This is a demo-readiness report, not a production-readiness claim: browser CRUD mutation coverage, return/refund workflows, mobile automation, and live ML release qualification remain outside this run.

## Seed and data-integrity evidence

The guarded seed command completed idempotently with the following final counts:

| Entity | Count |
| --- | ---: |
| Products | 80 |
| Variants | 120 |
| Customers | 400 |
| Orders | 2,000 |
| Order items | 3,999 |
| Expenses | 250 |
| Inventory movements | 3,760 |
| Notifications | 6 |

Additional checks found no negative stock, no duplicate generated delivery evidence, and no future delivery or movement timestamps. The seed is explicitly synthetic and is not seller performance data.

## Functional cases executed

| Case | Evidence | Result |
| --- | --- | --- |
| Authenticated login | Temporary same-store staff account logged in through `/login` | PASS |
| Unauthenticated boundary | Sign-out returned the login screen and cleared the browser session | PASS |
| Store setup/profile | Rupkotha store setup/profile rendered after login | PASS |
| Product catalogue | `/products` loaded 80 products and a `Wireless` filter returned 4 rows | PASS |
| Inventory | `/inventory` loaded 160 stock units with low/out-of-stock states | PASS |
| Customers | `/customers` loaded 400 customers and research table | PASS |
| Orders | `/orders` loaded 2,000 orders and detail selection | PASS |
| Expenses | `/expenses` loaded 250 expenses | PASS |
| Analytics/profit | Valid authenticated period requests returned 200 | PASS |
| Segmentation/forecast/simulator | Routes rendered their documented research/read-only states | PASS |
| Assistant/advisor | Routes rendered without provider or data-leak errors | PASS |
| Notifications | Six store-scoped events loaded; mark-read updated the unread badge | PASS |
| Account menu | Store settings and sign-out actions were visible and usable | PASS |
| Route sweep | Dashboard, all CRUD screens, intelligence screens, settings, and notifications rendered without not-found or request-failure states | PASS |

The browser console showed no error or warning entries during the final notification/account-menu check.

## Analytics reconciliation

For the store-local period `2025-08-26` through `2026-08-26` (inclusive), the deterministic service and API agreed:

| Metric | Service / database basis | API value |
| --- | ---: | ---: |
| Delivered orders | 1,096 | 1,096 |
| Delivered units | 4,252 | 4,252 |
| Gross revenue | BDT 7,101,363.00 | BDT 7,101,363.00 |
| Discounts | BDT 67,985.34 | BDT 67,985.34 |
| Net revenue | BDT 7,033,377.66 | BDT 7,033,377.66 |
| Product cost | BDT 2,844,360.94 | BDT 2,844,360.94 |
| Seller delivery cost | BDT 104,165.00 | BDT 104,165.00 |
| Recorded operating expenses | BDT 1,232,667.00 | BDT 1,232,667.00 |
| Estimated operational profit | BDT 2,852,184.72 | BDT 2,852,184.72 |
| Estimated margin | 40.55% | 40.55% |
| Low-stock units | 54 | 54 |

The profit endpoint retained its disclosure that the result is estimated operational profit, not tax, cash-flow, or formal accounting output.

## Defects resolved in this run

- Notification unread badge stayed stale after marking one notification read. The notification view now emits a scoped browser event and the shared layout refreshes its unread count.
- Sidebar text incorrectly stated that no live store data was connected. It now states that records are limited to the permitted store, matching the authenticated demo behavior.

## Not executed or intentionally blocked

- Browser automation could not reliably drive native `input[type=date]` controls in the IAB, so date-range interaction was validated through the authenticated API and the rendered route rather than claiming a false browser pass.
- Full browser CRUD mutation, return/refund transition workflows, and mobile viewport automation were not claimed because no dedicated E2E harness was configured for them.
- Real seller data, live customer targeting, autonomous outreach, and production ML activation remain disabled by policy.

## Automated validation

Commands and outcomes:

```text
backend\.venv\Scripts\python.exe backend\manage.py check
System check identified no issues (0 silenced).

backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run
No changes detected.

backend\.venv\Scripts\python.exe backend\manage.py test core.test_demo_seed core.test_environment core.test_health --noinput --verbosity 1
Ran 11 tests ... OK

npm run typecheck --prefix frontend
passed

npm run build --prefix frontend
passed; Vite production bundle generated successfully.

node frontend/tests/run-api-tests.cjs
7/7 tests passed

git diff --check
passed
```

The previously verified backend regression suite also completed successfully (384 tests) and the ML smoke test completed successfully (1 test); those results are retained as prior evidence and were not rerun during this focused pass.

## Final assessment

SellerOS is suitable for a controlled synthetic-data demonstration of the authenticated store workflow and deterministic analytics. It is not certified for production release until browser CRUD/transition E2E coverage, mobile accessibility checks, real-data governance approval, and ML qualification gates are completed.
