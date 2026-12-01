# SellerOS product demand training experiments

SML-09 trains genuine Python research models only on SML-02 synthetic feature rows. It does not create a live model artifact, inference endpoint, database record, or customer-facing forecast.

## Candidate models and selection

Each fictional store/product is trained separately. The experiment never pools tenant series. It compares:

- a regularized linear `Ridge` model with a train-fitted `StandardScaler`;
- a `HistGradientBoostingRegressor` tree candidate.

The bounded tuning grid uses two Ridge alphas and two tree leaf limits. Each candidate is fitted separately for every chronological validation fold. Feature scaling is fitted within the training partition only. Predictions are checked for shape and finiteness, then clipped to zero or above. They remain continuous estimates and are never rounded into transaction quantities.

The final seven-day holdout remains reserved for SML-10. Candidate selection uses validation MAE only. The selected candidate must beat both simple validation baselines; otherwise the report retains the best baseline. The baselines are the existing trailing-seven-day mean and seasonal-naive weekly history, calculated only from dates available before each feature origin.

## Scope and safeguards

The experiment records feature schema, model configuration, seed, fold row counts, validation metrics, and actual runtime in memory. No `joblib` model is written. An unseen store/product has no model and is explicitly unavailable. Synthetic results demonstrate pipeline behavior only and do not qualify a real SellerOS tenant forecast.

M5 remains unavailable until its terms/source approval. Public and synthetic datasets are never mixed.

## Local verification

```powershell
Push-Location backend
try {
    & ./.venv-ml/Scripts/python.exe -m unittest ml_research.tests.test_forecast_training -v
} finally {
    Pop-Location
}
```
