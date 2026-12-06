# SellerOS demo deployment

This guide describes the public synthetic-data showcase deployment. It is not
a production release: live ML qualification remains disabled, the database
contains only fictional Rupkotha records, and hosted services may sleep or
enforce free-tier limits.

## Architecture

The repository includes a Render Blueprint (`render.yaml`) with:

- a Python/Gunicorn Django API (`selleros-api`);
- a persistent Render PostgreSQL database (`selleros-db`); and
- a Vite static site (`selleros-frontend`) that builds against the API host.

Render's Blueprint flow creates the resources from the `main` branch. The API
uses `config.settings.production`, `DATABASE_URL`, HTTPS proxy settings, and a
strict frontend-origin CORS allow-list. The frontend contains only the public
`VITE_API_BASE_URL`; no secret is bundled into the browser build.

## First deployment

1. In Render, choose **New → Blueprint**, connect `Idba1/SellerOS`, and select
   `main`.
2. Apply the Blueprint. If the workspace does not offer the declared `free`
   plans, select the smallest available plans and review any billing prompt
   before confirming.
3. In the `selleros-api` environment, set `SELLEROS_CORS_ALLOWED_ORIGINS` and
   `PASSWORD_RESET_FRONTEND_URL` to the final static-site HTTPS origin if the
   generated hostname differs from `selleros-frontend.onrender.com`.
4. Set `RUPKOTHA_SEED_PASSWORD` in the Render secret environment editor. Use a
   new 12+ character demo password; never commit or paste it into chat.
5. Set `FORECAST_BASELINE_API_ENABLED=true` only for the verified synthetic
   demonstration. Configure the protected `SELLEROS_SYNTHETIC_DEMO_STORE_ID`,
   `SELLEROS_SYNTHETIC_DEMO_OWNER_EMAIL`, and complete
   `SELLEROS_SYNTHETIC_DEMO_PRODUCT_IDS` JSON manifest. The deterministic
   baseline remains fail-closed until every immutable provenance check passes.
6. Confirm the API health endpoint (`/health/`) returns `{"status":"ok"}` and
   `/ready/` reports database readiness.
7. From the API service shell, run the one-time, additive seed:

   ```bash
   cd backend
   python manage.py seed_rupkotha_data --hosted-demo --confirm-rupkotha
   ```

   The command requires `SELLEROS_DEPLOYMENT_DEMO=true`, an exact
   `SELLEROS_RUPKOTHA_DATABASE_NAME` match, and never deletes or resets rows.
   It creates only `RUP-SYN` synthetic records for Monira Islam's Rupkotha
   workspace.

## Release identity verification

Every accepted deployment should be checked by release identity, not only by
the dashboard UI. The API exposes a safe, cache-disabled `GET /version/` JSON
response containing `service` and the provider commit SHA. The static frontend
publishes the matching `GET /version.json` file. Both values are sourced from
the Render build/runtime commit and fall back to `unknown` when the provider
does not supply a valid SHA. They never include credentials, API origins,
store UUIDs or business records. Compare both endpoints with the intended Git
commit before claiming release parity.

## Verification checklist

- Open the static-site URL and sign in with `moniraislam793@gmail.com` and the
  privately configured demo password.
- Refresh `/`, `/products`, `/inventory`, `/customers`, `/orders`,
  `/expenses`, `/analytics`, `/profit`, `/segments`, `/forecast`,
  `/simulator`, `/assistant`, `/advisor`, and `/notifications`.
- Confirm API requests use the hosted HTTPS origin, not localhost, and that
  browser console/network logs contain no CORS or mixed-content failures.
- Confirm sign-out removes the token and a later refresh returns to login.
- Check the service logs for migrations, health checks, and safe error messages;
  never copy secret values into tickets or screenshots.

## Redeploy, backup, and recovery

Push verified changes to `main`; Render redeploys the linked services. Run
migrations through the API service's deploy/start workflow only. Before any
schema change, create a provider database backup/snapshot and record the
current commit. To recover, redeploy the last verified commit and restore the
provider snapshot through Render's database controls. Do not run reset,
truncate, or local-only seed commands against the hosted database.

## Limitations

Render free resources can sleep, have bounded storage/compute, and may change
their retention or quota policies. The showcase therefore has no uptime or
performance guarantee. `RUP-SYN` data is fictional; analytics are suitable for
demonstration only. Forecast/customer ML live-release flags and external LLM
providers remain disabled.

## Final QA checkpoint (2026-12-06)

The public services currently respond at selleros-frontend.onrender.com and
selleros-api-kbc3.onrender.com; /health/ and /ready/ passed after a normal
cold start, and unauthenticated store access correctly returns 401. The final
owner-authorized deployment batch could not complete hosted data synchronization
or authenticated acceptance because no Render operator/database credential or
owner test session was available to Codex. Do not run the seed or synchronization
command until the exact hosted database identity is inspected, a recoverable
backup exists, and a transactional dry-run mapping has been reviewed. The
current local Rupkotha counts are recorded in
docs/testing/final-production-qa-report.md; they are not hosted counts.

The verified code was fast-forwarded to origin/main at
880b599489cee4733f60ba8b32e92a041a20b8dd (functional/test payload
5efaa4889c5adafd6b797c19325889617498bc22). Public health checks passed after
the resulting service cold start. This confirms Git integration and endpoint
availability, not hosted Rupkotha data synchronization or authenticated
feature acceptance.
