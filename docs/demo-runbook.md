# SellerOS Rupkotha persistent synthetic demo runbook

The local PostgreSQL application database now contains a deterministic fictional
Bangladesh social-commerce workspace for **Monira Islam / Rupkotha**. Every
generated row is marked by the `RUP-SYN` provenance prefix and must be treated as
`SYNTHETIC DATA — NOT SELLER PERFORMANCE`.

## Verified local target

- Database: `selleros_dev` (loopback PostgreSQL only)
- Account: `moniraislam793@gmail.com`
- Store: `Rupkotha`, timezone `Asia/Dhaka`, currency `BDT`
- Historical range: 2025-01-05 through 2026-08-27
- Persisted counts: 80 products, 120 variants, 400 customers, 2,000 orders,
  3,999 order items, 250 expenses, 3,760 inventory movements, and 6
  notifications
- Seed is idempotent: a second run leaves these generated counts unchanged.

The command never truncates tables, resets the database, deletes non-generated
rows, or changes another seller's records. It requires explicit local identity
confirmation and refuses production-like targets.

## Git Bash setup and repeatable seed

From `/e/SellerOS`, use the existing backend environment and configure the
target name in the current shell. The password variable is needed only when the
target account is first created; it is never printed or committed.

```bash
cd /e/SellerOS
source backend/.venv/Scripts/activate
export DJANGO_DEBUG=true
export SELLEROS_RUPKOTHA_DATABASE_NAME=selleros_dev
# Only on a fresh account: export RUPKOTHA_SEED_PASSWORD='<local 12+ character password>'
python backend/manage.py migrate --noinput
python backend/manage.py seed_rupkotha_data --confirm-rupkotha
```

For this verified database the account already exists, so reruns do not need a
password and do not change its credentials. The initial password is deliberately
not recorded in source control or chat. Use the existing password-recovery flow
to set a known local password if it is not available.

## Start and demonstrate

Backend terminal:

```bash
export DJANGO_DEBUG=true
python backend/manage.py runserver 127.0.0.1:8000
```

Frontend terminal:

```bash
cd /e/SellerOS/frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Sign in with the target email after setting its local password. Then review
Products, Inventory, Customers, Orders, Expenses, Dashboard, Analytics, Profit,
Segmentation, Forecast eligibility, What-if, Assistant, Advisor, Notifications,
Settings, and Logout. Use a date range of at most 366 days (for example
`2025-08-26` to `2026-08-26`) because the analytics contract rejects longer
periods.

The verified API smoke checks returned 200 for authenticated account, products,
customers, inventory, orders, expenses, dashboard, profit, and notifications.
The dashboard and profit values are database-derived operational estimates, not
audited accounting results. ML research outputs remain synthetic/research-only
and production qualification gates are unchanged.

## Trusted synthetic forecast configuration

The forecast complete-history exception is fail-closed. A local or future
deployment must provide `SELLEROS_SYNTHETIC_DEMO_STORE_ID` and
`SELLEROS_SYNTHETIC_DEMO_PRODUCT_IDS` through protected environment
configuration. The second value is a JSON object containing all 80 exact
`RUP-SYN-P-001` through `RUP-SYN-P-080` product UUIDs from the reviewed seed;
SKU text alone is not trusted because sellers can edit it. The verifier also
requires the complete 2,000 generated order-reference set and all 600 expected
store-local delivery dates in the seeded observation window. Missing, partial,
or modified evidence returns an honest unavailable forecast. These values must
never be committed, exposed to the frontend, or copied to a hosted database
without a separate deployment approval.

## Safety and cleanup

Do not run `flush`, unrestricted deletes, or `seed_demo_data --reset` against
`selleros_dev`. The Rupkotha command has no persistent reset option. Any future
cleanup must be an explicitly reviewed, generated-prefix-only operation that
preserves genuine seller records and dependent history.
