# SellerOS ML scope and decision register

SML-01, 29 November 2026. This record defines a proposed, governed ML extension to SellerOS. It does not replace the approved deterministic product, inventory, order, analytics, profit, segmentation, Assistant, or Advisor contracts. Recording a proposal below is not approval to collect data, train a model, call a provider, expose an inference endpoint, or activate a feature.

## 1. Verified starting position

The current application remains Python/Django/DRF/PostgreSQL with a React/Vite/TypeScript client. Existing analytics and profit services are deterministic and store-scoped. Customer segmentation is an explainable rules service, not clustering. The Assistant has store-scoped retrieval and validation but its provider policy fails closed; the Advisor is a foundation without a registered API. No trained model, model artifact, notebook, or ML-specific Python package is tracked or installed.

The forecast module contains a deterministic daily product-demand baseline. It uses delivered-order facts, evaluates chronological folds, and produces an estimate only when the caller supplies complete coverage and the series passes the current `forecast-v1-daily` gate: 56 complete days, 14 non-zero days, no duplicate delivery evidence, and no return-affected orders. This is baseline logic, not a trained ML model or a release-qualified forecast.

The approved prototype data rule remains synthetic-only for demo and evaluation. The checked local database has no order, order-item, or delivered-event history, so it cannot support valid SellerOS training or real-world ML evaluation.

## 2. Scope boundary and operating modes

| Mode | Permitted use | Prohibited use | Release state |
| --- | --- | --- | --- |
| Offline research | Isolated, reproducible synthetic data; approved benchmark data only after its separate approval; no seller database writes | Real customer data, external provider calls, automatic actions, live claims | Research-only |
| Synthetic demo | Reviewed fictional fixtures in a disposable test environment; deterministic workflow/evaluation evidence | Claims of real seller accuracy, persistent unapproved demo reset, provider activation | Demo-only |
| Live SellerOS | Existing deterministic, store-scoped features only | ML inference, trained artifacts, provider execution, pooled tenant training, automatic actions | No ML/AI feature is live-qualified |

The future ML programme must preserve current deterministic calculations as the source of truth. A trained model may explain or estimate only within a separately approved feature contract; it must not replace recorded sales, profit, stock, order, or authorization facts.

## 3. Decision register

Status meanings: **working rule** is an already approved project boundary; **proposed** is a design direction only; **[DECISION REQUIRED]** blocks the affected implementation.

| ID | Topic and current status | Owner | Evidence and alternatives | Effect / gate |
| --- | --- | --- | --- | --- |
| ML-DR-01 | **Working rule:** ML extension is additive; deterministic business logic remains authoritative. | Project owner and instructor/team reviewer | Existing analytics, profit, segmentation, Assistant and forecast modules; alternatives are replacing formulas with model output (rejected) or keeping ML research isolated (selected). | All SML tasks must reuse existing contracts and store checks. |
| ML-DR-02 | **Working rule:** demo and evaluation data are synthetic-only. | Project owner | Test-data policy and PLAN-06 data policy; alternatives are approved benchmark research or authorized seller history. | SML-02 may use isolated fictional research data. Real data is blocked. |
| ML-DR-03 | **[DECISION REQUIRED]:** authorize each public benchmark source, intended use, licence/terms review, local storage path and deletion policy. | Project owner plus instructor/team reviewer | Candidate sources in the ML master plan are UCI Online Retail II for customer research and M5 for demand research; both are research candidates, not current project data. | Blocks SML-03 acquisition and all benchmark-based training. |
| ML-DR-04 | **Working safety constraint:** data retrieval, features, artifacts and inference must remain store-scoped. Shared/pool training is not approved. | Project owner plus security reviewer | Existing store permission model and test isolation; alternatives are per-store artifacts or pooled/de-identified research. | Any cross-store aggregation/training blocks until explicit approval and leakage controls exist. |
| ML-DR-05 | **Working baseline contract:** product demand means daily delivered units for one store/product, next 7 days, under `forecast-v1-daily`. | Existing forecast contract owner; reviewer required for change | Forecast pipeline and eligibility policy; alternatives include weekly or aggregate forecasts. | Baseline may be tested only on eligible isolated data. It does not authorize SML-09 training or a user-facing API. |
| ML-DR-06 | **Approved, 29 November 2026:** customer snapshots use completed store-local cutoff day `T`, 365-day past-only purchase features, 30-day repeat target, 90-day inactivity-risk target, and 90-day fixed-horizon delivered-revenue target. | Project owner | Exact point-in-time `DELIVERED` status and delivery evidence required; cancelled/return-requested/returned/refunded excluded at the relevant cutoff. | Authorizes synthetic SML-14 labels. It does not authorize real customer ML, churn claims, or lifetime-value/profit claims. |
| ML-DR-07 | **[DECISION REQUIRED]:** set ML acceptance thresholds, holdout policy, error metrics, calibration/fairness checks where applicable, and human-review criteria. | Project owner and instructor/team reviewer | Forecast baseline currently calculates MAE/RMSE on chronological folds but no release threshold exists. | No candidate model can be called qualified or promoted. |
| ML-DR-08 | **Approved, 29 November 2026:** local synthetic-research artifacts use ignored `backend/var/ml-artifacts/`, signed JSON manifests and SHA-256 model hashes. Joblib is loaded only after trusted-path, HMAC, hash, provenance, expiry and compatibility verification. | Project owner | 30-day retention; explicit activation, rollback and deletion only; model binaries remain outside Git and web paths. | Authorizes SML-11 local research artifacts. It does not authorize a live API, production promotion or SML-36 registry release controls. |
| ML-DR-09 | **[DECISION REQUIRED]:** approve data retention, telemetry fields, redaction, monitoring access and deletion schedule. | Project owner plus privacy reviewer | Existing policy permits minimized synthetic evidence only; alternatives must not retain raw messages or cross-store data. | Blocks production-like monitoring and long-lived ML logs. |
| ML-DR-10 | **Working rule:** external LLM execution and spend remain disabled. | Project owner plus provider/privacy/budget reviewer | Provider policy and PLAN-06; alternatives are an approved backend-only provider or a clearly labelled unavailable state. | Blocks SML-31 onward provider activation. Assistant/Advisor must not fabricate output. |
| ML-DR-11 | **Approved for SML-24:** stateless fixed-volume scenario input accepts BDT selling price, unit cost, volume, discount, delivery cost and operating expense. It calculates revenue once after discount, cost, and estimated profit; it persists nothing and explicitly does not forecast demand. | Project owner | Deterministic arithmetic is reviewable and keeps actual business records unchanged; causal demand or price-elasticity claims are excluded. | Enables SML-24; production decision support still requires seller review. |
| ML-DR-12 | **Approved for SML-26:** a stockout is verified reconstructed available stock of zero at an as-of cutoff; the initial research horizon is seven calendar days. Missing stock snapshots, inbound quantities, supplier lead time, and lost-demand evidence are unknown, never zero. | Project owner | Only immutable ledger/current-balance reconciliation may reconstruct stock; M5/UCI do not establish SellerOS inventory or supplier facts. | SML-26 may audit read-only readiness. Current data have zero mature labels, so supervised work remains blocked. |
| ML-DR-13 | **Approved, 29 November 2026:** SML-15 may compare synthetic, per-store repeat-purchase classifiers against a historical-rate baseline with train/validation-only tuning and a single final chronological holdout. | Project owner | Evaluation includes PR-AUC, ROC-AUC when defined, precision, recall, F1, Brier score, and calibration. Class imbalance controls and point-in-time/purged snapshots are mandatory. | No operational customer-targeting threshold, customer action, API, UI score, or production promotion is approved. |
| ML-DR-14 | **Approved, 29 November 2026:** SML-16 may train synthetic, per-store 90-day inactivity-risk models using validation-derived diagnostic thresholds for research evaluation only. | Project owner | Compare rate/recency baselines, logistic regression and a bounded tree under chronological/purged cohorts; report classification, calibration, drift and error evidence. | Inactivity risk is not permanent churn. Operational targeting, outreach, pricing, restrictions, score API/UI and production promotion remain disabled. |
| ML-DR-15 | **Approved, 29 November 2026:** SML-17 may expose a store-authorized, clearly labelled synthetic research demonstration with genuine in-memory predictions for fictional subjects. | Project owner | The route trains only deterministic synthetic fixture models/baselines in process; it never reads or labels SellerOS customers. | `CUSTOMER_PREDICTION_ENABLED` remains false. The separate research-demo flag never authorizes live scores, targeting, outreach, or production claims. |
| ML-DR-16 | **Approved, 29 November 2026:** SML-18 reuses SML-14's 90-day fixed-horizon eligible delivered-revenue target in BDT. | Project owner | Zeros are valid; censored/missing-status outcomes are excluded; target is neither profit nor lifetime value. | Authorizes synthetic per-store research regression only; no value artifact, API/UI estimate, offer targeting or release claim. |
| ML-DR-17 | **Approved, 29 November 2026:** SML-19 may add SML-18's genuine fixed-horizon BDT estimate to the existing fictional-subject research demonstration. | Project owner | In-memory synthetic model/baseline output must declare BDT, 90-day target, identity, as-of, eligibility, provenance and limitations. | No real customer value API, lifetime/profit claim, targeting, artifact promotion, or production release is approved. |
| ML-DR-18 | **Approved, 29 November 2026:** SML-20 may evaluate per-store synthetic RFM K-Means candidates for k=2,3,4 using train-only transforms/scaling and neutral IDs. | Project owner | Select only stable, nondegenerate, sufficiently supported clusters with silhouette, Davies–Bouldin, seed and temporal evidence. | `segment-v1` remains authoritative; no cluster names, live assignments, API/UI, targeting or production release is approved. |
| ML-DR-19 | **Approved, 29 November 2026:** SML-21 may expose selected synthetic RFM research groups as neutral exploratory labels A–D with profiles and evaluation evidence. | Project owner | Mapping is stable only within the displayed model version and derives from current centroids; no cross-retrain equivalence is claimed. | `segment-v1` remains authoritative; no real-customer assignment, targeting, pricing, outreach or production activation is approved. |
| ML-DR-20 | **Approved, 29 November 2026:** SML-22 forecasts synthetic next-seven-day BDT delivered net sales before reversals using immutable-origin inputs only. | Project owner | No currency conversion, future discount/price leakage, return-reversal attribution forecast, profit or accounting claim. | Research-only; live deterministic revenue remains authoritative and inference stays disabled. |
| ML-DR-21 | **Approved, 29 November 2026:** SML-23 uses only point-in-time known synthetic cost/delivery/expense inputs; missing components make projected profit incomplete. Standing authorization covers remaining research-level SML decisions while production gates remain intact. | Project owner | Discounts remain inside forecast net revenue and are never deducted twice. | No guessed margins, live production activation or autonomous financial action. |
| ML-DR-22 | **Approved, 29 November 2026:** SML-25 may reuse only a fresh, eligible, server-validated `forecast-v1-daily` seven-day deterministic baseline as an editable scenario-volume assumption. | Project owner | Product/store scope, policy version, horizon, freshness, provenance and availability are server-checked; an unavailable forecast falls back to seller-entered manual volume. | Price/cost changes retain the selected volume. No elasticity, live ML inference, persistence, purchase, pricing, stock, or automated action is authorized. |
| ML-DR-23 | **Approved for SML-27:** deterministic seven-day days-of-cover may combine verified as-of stock, an eligible fresh `forecast-v1-daily` estimate, explicitly known inbound supply, and an optional known lead time. | Project owner | The result is coverage arithmetic only; absent inbound/lead-time evidence is unknown and stockout-censored sales prevent lost-demand inference. | No stockout probability, classifier, reorder/procurement recommendation, or automated inventory action. Current zero mature labels require deterministic-only output. |
| ML-DR-24 | **Approved for SML-28:** authenticated inventory insight may display actual stock separately from read-only deterministic evidence and explicit data gaps. | Project owner | Store isolation, existing low-stock rules, the seven-day horizon, no live model, and null probability are required. | Human review only; no write, supplier contact, replenishment, or production-model activation. |
| ML-DR-25 | **Approved for SML-29:** use only isolated synthetic invoice baskets to compare popularity and item-item co-occurrence basket completion with chronological holdout. | Project owner | UCI/public data and SKU mapping are not approved; cancellations/returns are excluded, catalog constraints and cold start are explicit. | Research-only metrics; no SellerOS product recommendation, API/UI ranking, pricing, or automated action. |
| ML-DR-26 | **Approved for SML-30:** an authenticated seller may review a deterministic fallback ranking only when their own delivered order lines map directly to active, positive-stock SellerOS catalogue products by store-owned product UUID. | Project owner | A qualified in-domain artifact is absent, so the fallback ranks delivered units, then delivered order count, then case-insensitive name/UUID. It returns unavailable for no qualifying evidence or candidates. | It is not synthetic SML-29 output, purchase-intent prediction, causal lift claim, customer-facing suggestion, cart change, message, pricing, discount, or automated action. |
| ML-DR-27 | **Approved for SML-31:** the exact runtime LLM provider/model is none; only an in-memory synthetic test `Mock` transport is allowed. | Project owner | No external transfer, DPA, credentials, SDK, spend, retry, fallback, or live generation. Assistant remains 10/hour, with a two-second context deadline and zero provider timeout/cost. | Feature flags remain off. Future provider activation requires separate provider/privacy/budget/retention approval and deletion enforcement. |
| ML-DR-28 | **Approved for SML-32:** internally test the complete grounded-draft path only with the SML-31 synthetic `Mock` transport and evidence-bound renderer. | Project owner | Raw mock output is discarded after structured validation; visible claims/citations derive solely from current scoped facts. Current stock is queried per request with no async context cache. | The authenticated endpoint/UI remain disabled for generation. No external provider, real data, send action, or production quality claim is authorized. |
| ML-DR-29 | **Approved for SML-33:** use a versioned synthetic offline-mock safety evaluator with explicit denominators and no automatic promotion. | Project owner | Observed mock metrics can gate only a negative recommendation; human worksheet remains pending and no provider/budget/retention activation exists. | Provider activation is rejected until separately approved evidence and human review exist. |
| ML-DR-30 | **Approved for SML-34:** expose authenticated, store-scoped deterministic advisor templates from existing sales, profit, product, and inventory services. | Project owner | Fixed templates retain source evidence, dates, warnings, and limitations; provider execution remains disabled. | The public advisor API/UI cannot call a provider, accept free text, forecast, recommend, or mutate data. |
| ML-DR-31 | **Approved for SML-35:** keep the Advisor provider disabled after fixed synthetic quality/safety evaluation. | Project owner | Nine deterministic/mock-only scenarios met their fixed evaluator checks, but there is no live provider review or human usefulness evidence. | Provider activation is rejected; SML-35 is safety evidence only, not release qualification. |
| ML-DR-32 | **Approved for SML-36:** use a signed local registry only for verified synthetic-research forecast artifacts and explicit local research activation/rollback/deactivation. | Project owner | Registry records verified metadata but never raw data/model payloads; current artifacts remain research-only and live release resolution fails closed. | No model is live-qualified, no inference flag changes, and a future release still requires ML-DR-07 plus independent governance evidence. |
| ML-DR-33 | **Approved for SML-37:** use bounded, in-memory, aggregate-only synthetic-research monitoring with HMAC-scoped tenant partitions and explicit local review. | Project owner | It records rates, data completeness, local latency, delayed aggregate error and allowlisted histogram PSI only; raw IDs, text, feature values, predictions and actuals are discarded. | No durable telemetry, external alerts, automatic retraining, activation, outreach, or production monitoring is authorized. Future durable/live observability still requires ML-DR-09 privacy and retention approval. |
| ML-DR-34 | **Approved for SML-39:** consolidate only executed synthetic research evidence and reproducibility instructions into capstone model cards. | Project owner | The report links existing experiments, fixed seeds, safety gates and documented limitations without creating a dataset, artifact, screenshot, or new runtime feature. | It is documentation evidence only; ML-DR-07 and ML-DR-09 still block live release. |
| ML-DR-35 | **SML-40 release review decision:** no SellerOS ML feature is live-qualified; retain safe defaults and synthetic-demo/research labels. | Project owner | Review at commit `86051e8` found synthetic-only evidence, disabled live flags, no approved real/public data, unresolved ML-DR-03/07/09 gates and no durable live telemetry. | Blocks activation, deployment claims and automated actions until the documented manual activation gate is fully approved and evidenced. |

## 4. Proposed feature flags and release controls

These are design names only; no runtime setting is created by SML-01.

| Proposed control | Default | Purpose |
| --- | --- | --- |
| `forecast_baseline_api_enabled` | `false` | Separates existing internal baseline code from an exposed forecast response. |
| `forecast_ml_inference_enabled` | `false` | Prevents trained demand-model loading until artifact and evaluation gates pass. |
| `customer_prediction_enabled` | `false` | Prevents repeat, churn, or value scores before approved labels and evaluation. |
| `scenario_simulator_enabled` | `false` | Prevents scenario claims until deterministic inputs/formula are approved. |
| `assistant_provider_execution_enabled` | `false` | Preserves the current provider-disabled Assistant state. |
| `advisor_provider_execution_enabled` | `false` | Prevents a future Advisor provider call without the same governance review. |

Activation must be explicit, operator-controlled, store-authorized where relevant, reversible, and backed by a verified artifact/version. No flag may enable an autonomous write, message send, price change, inventory change, or provider fallback.

## 5. Approved SML-11 artifact controls

Artifacts are local, synthetic-research-only records. The repository writes each model under its immutable store/product UUID path and never accepts an artifact path or joblib upload from a request. A signed manifest records the model ID/version, feature schema, training cutoff, provenance, dataset fingerprint, dependency versions, evaluation evidence, artifact hash and UTC expiry. The HMAC signing key is private local configuration and must be at least 32 bytes; an unsigned, changed, expired, incompatible, symlinked or out-of-root file is rejected before deserialization.

The artifact retention period is 30 days. Persisting an artifact does not activate it. An operator must explicitly activate or roll back to a verified artifact ID; an active artifact cannot be deleted until another artifact is activated. Artifact files are ignored by Git, are not served by Django, and are deleted only by the explicit local command. `forecast_ml_inference_enabled` remains false by default. SML-11 supports local synthetic research inference and deterministic baseline fallback only; ML-DR-07 still blocks qualification or production activation.

## 6. Approved SML-12 forecast transport contract

`GET /api/v1/forecasts/products/{product_id}/?as_of=YYYY-MM-DD` is authenticated and resolves the sole authorized store on the server. It accepts no store, model, artifact, feature, or synthetic/live selector. `as_of` must be a completed store-local day before today, preventing same-day future-event leakage. A foreign or missing product receives the normal indistinguishable 404 response.

The response is read-only and always declares the seven-day horizon, observed-history coverage state, eligibility, source/model metadata, warnings, and null interval. It returns numbers only when server-prepared history is complete, the established forecast-v1 gate passes, and the separately disabled deterministic-baseline API flag is explicitly enabled. Current order-ledger coverage remains unknown by approval; it is never inferred from missing orders or zero-filled dates. Synthetic research artifacts are never used for seller responses and are labelled unavailable. No route creates stock, purchases, messages, or other business action.

## 7. Approved SML-13 aggregate-sales research contract

Aggregate sales means total delivered units for the next seven completed store-local calendar days, not revenue, profit, order count, stock demand, or a business action. Research compares a direct store-level Ridge regression and direct deterministic baselines against a bottom-up sum of eligible product seasonal-naive forecasts using identical chronological validation dates. MAE, RMSE, and zero-safe WAPE are reported only for the same store and evaluation rows.

Every product series is required for a complete bottom-up aggregate. Unknown coverage, any failed product eligibility gate, misaligned calendars, or an excluded product blocks the aggregate result; a partial sum is never labelled a store forecast. Synthetic research selection is not release qualification. ML-DR-07 still blocks a live aggregate model, artifact promotion, API route, or UI chart.

## 8. Approved SML-14 customer-label contract

Features are reconstructed only from information available at the end of completed store-local day `T`. The research population contains customers with at least one eligible prior purchase. A purchase is a recorded delivery whose status as of the relevant cutoff is exactly `DELIVERED`; later status changes never alter earlier snapshot features. A 30-day repeat label is any eligible delivery in `(T, T+30]`. A 90-day inactivity-risk label is no eligible delivery in `(T, T+90]`. Fixed-horizon customer value is the already prepared delivered-revenue snapshot total in `(T, T+90]`; it is neither lifetime value nor profit.

Feature coverage must include the prior 365 days and outcome coverage must include the complete future 90 days. Missing/reconstructed-unsafe status history, incomplete coverage, or censored future windows exclude the snapshot with a reason code. Split boundaries purge 90-day outcome overlap between train, validation, and test. Only synthetic research records with store/customer identifiers and delivery timing/value are accepted; no name, email, phone, address, or sensitive inference is included. Existing rule-based segmentation remains unchanged.

## 9. Dependency graph and reuse boundary

```text
SML-01
  -> SML-02 isolated synthetic historical data
  -> SML-04 reproducible ML environment
  -> SML-05 data adapters and quality audit
  -> SML-06 temporal evaluation harness
  -> SML-07 forecast contract/baseline validation
  -> SML-08 feature engineering
  -> SML-09 training
  -> SML-10 qualification
  -> SML-11 governed artifact/inference
  -> SML-12 API and UI

SML-01 -> SML-03 benchmark approval -> public-data research branches only
SML-01 -> SML-14 customer labels -> SML-15/16/18 customer research
SML-01 -> SML-20 RFM research -> SML-21 optional ML segmentation
SML-01 -> SML-31 provider approval -> SML-32/34 grounded generative features
SML-11 + qualified artifacts -> SML-36 registry -> SML-37 monitoring -> SML-38 to SML-40 release evidence
```

Existing original-task work is reused rather than replaced: forecast eligibility/baseline work informs SML-07; deterministic sales/profit/inventory/customer services inform later feature builders; segmentation rules remain the current explainable implementation; Assistant and Advisor safety contracts inform SML-31 through SML-35. The original task IDs and their data/API contracts remain authoritative when they conflict with this proposed ML track.

## 10. Approved SML-15 repeat-purchase research policy

Repeat-purchase research uses only SML-14 synthetic snapshots and trains each fictional store independently. Candidate selection is performed on the chronological validation cohort, after which the selected classifier is retrained on the pre-test cohort and evaluated once on the final chronological holdout. A historical repeat-rate baseline, class-balanced logistic regression, and a bounded decision tree are compared. Ranking/calibration evidence is reported only when its class support permits it; one-class or incomplete cohorts abstain.

No cost-based seller-review threshold has been approved. A validation F1-maximizing diagnostic cutoff may appear solely with offline evaluation metrics; it must not be persisted, exposed, or used to target a customer. SML-11 governance permits only a non-persisted research manifest at this stage. The future customer artifact/API path remains blocked by ML-DR-07 qualification criteria and separate SML-17 approval.

## 11. Approved SML-16 inactivity-risk research policy

Inactivity-risk research predicts the approved 90-day no-eligible-purchase outcome from SML-14 snapshots. It is not permanent churn and never replaces the currently inactive rule-based segment. Each synthetic store is trained and evaluated separately. Research compares inactivity-rate and train-fitted recency baselines with class-balanced logistic and bounded-tree candidates; validation-only selection precedes a single final chronological holdout.

The validation F1-maximizing cutoff is diagnostic evidence only. Evaluation must include PR-AUC, ROC-AUC where defined, precision, recall, F1, Brier score, calibration, period drift and a confusion matrix. Outputs explain feature associations rather than causes. No operational threshold, customer outreach, price/restriction action, API, UI score, binary artifact or production claim is approved.

## 12. Approved SML-17 synthetic integration policy

The customer-prediction research demo is a read-only authenticated store route that uses the authorized store only to bind an isolated deterministic synthetic fixture. It returns generic fictional subjects, never actual customer IDs, names, profiles, contacts, orders, segments, or customer-derived scores. Each request trains/evaluates the approved in-memory synthetic methods and returns only an explicitly unqualified research estimate with model/baseline identity, horizon, provenance, eligibility, fixture freshness and limitations.

Live customer prediction remains disabled by `CUSTOMER_PREDICTION_ENABLED=false`. The separately configured `CUSTOMER_PREDICTION_RESEARCH_DEMO_ENABLED` may enable the labelled local demonstration; it never grants live inference, artifact promotion, automated outreach, targeting, price/restriction action, or a real-world performance claim. Larger noisy approved data, independent evaluation, generic signed customer artifacts, calibration and ML-DR-07 qualification are required before any release decision.

## 13. SML-01 verification record

On 29 November 2026, the focused Django system check passed. The following isolated test command created and destroyed only the configured disposable PostgreSQL `test_...` database:

```powershell
& backend/.venv/Scripts/python.exe backend/manage.py test apps.forecast.tests apps.analytics.tests tests.test_forecast_eligibility_policy --settings=config.settings.local --verbosity 1 --noinput
```

Result: **21 tests passed**. The reviewed scope includes chronological forecast baseline behavior, forecast eligibility policy, sales aggregation, dashboard composition, product performance, and query-budget tests. No dataset was downloaded, no dependency was installed, no model was trained, no external provider was called, and no seller database record was changed.

## 14. Next dependency

The next sequential task is **SML-02 — Build isolated synthetic historical sales dataset**. It may begin only after this register is reviewed and the team confirms the synthetic-research scope. SML-03, provider activation, public-data acquisition, live-model work, and any feature whose register item remains unresolved stay blocked.
