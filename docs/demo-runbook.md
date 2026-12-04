# SellerOS local synthetic demo runbook

This runbook uses fictional records only. Every seeded value is labeled **SYNTHETIC DATA — NOT SELLER PERFORMANCE** and must remain separate from `selleros_dev` or any production database.

## One-time local demo database

Create a dedicated PostgreSQL database whose name starts with `demo_` (for example `demo_selleros`). Configure the backend environment without committing secrets:

```text
SELLEROS_DEMO_DATABASE_NAME=demo_selleros
SELLEROS_DEMO_PASSWORD=<local-only password, 12+ characters>
```

Point the normal PostgreSQL settings at that database, run migrations, then load the reviewed graph:

```powershell
python backend/manage.py migrate
python backend/manage.py seed_demo_data --persistent-demo --confirm-demo
```

The command refuses `selleros_dev`, a mismatched database identity, an unknown/non-`demo_` name, missing password, missing provenance, or a non-empty target. It never deletes persistent records. To rebuild, create a fresh disposable `demo_*` database under the operator's approved local retention policy; do not add a reset flag or use the command against an ordinary development database.

## Demo account and workflow

The seed creates fictional owner accounts `synthetic-demo-owner-a@example.test` and `synthetic-demo-owner-b@example.test`, plus `synthetic-demo-staff-a@example.test`. The password is the uncommitted value supplied through `SELLEROS_DEMO_PASSWORD`; it is never printed. Sign in as owner A, then review products/variants, inventory and movement history, customer history, multi-item orders, expenses, dashboard/profit, forecast eligibility, segmentation, simulator, and the notification bell. Use the owner A account for the main walkthrough; staff A is same-store only.

Persistent demo loading is a local demonstration aid, not production readiness. ML/LLM release gates remain unchanged, and no customer outreach or autonomous action is enabled.
