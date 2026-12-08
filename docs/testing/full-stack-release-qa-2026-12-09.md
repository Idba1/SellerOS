# SellerOS full-stack release QA — 2026-12-09

## Scope

This run covered the current `main` release path, local Django/React runtime,
the supported browser smoke routes, and public Render release health. It did
not reset or reseed the local database, upload a database dump, or mutate a
hosted database.

## Corrective change

The authenticated forecast smoke run exposed a real React warning: duplicate
keys were produced when an eligibility reason also appeared in the warnings
list. `frontend/src/forecast/Forecast.tsx` now renders the combined diagnostic
list with a stable reason-plus-index key. Forecast eligibility and production
ML safety rules are unchanged.

## Local evidence

- Django: `backend\\.venv\\Scripts\\python.exe manage.py check` PASS;
  `manage.py migrate --plan` reports no pending operations; `manage.py test
  apps core --keepdb` **309/309 PASS**.
- Research environment: `.venv-ml\\Scripts\\python.exe -m unittest
  ml_research.tests.test_environment_smoke` **1/1 PASS**. The ML environment
  intentionally does not contain Django; no Django test was claimed there.
- Frontend: API contracts **8/8 PASS**, typecheck PASS, production build PASS,
  and `git diff --check` PASS. Vite emitted only the existing large-chunk
  advisory (>500 kB); the build completed successfully.
- Browser smoke: **10/10 PASS** — authentication, dashboard, customers,
  expenses, forecast, inventory, orders, products, application shell and store
  profile. Checks include signed-out protections, mocked authenticated CRUD
  contracts, detail views, responsive widths (375/768/1280/1440/1920 where
  applicable), mobile navigation, browser history and console-error filtering
  that keeps expected 401/404 responses explicit.

## Local database identity and counts

Read-only ORM verification selected account `moniraislam793@gmail.com`, store
`Rupkotha`, UUID `174435ed-28a8-4a96-ae4b-a049e21d5875`, database `selleros_dev`.
The observed store-scoped counts were: 82 products, 87 product images, 120
variants, 401 customers, 2,303 orders, 4,588 order items, 8,487 order status
events, 162 stock units, 4,326 inventory movements, 280 expenses and 16
notification events. This query was read-only; no records changed.

## Hosted release boundary

Before this run, both public Render services served release
`89cd3659d1fd9ec151c690e0055a031fc12b3543`. The API `/health/` and `/ready/`
endpoints returned HTTP 200; readiness reported `app=ok` and
`database=ok`. The frontend `version.json` matched the same release. The
guarded hosted-seed operator switch and a protected hosted database connection
were not available to this run, so no raw database upload or unverified hosted
sync was attempted. A hosted authenticated owner session was also unavailable;
hosted DB/API/UI numerical reconciliation is therefore not claimed.

## Evidence paths

- `docs/testing/full-stack-release-qa-2026-12-09.md` (this report)
- `frontend/tests/*-smoke.cjs`
- `frontend/src/forecast/Forecast.tsx`

## Final main deployment and guarded hosted synchronization

After the local QA evidence above, `7522adaf8c4d847ec884256a950355aded72ff28`
was deployed to both public Render services. The API's guarded deployment
`dep-dcc82bifngtc73dr4eg0` ran the authorized hosted command and provider logs
reported: **82 products, 120 variants, 401 customers, 2,000 orders, 4,008
items, 250 expenses, 3,760 movements and 6 notifications** for the targeted
Rupkotha demo. This was an idempotent application-level seed; no PostgreSQL
dump was uploaded and no unrelated store was targeted.

The first environment cleanup attempt (`dep-dcc83tnlk1mc73906d20`) retained the
masked switch value and therefore repeated the same idempotent seed. The value
was then explicitly revealed, changed to `false`, and saved. Final cleanup
deployment `dep-dcc85s6tlv9c73bvv430` succeeded; its startup log shows
migrations with **no seed output**, followed by Gunicorn becoming live.

Final public checks: frontend `version.json` and API `/version/` both report
`7522adaf8c4d847ec884256a950355aded72ff28`; API `/health/` and `/ready/`
return HTTP 200, with readiness `app=ok` and `database=ok`. Direct hosted SQL
reconciliation and authenticated owner UI workflows remain unclaimed because
the private demo password/DB console was not available. The provider seed log
is the only hosted data evidence.
