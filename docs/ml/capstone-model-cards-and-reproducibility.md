# SellerOS capstone ML model cards and reproducibility

This report consolidates executed SellerOS ML research evidence. Every dataset and metric below is synthetic research evidence, not seller performance, live-model accuracy, or production qualification. No external dataset was acquired: M5 and UCI remain blocked pending ML-DR-03 review. No customer identifiers, artifacts, generated datasets, credentials, or provider output are committed.

## Research inventory

| Feature | Target and inputs | Method and split | Observed evidence | Release state |
| --- | --- | --- | --- | --- |
| Product demand | Seven-day daily delivered units; past-only lags, rolling statistics and calendar features | Per-store/product Ridge and histogram-gradient candidates against trailing/seasonal baselines; chronological validation then final holdout | 15 eligible series; mean selected holdout MAE 0.783925; 14/15 selected strategies beat at least one baseline | Research-only; no calibrated intervals or live artifact |
| Repeat purchase | Eligible delivery within 30 days; purchase count, delivered revenue, recency | Per-store rate baseline, class-balanced logistic and bounded tree; chronological/purged cohorts | Two-store fixture produces valid bounded scores and both-class holdout metrics | Research-only; no operational threshold or targeting |
| Inactivity risk | No eligible delivery in 90 days; same past-only purchase features | Rate/recency baseline, logistic and tree; validation selection then final holdout | Recency baseline retained: PR-AUC/ROC-AUC/precision/recall/F1 1.0; Brier/ECE 0.0; rate baseline PR-AUC/ROC-AUC/Brier 0.5/0.5/0.25 | Research-only; inactivity is not churn |
| Customer value | 90-day eligible delivered BDT revenue; purchase count, revenue, recency | Mean/median/spend-rate baselines, Ridge, histogram-gradient regression; chronological/purged cohorts | Deterministic tests cover valid zeros and nonnegative outputs; no aggregate metric is claimed outside the fixture | Research-only; not profit or lifetime value |
| RFM clustering | Past-only recency, frequency, delivered BDT revenue | Train-fitted `log1p`/scaler; K-Means k=2,3,4 with stability checks | k=4 selected; silhouette 0.52465; Davies-Bouldin 0.65376; seed/temporal ARI 1.0 | Exploratory only; `segment-v1` remains authoritative |
| Revenue and profit | Seven-day delivered net BDT revenue; origin-known cost/delivery/expense for profit | Seasonal-naive, Ridge, tree and quantity-price research comparison; chronological backtest/holdout | Chart-ready synthetic holdout results are generated; missing cost/expense stays incomplete | Research-only; not accounting, cash flow or tax |
| Stockout/recommendation | Verified stock/demand readiness; isolated invoice baskets | Deterministic availability plus synthetic basket research | Stockout labels are unavailable; basket fixture popularity/co-occurrence tie at precision@2 0.50, recall@2 1.00, NDCG@2 0.8155 | No stockout classifier; live recommendations use deterministic fallback only |

Detailed method cards remain the authoritative evidence: `product-demand-model-card.md`, `repeat-purchase-model-card.md`, `inactivity-risk-model-card.md`, `fixed-horizon-customer-value-model-card.md`, `rfm-clustering-model-card.md`, `revenue-forecast-model-card.md`, `future-profit-model-card.md`, `stockout-risk.md`, and `product-recommendations.md`.

## Reproducibility and architecture

Synthetic daily fixtures use a versioned generator, fixed seed, SHA-256 fingerprint, explicit unknown-versus-zero coverage, and per-store/product UUID separation. Customer snapshots use point-in-time delivery status with chronological 365-day feature and 30/90-day outcome windows; censored or unsafe snapshots are excluded. Training uses chronological validation/holdout splits, train-only preprocessing, bounded candidates and fixed seeds. Research artifacts are local, signed, store/product-bound joblib files with 30-day expiry; registry activation is explicit and never live-qualified.

```powershell
Push-Location backend
try {
  & ./.venv-ml/Scripts/python.exe -m unittest discover -s ml_research/tests -v
  & ./.venv-ml/Scripts/python.exe -m pip check
  & ./.venv/Scripts/python.exe manage.py test apps.forecast.tests apps.assistant.tests apps.ai.providers.tests --settings=config.settings.local --verbosity 1 --noinput
} finally { Pop-Location }
Push-Location frontend
try { npm run typecheck; node tests/run-api-tests.cjs; npm run build } finally { Pop-Location }
```

The architecture is: synthetic fixture or authorized future source → validated adapter → point-in-time features → chronological research training/evaluation → signed research artifact/registry → fail-closed inference/API state → clearly labelled React evidence. Deterministic SellerOS sales, profit, inventory and segmentation remain authoritative throughout.

## Demonstration and unavailable state

1. Run the backend and frontend with feature flags at their safe defaults.
2. Sign in with a synthetic test account; review Forecast's unavailable state when coverage is unknown and its deterministic baseline only when the test-safe baseline gate is explicitly enabled.
3. Review Customer research predictions and exploratory clusters only as labelled fictional synthetic demonstrations.
4. Demonstrate failure safety with an expired/tampered artifact or foreign-store identifier: the system returns a fallback/unavailable state without cross-store data.
5. For local research rollback, use the private signed registry command to select a prior verified research artifact or deactivate it. Never use this as a live release procedure.

## Limits, monitoring and release decision

Synthetic separation, small deterministic fixtures, unavailable real history, absent independent seller validation, missing calibrated intervals, and no approved live telemetry mean no model is production-ready. ML-DR-07 blocks live qualification; ML-DR-09 blocks durable/live telemetry; provider execution is disabled. Monitoring retains bounded aggregate in-memory telemetry only and cannot retrain, alert externally, activate a model, or contact a customer. SML-36 rollback/deactivation and SML-37 review codes are safety controls, not proof of readiness.

**Capstone decision:** retain deterministic store-scoped features and labelled synthetic research demonstrations. Do not activate a model, automate an action, or claim business impact until independent approved data, qualification thresholds, privacy/retention controls, human review, rollback ownership and release evidence are completed.
