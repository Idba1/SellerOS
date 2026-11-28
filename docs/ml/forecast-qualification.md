# SellerOS demand forecast qualification

SML-10 freezes the validation-selected strategy from SML-09 and scores its final chronological holdout once. The holdout must not be used for tuning. The result remains research-only because ML-DR-07 has no approved acceptance threshold.

## Qualification method

Every eligible synthetic store/product is evaluated separately. The selected Ridge, tree, or retained baseline is retrained using only rows before its final holdout. The holdout contains the latest seven target dates that each have all seven direct-horizon rows; this prevents end-of-history partial horizons from biasing either method. It reports MAE, RMSE, WAPE, MASE, signed bias, per-horizon errors, actual holdout volume, and deltas against both simple baselines. MASE uses the pre-holdout seven-day seasonal scale; WAPE/MASE explicitly report undefined zero-denominator cases.

The cohort is aligned: candidate and both baselines score identical holdout rows from the same store/product. Ineligible and cold-start series remain listed as exclusions. Synthetic and public data are never mixed; public qualification count is zero until source approval.

No interval or confidence percentage is reported because residual calibration is not implemented. No model artifact, endpoint, UI, or promotion is created. The model card conclusion is therefore: intended use is offline synthetic pipeline research; live tenant forecasting is prohibited pending real governed evidence, approved threshold, artifact controls, and release review.

Run the focused check:

```powershell
Push-Location backend
try {
    & ./.venv-ml/Scripts/python.exe -m unittest ml_research.tests.test_forecast_qualification -v
} finally {
    Pop-Location
}
```
