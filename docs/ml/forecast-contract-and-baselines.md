# SellerOS forecast contract and baseline validation

SML-07 validates the existing deterministic daily product-demand baseline. It does not train a model, enable a forecast API, write SellerOS data, or claim production accuracy.

## Approved v1 contract

`forecast-v1-daily` means the next **seven calendar days** of observed delivered units for one authorized store/product. Delivered units are a sales proxy; they are not unconstrained customer demand, lost demand, returns-adjusted demand, inventory demand, or a supplier forecast.

The existing eligibility gate remains unchanged:

- at least 56 complete daily observations;
- at least 14 non-zero observation days;
- known complete coverage; and
- no duplicate-delivery evidence or return-affected orders.

All-zero series are therefore unavailable, even when their date coverage is complete. Missing/unknown coverage is never converted to known zero demand.

## Horizon governance

Only the already approved seven-day horizon is implemented and evaluated. Fourteen- and thirty-day horizons are proposals for a later owner/instructor decision; they have no baseline run, API response, artifact, or UI claim in this task. The seven-day seasonal-naive method needs only the last seven training values, so it makes one direct weekly prediction and does not recursively consume future actual values.

## Validation-only baseline comparison

The adapter accepts only SML-02/05 synthetic manifests. It converts each fictional store/product series into the same pure daily-demand contract used by the Django pipeline, keeps coverage flags, and assigns a research-only sparse/dense stratum using the SML-05 non-zero ratio boundary (`< 20%` is sparse).

For eligible series, the harness evaluates both existing methods over bounded rolling-origin validation folds:

- `trailing_7_day_mean` repeats the mean of the preceding seven training days;
- `seasonal_naive_7_day` repeats the preceding weekly pattern.

The latest seven-day final holdout remains unscored and unavailable to method selection. A per-series method is selected only from validation MAE; an MAE tie remains with `trailing_7_day_mean`, matching the existing pipeline. Reports stratify series counts and validation metrics by sparse/dense series. Sparse or ineligible series are counted but not forced into an unsupported forecast.

Metrics are MAE, RMSE, bias (`prediction - actual`), MASE, and WAPE. MASE is undefined if any fold has a zero/missing seven-day seasonal training scale. WAPE is undefined when the validation actual total is zero. MAPE/sMAPE conventions come from the SML-06 harness.

M5 is not read, downloaded, or evaluated: its terms/source approval remains blocked. Any future benchmark result must remain separate from SellerOS seller-performance claims.

## Local verification

```powershell
Push-Location backend
try {
    & ./.venv-ml/Scripts/python.exe -m unittest ml_research.tests.test_forecast_baselines -v
    & ./.venv/Scripts/python.exe manage.py test apps.forecast.tests --settings=config.settings.local --noinput
} finally {
    Pop-Location
}
```

Release thresholds and model promotion remain governed by ML-DR-07. Artifact/inference approval remains governed by ML-DR-08.
