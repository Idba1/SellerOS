# SellerOS

**AI-powered business intelligence and decision support for social-commerce sellers.**

SellerOS brings catalogue management, inventory, customers, orders, expenses and business analysis into one seller-facing workspace. Designed around the needs of small social-commerce businesses in Bangladesh, it turns structured operational records into traceable financial summaries, customer behaviour insights and bounded planning estimates.

[Live demo](https://selleros-frontend.onrender.com/) · [GitHub repository](https://github.com/Idba1/SellerOS) · [Deployment guide](docs/deployment/deployment-guide.md) · [Latest QA report](docs/testing/full-stack-release-qa-2026-12-09.md)

> **Project status:** SE-331 Software Engineering Capstone, Daffodil International University. The hosted application is a synthetic-data demonstration, not a qualified production ML or accounting service. Operational intelligence uses deterministic calculations and rules; trained ML models are separately governed research experiments.

## Contents

- [Overview](#overview)
- [Features](#features)
- [Screenshots and demo](#screenshots-and-demo)
- [System architecture](#system-architecture)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Environment configuration](#environment-configuration)
- [Database and demo data](#database-and-demo-data)
- [API overview](#api-overview)
- [Business rules and financial calculations](#business-rules-and-financial-calculations)
- [Intelligence and machine learning](#intelligence-and-machine-learning)
- [Testing and verification](#testing-and-verification)
- [Deployment](#deployment)
- [Security and privacy](#security-and-privacy)
- [Troubleshooting](#troubleshooting)
- [Limitations and future work](#limitations-and-future-work)
- [Development guidelines](#development-guidelines)
- [Documentation](#documentation)
- [Project team and license](#project-team-and-license)

## Overview

Small sellers often manage product availability, customer messages, order records and business expenses across spreadsheets, social platforms and manual notes. Fragmented records make it difficult to reconcile stock, understand delivered sales and assess business profitability.

SellerOS provides a standalone business-management application rather than a public online storefront. A seller enters operational data; the application validates and stores it, then derives reports and decision-support outputs from the same records. It does not automatically import social-platform messages, collect payments or dispatch couriers.

**Intended users:** store owners and authorized staff. Each account resolves to one permitted store workspace under the project's current access model. Owners manage store settings; staff operate within their authorized store and permissions. Customers are business records, not independent shopping accounts.

## Features

### Business operations

| Module | Implemented capabilities |
| --- | --- |
| Account and store | Email/password registration and sign-in, token authentication, password recovery, store setup, independent store logo and personal profile image. |
| Product catalogue | Search and filters, dedicated creation and detail views, SKU, category, selling price and optional unit cost, variants, image gallery, activation/deactivation. |
| Inventory | Stock-unit balances, opening stock, signed adjustments, thresholds, movement history and stock-aware order selection. |
| Customers | Searchable customer records, purchase history, purchased products and snapshot-derived spending. |
| Orders | Dedicated multi-item order entry, customer/guest selection, variants, discounts, customer delivery charge, separate seller delivery cost, lifecycle transitions and audited pre-shipment corrections. |
| Invoices | Store-scoped invoice preview, PDF download and printing using customer-facing order snapshots. |
| Expenses | Recorded operating costs, category/vendor/date filters and full filtered totals. |
| Notifications | In-app events, unread counts, per-recipient read state and preferences. |

### Business intelligence

| Module | Output and interpretation |
| --- | --- |
| Dashboard | Default rolling 365 completed store-local days; selectable periods, sales trend, delivered orders, estimated profit, product performance and current stock attention. |
| Sales analytics | Delivery-event-based gross/net merchandise sales, quantities and product breakdowns. |
| Profit intelligence | Estimated operational profit with explicit cost-completeness and reversal handling. Missing costs are not treated as zero. |
| Customer purchase facts | Eligible historical purchases and merchandise spending derived from recorded order snapshots. |

### Decision support

| Module | Current execution approach |
| --- | --- |
| Customer assistant | Deterministic catalogue-grounded reply drafts for seller review. No external LLM call or automatic sending. |
| Business advisor | Evidence-linked summaries and rule-based review suggestions using sales, profit, inventory and data-quality information. |
| Customer segmentation | Explainable purchase-behaviour rules (`segment-v1`), distinct from experimental RFM clustering. |
| Demand forecasting | Product-level and catalogue-wide eligibility/results; seven-day statistical baselines for sufficiently verified history when enabled. |
| What-if simulator | Fixed-volume price/cost/discount sensitivity; optionally consumes an eligible forecast under existing validation rules. No business records are changed. |
| Research demonstrations | Isolated fictional-customer prediction and clustering experiments. Not qualified for real-customer scoring or production ML inference. |

Features are present in the inspected source revision. Availability of numerical results depends on data completeness, configuration and authorization; source presence does not establish successful hosted execution for every workflow.

### Typical workflow

1. Register, sign in and create a store workspace.
2. Add products, images and variants; record opening stock and thresholds.
3. Add a customer and create a multi-item order using available stock.
4. Review the discount, delivery amounts and invoice; progress the order through permitted fulfillment states.
5. Record operating expenses and review delivery-based analytics and profit.
6. Use customer segmentation, forecasting, advisor, reply drafts and what-if simulation to support decisions.

## Screenshots and demo

The [hosted demo](https://selleros-frontend.onrender.com/) is intended for authorized evaluation. Register a separate local account when experimenting with write operations. Existing demo credentials are not published here.

The repository includes dated, sanitized local acceptance screenshots. These demonstrate the interface at the Review-03 checkpoint; they are not evidence of the current hosted build or the later invoice release.

| Dashboard | Product catalogue |
| --- | --- |
| [Desktop dashboard](docs/testing/review-03-dashboard-1440.png) | [Products](docs/testing/review-03-products-1440.png) |
| [Mobile dashboard](docs/testing/review-03-dashboard-375.png) | [Product details](docs/testing/review-03-product-detail-1440.png) |
| [Analytics](docs/testing/review-03-analytics-1440.png) | [Order details](docs/testing/review-03-order-detail-1440.png) |

For later invoice and functional verification, see the [final enhancement report](docs/testing/final-functional-enhancement-and-release-report.md). Screenshots are linked instead of duplicating historical images or embedding unverified captures.

## System architecture

SellerOS uses a React client, a modular Django REST backend and PostgreSQL. The browser submits requests to versioned APIs. The backend resolves the authorized store, validates commands and performs transactional writes or bounded read-only calculations. The database remains the source of truth for operational records.

```mermaid
flowchart TD
    U[Store owner or authorized staff] --> UI[React and TypeScript workspace]
    UI <-->|REST API and token authentication| API[Django REST Framework]
    API --> S[Authentication and store authorization]
    S --> O[Operational services]
    S --> I[Analytics and decision support]
    O <-->|Django ORM and transactions| DB[(PostgreSQL)]
    I -->|Read scoped business evidence| DB
    R[Offline synthetic ML research] --> A[Evaluation and governed research artifacts]
```

The diagram is a high-level explanation, not a physical database schema. The research pipeline is separate from normal seller requests. Runtime dependencies support restricted research demonstrations but do not authorize live model activation.

### Domain model

| Domain | Main persisted records and relationships |
| --- | --- |
| Identity | `Account`, `Store`, `StoreMembership`; store ownership and staff access. |
| Catalogue | `Product`, `ProductVariant`, `ProductImage`; variants and images belong to catalogue records. |
| Inventory | `StockUnit`, `InventoryMovement`; product/variant-specific balances and append-only movement evidence. |
| Orders | `SalesOrder`, `OrderItem`, `OrderStatusEvent`, `OrderCorrection`; immutable historical snapshots, lifecycle and correction evidence. |
| Customers and expenses | `Customer`, `Expense`; store-scoped business information, optional order/customer relationship. |
| Notifications | `NotificationEvent`, `NotificationReceipt`, `NotificationPreference`; events and independent read state. |

See [logical ERD](docs/erd.md), [data dictionary](docs/data-dictionary.md) and the current Django models/migrations under [backend/apps](backend/apps). The logical design documents predate some later schema additions; current models and migrations take precedence.

## Technology stack

The versions below are repository pins, not claims about the newest upstream releases or every operating system's compatibility.

| Layer | Technology | Repository version / role |
| --- | --- | --- |
| Frontend | React / React DOM | 19.3.0 — application UI |
| Frontend | TypeScript | 5.9.3 — typed interfaces and contracts |
| Build | Vite | 7.3.6 — development and production builds |
| Styling | Tailwind CSS | 4.3.3 — styling and responsive layout |
| JavaScript runtime | Node.js / npm | 22.14.0 / 10.9.2 |
| Backend | Python | 3.12.14 |
| Backend | Django / Django REST Framework | 5.2.17 / 3.18.3 |
| Database | PostgreSQL / Psycopg | PostgreSQL 17.4 documented in Windows setup; Psycopg 3.3.6 pinned |
| Media | Pillow | 11.3.0 — image validation and processing |
| Research | NumPy / pandas | 2.5.5 / 3.1.1 — pandas is in the research environment |
| Research | scikit-learn / joblib / SciPy | 1.9.1 / 1.6.0 / 1.18.1 |
| Browser QA | Playwright | 1.57.0 — browser regression tests |
| Hosting | Gunicorn / django-cors-headers | 23.0.0 / 4.9.0 — hosted API and CORS |
| Collaboration | Git, GitHub, Figma, Lucidchart | Version control and design artifacts; not application dependencies |

Sources: [.python-version](.python-version), [.node-version](.node-version), [frontend/package.json](frontend/package.json), [package lock](frontend/package-lock.json), [runtime requirements](backend/requirements.txt), [research requirements](backend/requirements-ml.txt).

The current frontend manifest does not declare shadcn/ui, TanStack Query or Recharts. The application uses its own React components, typed API client and visualization implementation. XGBoost and an external LLM SDK are not required for the supported runtime.

## Repository structure

```text
SellerOS/
├── backend/
│   ├── apps/               # Domain models, services and REST endpoints
│   │   ├── accounts/       # Authentication, store access, profiles
│   │   ├── catalog/        # Products, variants and images
│   │   ├── inventory/      # Stock and movement ledger
│   │   ├── customers/      # Customers and purchase facts
│   │   ├── orders/         # Order lifecycle, correction and invoices
│   │   ├── expenses/       # Operating expenses
│   │   ├── analytics/      # Dashboard, sales and scenario services
│   │   ├── profit/         # Financial estimates
│   │   ├── segmentation/   # Customer behaviour rules
│   │   ├── forecast/       # Demand estimates and eligibility
│   │   ├── assistant/      # Catalogue-grounded drafts
│   │   ├── advisor/        # Evidence-backed business insights
│   │   ├── notifications/  # In-app events and read state
│   │   └── ai/             # Provider policy and related controls
│   ├── config/             # Django settings, URL configuration, WSGI/ASGI
│   ├── core/               # Shared permissions, database, probes, commands
│   ├── ml_research/        # Offline training and evaluation
│   ├── manage.py
│   ├── requirements.txt
│   └── requirements-ml.txt
├── frontend/
│   ├── src/                # Feature modules, app shell, API and UI primitives
│   ├── tests/              # API contract and browser smoke tests
│   ├── package.json
│   └── vite.config.ts
├── data/                   # Reviewed sample/data resources
├── docs/                   # Decisions, contracts, tests, ML and deployment
├── documents/              # Academic and planning material
├── AGENTS.md               # Engineering workflow and safety instructions
├── TASKS.md                # Task tracking
├── PROGRESS.md             # Implementation history
├── REVIEW.md               # Review findings
├── render.yaml             # Hosted demo blueprint
└── README.md
```

## Getting started

### Prerequisites

- Git and a terminal.
- Python **3.12.14**, Node.js **22.14.0** and npm **10.9.2**, matching repository pins.
- A running PostgreSQL server and `psql` client. PostgreSQL 17.4 is the documented Windows setup version; no other database engine is configured.
- Permission to provision a dedicated local database and test database.
- Microsoft Edge for browser tests that explicitly use the Playwright `msedge` channel.

The documented development environment is Windows. Bash instructions below use the same project entry points; a fresh Linux/macOS installation was not independently rehearsed during this documentation review. Install dependencies with access to the package registries. Do not continue after a failed installation or validation command.

### 1. Clone the repository

```bash
git clone https://github.com/Idba1/SellerOS.git
cd SellerOS
```

If you already have a checkout, inspect `git status --short --branch` before switching or pulling. Do not overwrite uncommitted changes.

### 2. Provision PostgreSQL

Use a local PostgreSQL administrator to create a dedicated development role and database. For example, in an authorized local `psql` session:

```sql
CREATE ROLE selleros_dev_user LOGIN;
\password selleros_dev_user
CREATE DATABASE selleros_dev OWNER selleros_dev_user;
```

Choose a strong, private local password at the prompt. These statements are an example for a fresh database, not a command to recreate an existing database. Test execution also needs a distinct `test_selleros_dev` database (owned by the test role) or permission for Django to create and remove that database. Do not grant database-administration privileges to the application merely to run tests; use a separate authorized test setup when necessary.

### 3. Install backend dependencies

From the repository root, verify `python --version` before creating the environment.

**Windows PowerShell**

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

**Windows Git Bash**

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pip check
[ -f .env ] || cp .env.example .env
python -c 'import secrets; print(secrets.token_urlsafe(64))'
```

**Linux / macOS Bash** (equivalent virtual-environment layout)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
[ -f .env ] || cp .env.example .env
python -c 'import secrets; print(secrets.token_urlsafe(64))'
```

Reuse an existing matching virtual environment rather than recreating it unnecessarily. Edit `backend/.env` privately with your generated secret and PostgreSQL credentials, as shown below.

### 4. Configure the backend

Open `backend/.env` and fill in the actual local values. The following is a configuration example; the two angle-bracket values must be replaced, not used literally.

```dotenv
DJANGO_SECRET_KEY=<generated-private-local-secret>
DJANGO_DEBUG=true
DB_NAME=selleros_dev
DB_USER=selleros_dev_user
DB_PASSWORD=<your-local-postgresql-password>
DB_HOST=127.0.0.1
DB_PORT=5432
DB_TEST_NAME=test_selleros_dev
DB_CONNECT_TIMEOUT=5
PASSWORD_RESET_FRONTEND_URL=http://127.0.0.1:5173/reset-password
SELLEROS_EMAIL_BACKEND=console
LLM_PROVIDER=disabled
FORECAST_ML_INFERENCE_ENABLED=false
FORECAST_BASELINE_API_ENABLED=false
CUSTOMER_PREDICTION_ENABLED=false
CUSTOMER_PREDICTION_RESEARCH_DEMO_ENABLED=true
```

Local settings automatically read this file; explicitly exported process variables take precedence. Keep the secret stable for the local environment and never commit the file. Remove any unintended `DATABASE_URL` or `DJANGO_SETTINGS_MODULE` process override before running local commands. A configured `DATABASE_URL` takes precedence over individual `DB_*` values.

### 5. Apply migrations and start Django

Run from `backend/`. PowerShell can invoke the environment's interpreter directly without changing execution policy:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate --plan
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

In Git Bash or Linux/macOS, with the virtual environment activated:

```bash
python manage.py check
python manage.py migrate --plan
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Only run migrations after verifying that the database is the intended local database. Leave the backend terminal running.

### 6. Start the React frontend

Open a second terminal at the repository root.

```bash
cd frontend
npm ci
```

Copy `.env.example` to `.env.local` if it does not already exist. In PowerShell use `Copy-Item .env.example .env.local`; in Bash use `cp .env.example .env.local`.

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:5173/api/v1/
```

Then run:

```bash
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Vite proxies `/api` requests to Django at `127.0.0.1:8000`. Keep both processes running and open the frontend in your browser. Register a local account and complete store setup, or use an existing authorized local account.

### Local service URLs

| Service | URL |
| --- | --- |
| Frontend | http://127.0.0.1:5173/ |
| Django API prefix | http://127.0.0.1:8000/api/v1/ |
| Process health | http://127.0.0.1:8000/health/ |
| Database readiness | http://127.0.0.1:8000/ready/ |
| Release identity | http://127.0.0.1:8000/version/ |

Stop either development server with Ctrl+C in its own terminal. Development servers are not production services.

## Environment configuration

Use the checked-in [backend environment template](backend/.env.example) and [frontend template](frontend/.env.example). Production configuration is documented in [production.py](backend/config/settings/production.py) and [render.yaml](render.yaml).

| Backend variable | Purpose / requirement |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required private Django secret; example placeholder rejected. |
| `DJANGO_DEBUG` | Boolean local debugging; production forces `False`. |
| `DJANGO_SETTINGS_MODULE` | Defaults to `config.settings.local` in `manage.py`; hosted service uses `config.settings.production`. |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Required local PostgreSQL connection when `DATABASE_URL` is absent. |
| `DB_TEST_NAME` | Distinct test database beginning with `test_` in the individual-variable configuration. |
| `DB_CONNECT_TIMEOUT` | Optional connection timeout; default 5 seconds. |
| `DATABASE_URL` | Hosted PostgreSQL connection string; takes precedence over individual DB variables. |
| `PASSWORD_RESET_FRONTEND_URL` | Frontend reset-password route. |
| `SELLEROS_EMAIL_BACKEND` | Local `console` email by default; SMTP requires approved configuration. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` | SMTP settings where configured; keep credentials private. |
| `SELLEROS_ALLOWED_HOSTS`, `RENDER_EXTERNAL_HOSTNAME` | Production host allow-list; at least one source required. |
| `SELLEROS_CORS_ALLOWED_ORIGINS` | Required authorized production frontend origin(s). |
| `LLM_PROVIDER` | Keep `disabled`; provider policy rejects unapproved configuration. |
| `FORECAST_BASELINE_API_ENABLED` | Optional reviewed deterministic forecast baseline; defaults to false. |
| `FORECAST_ML_INFERENCE_ENABLED`, `CUSTOMER_PREDICTION_ENABLED` | Keep false for live ML. |
| `CUSTOMER_PREDICTION_RESEARCH_DEMO_ENABLED` | Enables labelled fictional-subject research demo, not live seller scoring. |
| `ML_ARTIFACT_SIGNING_KEY` | Private signing value for authorized research artifact operations. |
| `SELLEROS_SYNTHETIC_DEMO_STORE_ID`, `SELLEROS_SYNTHETIC_DEMO_OWNER_EMAIL`, `SELLEROS_SYNTHETIC_DEMO_PRODUCT_IDS` | Protected synthetic provenance identity and exact SKU-to-UUID manifest; leave unset unless operating the approved demo. |
| `SELLEROS_SYNTHETIC_HISTORY_START`, `SELLEROS_SYNTHETIC_HISTORY_END` | Protected history bounds; dates alone do not establish complete coverage. |
| `SELLEROS_RUPKOTHA_DATABASE_NAME`, `RUPKOTHA_SEED_PASSWORD` | Guarded demo database identity and initial-account secret, when explicitly needed. |
| `SELLEROS_DEPLOYMENT_DEMO`, `SELLEROS_RUN_HOSTED_SEED` | Hosted demo operator controls; keep the one-time seed switch false during ordinary startup. |

| Frontend variable | Purpose |
| --- | --- |
| `VITE_API_BASE_URL` | Absolute HTTP(S) API URL ending in `/api/v1/`; use the local Vite origin for development. |
| `VITE_RELEASE_SHA` | Public build release identity, supplied by the hosted build script. |
| `SELLEROS_API_HOST` | Render build-time API host used by `frontend/render-build.sh`. |

All `VITE_*` values are browser-visible. Never place passwords, signing keys, provider keys or database connection strings in frontend configuration.

## Database and demo data

Django migrations create the operational schema in PostgreSQL. No SQLite substitution is required or supported by the configured database settings.

For ordinary development, use an empty local database, register your own local account and enter a few fictional products, customers, orders and expenses. This is the safest way to explore all operational workflows without importing existing demonstration records.

### Guarded synthetic datasets

The repository provides explicit management commands for test/demo work. Run them only after inspecting the target database and their safeguards. From `backend/` with the runtime environment active, inspect available options:

```bash
python manage.py seed_demo_data --help
python manage.py seed_rupkotha_data --help
python manage.py extend_rupkotha_data --help
```

| Command | Safety boundary |
| --- | --- |
| `seed_demo_data` | Disposable `test_` reset requires `DEBUG=True` and explicit `--reset`. Its separate persistent-demo mode requires a confirmed `demo_` database and forbids reset. |
| `seed_rupkotha_data` | Project-specific idempotent seed for the authorized fictional Rupkotha workspace. Requires explicit confirmation and matching database identity; ordinary local use requires loopback and debug mode. It is not a general-purpose data importer. |
| `extend_rupkotha_data` | Local-only synthetic history extension with explicit dry-run/apply, date boundaries and provenance verification. Does not reset existing rows. |
| `repair_rupkotha_profit_costs`, `correct_synthetic_catalogue`, `populate_product_images` | Maintenance commands for authorized data/media corrections; not standard installation steps. Review scope and evidence before any execution. |

See [demo runbook](docs/demo-runbook.md), [dataset extension report](docs/testing/recent-dataset-extension-report.md) and [data policy](docs/test-data-policy.md) for prerequisites. The original seed and later extension have different counts; do not treat the original runbook as the latest dataset inventory. Do not run `flush`, truncate or restore an entire local database over a hosted database. Never publish account credentials, identifiers, private manifests or database dumps.

## API overview

The backend uses Django REST Framework with the `/api/v1/` prefix and trailing slashes. Protected APIs use `Authorization: Token <token>`; store identity is resolved server-side. Lists generally use pagination. Successful JSON responses and structured error envelopes are handled by a typed frontend client. Binary media and invoice routes return authenticated binary responses.

Selected verified routes (paths below are relative to `/api/v1/`):

| Method | Route | Purpose |
| --- | --- | --- |
| POST | `auth/register/`, `auth/login/` | Create account / authenticate |
| GET, PATCH | `auth/me/` | Current account / permitted profile edits |
| GET, POST, PATCH | `stores/current/` | Store profile, setup and owner edits |
| GET, POST | `products/` | Catalogue list / create |
| GET | `products/order-options/` | Orderable product options |
| POST | `products/{id}/variants/` | Create variant |
| GET, POST | `products/{id}/images/` | Image collection / upload |
| GET | `inventory/`, `inventory/{id}/movements/` | Stock and movement history |
| POST | `inventory/{id}/adjustments/` | Signed stock adjustment |
| GET, POST | `customers/` | Customer list / create |
| GET | `customers/{id}/purchase-history/details/` | Detailed customer purchases |
| GET | `customers/{id}/segment/` | Rule-based customer segment |
| GET, POST | `orders/` | List / create order |
| GET | `orders/{id}/` | Order details |
| POST | `orders/{id}/status/`, `orders/{id}/correction/` | Lifecycle transition / audited correction |
| GET | `orders/{id}/invoice/`, `orders/{id}/invoice.pdf/` | Invoice JSON / PDF |
| GET, POST | `expenses/` | Expense list / create |
| GET | `analytics/dashboard/`, `analytics/sales-summary/`, `analytics/product-performance/` | Business analytics |
| GET | `profit/summary/` | Estimated operational profit |
| GET | `forecasts/catalogue/`, `forecasts/products/{id}/` | Forecast overview and product estimate |
| POST | `assistant/drafts/`, `analytics/scenario/` | Reply draft / hypothetical calculation |
| GET | `advisor/summary/` | Evidence-backed business overview |
| GET | `notifications/`, `notifications/unread-count/` | In-app notifications |

`{id}` represents an authorized UUID, not a literal URL segment. See [root URL configuration](backend/config/urls.py), the respective app URL modules, serializers and [API conventions](docs/api-contract.md). The latter is a historical contract reference and does not enumerate all later routes. No Swagger endpoint is advertised by the root configuration.

### Example authenticated read

After obtaining a token through the local login workflow, keep it in a private shell variable rather than writing it to a file. In Bash:

```bash
curl -H "Authorization: Token ${SELLEROS_TOKEN:?Set your local token privately}" \
  http://127.0.0.1:8000/api/v1/auth/me/
```

The response is the current authorized account profile. Unset the temporary variable when finished. Never share tokens, login responses or authenticated customer data in public issues.

## Business rules and financial calculations

### Stock and orders

Stock changes are recorded as inventory movements. Confirmation validates item eligibility and available quantity, uses transactional locking, and deducts stock once. The order lifecycle allows only server-approved transitions. Pre-shipment corrections reconcile the net stock difference and record an audit trail; completed orders are not arbitrarily rewritten.

Order items retain historical selling price, unit cost and discount allocation snapshots. Updating the catalogue later does not change the recorded original transaction. Delivered-sales analytics recognize eligible delivery events, not all created or confirmed orders.

### Financial semantics

```text
Merchandise subtotal = sum(quantity × selling price snapshot)
Net merchandise      = merchandise subtotal − allocated discounts
Customer payable     = net merchandise + recorded customer delivery charge
Estimated profit     = eligible net revenue − product costs
                       − seller delivery costs − recorded operating expenses
```

The customer-payable expression assumes a recorded delivery charge (or explicitly recorded zero). A missing delivery amount remains unknown where relevant. Customer delivery charges and seller delivery costs are distinct; the invoice total is not the same metric as delivered merchandise revenue. Period profit uses the applicable recorded full-order reversal policy. Base delivered sales and reversal-adjusted figures must not be conflated.

Money is calculated using Python `Decimal` and stored decimal amounts, with historical snapshots and store-local reporting dates. Missing required costs make complete profit unavailable. The result is not audited accounting, cash flow, tax, a payout statement or a guaranteed business outcome.

See [profit formula](docs/profit-formula.md), [order and inventory rules](docs/decisions/order-and-inventory.md) and [customer purchase history rules](docs/decisions/customer-purchase-history.md).

## Intelligence and machine learning

The project distinguishes operational algorithms from separately evaluated research models.

| Capability | Operational approach | Research / qualification boundary |
| --- | --- | --- |
| Demand forecasting | Trailing seven-day mean and seasonal-naive candidates; chronological evaluation; seven-day output when eligible. | Synthetic-data regression research; no live-qualified learned artifact. |
| Customer segmentation | Versioned recency, frequency and monetary rules. | Experimental K-means clustering and separate repeat/inactivity/value prediction research. |
| Profit and simulation | Deterministic arithmetic and evidence validation. | Future revenue and profit model experiments remain research-only. |
| Advisor and assistant | Metric-derived rule templates and catalogue-grounded drafting. | External provider execution disabled. |
| Inventory risk | Recorded availability and threshold evidence, with explicit missing-input limitations. | Numerical stockout probability is not qualified without appropriate historical labels and supply evidence. |

Forecasting does not infer complete historical coverage from an empty date interval, a product name or an editable SKU. The synthetic exception depends on protected store/product identity, verified order references and contiguous evidence. Numerical results may be unavailable, and a valid estimate of zero is distinct from an unavailable estimate. No calibrated prediction interval is implied.

Research uses isolated synthetic fixtures, feature engineering, time-aware evaluation and baseline comparisons. Example candidate model families include Ridge regression, histogram gradient boosting, logistic regression, decision trees and K-means. Evaluation measures are task-specific, including MAE/RMSE for regression, classification metrics for binary targets and silhouette scores for clustering. Synthetic evaluation is not proof of accuracy on genuine businesses.

### Optional research environment

Training dependencies are isolated in `backend/.venv-ml`; do not merge the research requirements into the application environment. From `backend/`:

**PowerShell**

```powershell
.\.venv\Scripts\python.exe -m venv .venv-ml
.\.venv-ml\Scripts\python.exe -m pip install -r requirements-ml.txt
.\.venv-ml\Scripts\python.exe -m pip check
.\.venv-ml\Scripts\python.exe -m unittest ml_research.tests.test_environment_smoke
```

**Git Bash** (with the runtime environment active)

```bash
python -m venv .venv-ml
.venv-ml/Scripts/python.exe -m pip install -r requirements-ml.txt
.venv-ml/Scripts/python.exe -m pip check
.venv-ml/Scripts/python.exe -m unittest ml_research.tests.test_environment_smoke
```

On Linux/macOS use `.venv-ml/bin/python` instead of `.venv-ml/Scripts/python.exe`. Do not run Django tests in this research-only environment.

Read the [research environment guide](docs/ml/environment.md), [model cards](docs/ml/capstone-model-cards-and-reproducibility.md), [temporal evaluation](docs/ml/temporal-evaluation.md) and [release readiness review](docs/ml/release-readiness-review.md). The release decision remains **NO-GO for live learned-model activation**. Do not enable live flags, supply external data or load untrusted artifacts as part of normal setup.

## Testing and verification

### Backend checks

From `backend/` using the runtime virtual environment (`python` below means that environment's interpreter):

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py test apps core --keepdb
```

Confirm local PostgreSQL and the dedicated test database before running tests. `--keepdb` retains the test database for later runs; it does not authorize using the operational database for mutation tests. For explicit `config.settings.test`, export the required environment variables because that mode does not load `backend/.env` automatically.

### Frontend checks

From the repository root:

```bash
npm ci --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
node frontend/tests/run-api-tests.cjs
```

These are the current scripts. The manifest does not provide a generic `npm test` or `npm run lint` command. The build runs TypeScript checking before bundling.

### Browser testing

The existing Playwright smoke scripts use the installed project dependency; several launch Microsoft Edge directly and start their own Vite server with mocked API contracts. With the required browser installed, from the repository root run, for example:

```bash
node frontend/tests/auth-smoke.cjs
node frontend/tests/dashboard-smoke.cjs
node frontend/tests/products-smoke.cjs
node frontend/tests/orders-smoke.cjs
node frontend/tests/forecast-smoke.cjs
```

The remaining smoke files are under [frontend/tests](frontend/tests). These checks are not substitutes for a real authenticated database workflow.

For the authenticated [review script](frontend/tests/review-authenticated.cjs), run the authorized local backend and supply `REVIEW_AUTH_TOKEN`, `REVIEW_AUTH_ACCOUNT_ID` and `REVIEW_AUTH_EMAIL` privately. Optional isolated fixture checks use `REVIEW_REQUIRE_ISOLATED_FIXTURES`, `REVIEW_FOREIGN_PRODUCT_ID`, `REVIEW_TEMP_AUTH_TOKEN` and `REVIEW_TEMP_PRODUCT_ID`. Review the script before using it: fixture mode makes controlled media mutations. Use only isolated test records, revoke temporary tokens and sanitize screenshots. Do not point tests at the hosted demo without separate authorization.

### Recorded verification

The repository's [9 December 2026 release QA report](docs/testing/full-stack-release-qa-2026-12-09.md) documents these results:

| Check | Documented result |
| --- | --- |
| Django `apps core` suite | 309/309 passed |
| Django system check / migration plan | Passed / no pending operations |
| Research environment smoke | 1/1 passed |
| Frontend API contracts | 8/8 passed |
| Typecheck and production build | Passed (existing large-chunk advisory) |
| Browser smoke suite | 10/10 passed; includes mocked authenticated contracts |

The [final functional enhancement report](docs/testing/final-functional-enhancement-and-release-report.md) separately records authenticated local review, invoice download, order correction and independent financial checks. These are dated repository execution records, not new test runs performed while preparing this README. They do not establish complete hosted acceptance or security certification.

## Deployment

The [Render blueprint](render.yaml) defines a static Vite frontend, Python/Gunicorn Django API and PostgreSQL database. The frontend build uses the public API hostname and generates `version.json`. The API applies migrations before Gunicorn startup; the special guarded hosted-seed step is disabled by default.

| Hosted component | URL |
| --- | --- |
| Frontend | https://selleros-frontend.onrender.com/ |
| Frontend release identity | https://selleros-frontend.onrender.com/version.json |
| API health | https://selleros-api-kbc3.onrender.com/health/ |
| API readiness | https://selleros-api-kbc3.onrender.com/ready/ |
| API release identity | https://selleros-api-kbc3.onrender.com/version/ |

The URLs are documented demo addresses. On 9 December 2026 the release QA record reported matching deployed frontend/backend SHA [`7522ada`](https://github.com/Idba1/SellerOS/commit/7522adaf8c4d847ec884256a950355aded72ff28), HTTP 200 health/readiness, and an idempotent hosted seed recorded in provider logs. The seed switch was subsequently turned off. Direct hosted SQL reconciliation, authenticated owner acceptance and complete local/hosted dataset parity were not established. The final public check confirmed matching release identities and API readiness with `app=ok` and `database=ok`.

Before releasing, verify the tested revision, migration plan, backup/recovery policy, production secrets, restricted origins, database identity and both release endpoints. A GitHub push may trigger deployment. Do not deploy intermediate changes or perform hosted writes without explicit approval. Do not assume the configured free hosting plan guarantees service availability or data retention.

See the [deployment guide](docs/deployment/deployment-guide.md) for the complete operator procedure.

## Security and privacy

- Django password hashing and DRF token authentication; authenticated, server-side store resolution and scoped object access.
- Serializer validation, database constraints, transaction boundaries and audit history for sensitive business mutations.
- Private store and profile image handling, image validation and authenticated binary responses. Invoice output excludes internal seller costs and private notes.
- Local environment secrets remain ignored; production uses environment configuration, explicit allowed hosts, restricted CORS origins and HTTPS controls.
- Seller review is required for reply drafts and advice. External provider execution and unqualified live learned-model activation remain disabled.
- All synthetic demo records must be identified as fictional. Never share genuine customer data or confidential operational records in commits, issues or screenshots.

Report suspected vulnerabilities privately to the project maintainers without including credentials or identifiable customer information. No formal security certification or independently verified penetration-test claim is made.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Missing Django secret or PostgreSQL configuration | Populate `backend/.env` with real local values; check process-variable precedence. |
| Database connection refused | PostgreSQL service, host, port, role, password and database identity. Do not switch to SQLite to bypass it. |
| Frontend cannot reach API | Both servers running; correct port and `VITE_API_BASE_URL` ending in `/api/v1/`; local Vite proxy targets port 8000. |
| API returns 401 | Sign in again; verify token validity without logging or exposing the token. |
| Tests cannot create a database | Provision the distinct test database or obtain authorized test database permissions. Never use the operational database as the test database. |
| Forecast unavailable | Check feature flag, verified history, product provenance and cutoff; do not invent missing observations or weaken eligibility. |
| Profit unavailable | Check missing historical cost evidence and reversal/completeness status, not just current product costs. |
| Browser smoke cannot launch | Install the required Microsoft Edge browser and project dependencies; inspect the script's channel and local port. |
| Hosted UI differs from local | Compare both hosted release identities, remote branch, build configuration and browser cache; verify data separately. |

## Limitations and future work

- SellerOS does not connect directly to Facebook/Instagram/WhatsApp, payment gateways or courier providers. Related metadata is seller-entered.
- Customer replies and advisor suggestions are deterministic and review-only; no autonomous outreach or business mutations.
- Demand estimates are conditional and do not represent guaranteed demand, stockout probability or calibrated uncertainty.
- Learned models have synthetic research evaluation only; real-data qualification, calibration, ongoing monitoring and release approval are future requirements.
- Profit intelligence is an operational estimate; formal accounting, tax and cash-flow functionality are outside scope.
- Hosted demo data synchronization and current authenticated end-to-end parity require further independent verification.

These are documented boundaries and verification needs, not a promised delivery roadmap.

## Development guidelines

This is an academic team repository. Follow the existing [agent/development instructions](AGENTS.md), [task queue](TASKS.md), [progress history](PROGRESS.md) and [review records](REVIEW.md).

- Inspect the current branch and changes before work. Preserve unrelated modifications.
- Use the existing domain services, API conventions and UI components; avoid duplicating financial or stock calculations in the frontend.
- Add focused tests for behaviour changes, then run affected regression checks. Record actual results and blockers rather than inferring a pass from a successful build.
- Use meaningful commit subjects such as `fix(orders): reconcile stock after corrections` or `docs(readme): clarify local setup`.
- Obtain team authorization for merges, pushes and deployments; confirm auto-deployment behaviour before pushing to any release branch. Never force-push or bypass protections.
- Keep secrets, local environments, database dumps, private media and generated model artifacts out of source control.

No public contribution acceptance or mandatory pull-request policy is implied; coordinate with the project team before submitting changes.

## Documentation

| Topic | Repository reference |
| --- | --- |
| Requirements and traceability | [Requirements](docs/requirements/) |
| API conventions | [API contract](docs/api-contract.md) |
| Domain design | [ERD](docs/erd.md) · [Data dictionary](docs/data-dictionary.md) |
| Business decisions | [Decision records](docs/decisions/) |
| Financial calculation | [Profit formula](docs/profit-formula.md) |
| ML research and qualification | [ML documentation](docs/ml/) |
| Demo data | [Demo runbook](docs/demo-runbook.md) |
| Latest functional evidence | [Final enhancement report](docs/testing/final-functional-enhancement-and-release-report.md) |
| Release QA | [Full-stack release QA](docs/testing/full-stack-release-qa-2026-12-09.md) |
| Deployment | [Render deployment guide](docs/deployment/deployment-guide.md) |
| Implementation source | [Backend](backend/) · [Frontend](frontend/) |

Historical plans and setup records document the project's evolution; use current source, manifests and dated release evidence when statements conflict.

## Project team and license

**Vibelectuals — SE-331 Software Engineering Capstone**<br>
Department of Software Engineering, Daffodil International University

| Contributor | Project focus |
| --- | --- |
| [Monira Islam](https://github.com/Idba1) | Backend engineering, database design, business logic, ML research and full-stack integration. |
| [Rukaiya Akter Trisha](https://github.com/Trisha-SWE) | Frontend engineering, UI/UX, API integration and workflow testing. |

Both members contributed to the shared project and its design/testing activities. These descriptions indicate areas of work, not exclusive ownership or workload percentages.

**License:** No root license file or repository license designation was present at the inspected revision. Public repository visibility does not grant an open-source license. Contact the project team before reuse or redistribution beyond applicable permissions.

---

README refreshed for the academic capstone handoff on 9 December 2026. Runtime release evidence is recorded in the dated QA reports; documentation changes do not alter application data, deployment configuration or hosted credentials.
