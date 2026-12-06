# SellerOS production stabilization checkpoint

Date: 2026-12-06

Status: **BLOCKED_PENDING_OPERATOR_ACCESS**

## Scope and outcome

The production stabilization brief was compared with the accepted local release
at `0594a579b9b9304308153cffb0a500a7c541c067`. No new feature work or data
generation was started. The only confirmed source-level production defect was
the Render Blueprint disabling the approved deterministic forecast baseline;
`render.yaml` now enables that baseline while requiring protected provenance
configuration for any numerical result. Unqualified ML inference, customer
prediction and external LLM providers remain disabled.

The baseline flag alone does not make a forecast eligible. The server still
requires the exact protected synthetic store UUID, the complete SKU-to-product
UUID manifest, immutable delivery evidence and the configured history window.
Missing or mismatched evidence continues to return an honest unavailable state.

## Deployment access inspection

The execution environment contains no `RENDER_API_KEY`, Render service ID,
hosted `DATABASE_URL`, hosted database/operator credential, owner password or
authenticated browser session. Public endpoint DNS was also unavailable from
this runner during the checkpoint. Consequently, no hosted database identity,
backup, media hash, record count, authenticated API response, or post-deploy
revision could be verified in this run.

No secret, hosted row, credential, migration, seed, or deployment hook was
modified.

## Exact owner/operator access required

Provide the following through protected environment configuration or the
authorized Render operator session; do not paste values into chat or commit
them:

1. Render API access for the `selleros-api` and `selleros-frontend` services,
   or an operator session that can inspect deployment revisions and logs.
2. A temporary, least-privilege hosted PostgreSQL operator connection (or
   Render shell access) that can create a provider backup and run the guarded
   transactional synchronization.
3. The exact hosted database name/identity and the verified Rupkotha store UUID.
4. The protected exact SKU-to-product-UUID manifest for all 80 `RUP-SYN`
   products, plus the reviewed history start/end boundaries.
5. The privately configured owner/demo password or an owner-controlled
   authenticated browser session for end-to-end acceptance.

Once supplied, the safe sequence is: inspect identity, create a recoverable
backup, run a dry-run mapping, review counts and media hashes, execute the
idempotent transactional sync, set `SELLEROS_RUN_HOSTED_SEED=false`, deploy,
then perform authenticated browser and DB/API/UI reconciliation.

## Local evidence retained

The local `selleros_dev` snapshot remains unchanged and is documented in
`docs/testing/final-production-qa-report.md`. It contains 80 products, 85 image
rows, 120 variants, 400 customers, 2,301 orders, 4,586 order items, 8,479
status events, 160 stock units, 4,320 inventory movements and 279 expenses.
The 36 delivered unknown-cost snapshots remain unavailable by policy; no
synthetic historical cost assumptions were applied.

The prior local QA suite and public health evidence remain historical evidence,
not proof of hosted data parity or authenticated production functionality.

## Focused verification for this checkpoint

- `backend\\.venv\\Scripts\\python.exe backend\\manage.py test apps.forecast.tests.test_forecast_api --keepdb --verbosity 1`: **13/13 PASS** with the deterministic baseline enabled in the local process; the suite preserved its unavailable/provenance regression cases.
- `backend\\.venv\\Scripts\\python.exe backend\\manage.py check`: **PASS**.
- `git diff --check`: **PASS**.
- A production `check --deploy` with a deliberately non-production placeholder
  secret emitted Django's expected weak-secret warning; it was not treated as
  deployment acceptance. No hosted tests were counted.
