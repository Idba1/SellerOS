# SellerOS temporal evaluation and experiment harness

SML-06 provides reusable offline research controls for time-aware model comparison. It does not train a model, expose an API, read SellerOS database records, write an artifact, or qualify a model for release.

## Split policy

`TemporalEvaluationConfig` defines bounded train, validation, final-holdout, label-horizon, rolling-origin, seed, and evaluation-point settings. The default research configuration uses at least 56 training days, a 14-day validation window, a 14-day final holdout, three rolling origins seven days apart, and a fixed seed.

The harness sorts unique global calendar dates and never shuffles rows. The final holdout is the latest configured date window. Hyperparameter selection may use only the training and validation windows; the holdout is reserved for a later final evaluation task. For a label horizon of `h` days, a date is retained for training only when its outcome window ends before validation begins. Dates in the resulting `h`-day gap are explicitly recorded as `purged_dates`.

The date-only manifest stores the source dataset fingerprint, code revision supplied by the caller, feature-schema version, complete configuration, and the split dates. It excludes raw rows, customer identifiers, seller records, credentials, predictions, and trained artifacts. Manifest fingerprints and experiment metadata are deterministic when their inputs are identical.

## Preprocessing and metrics

Preprocessing is fitted only from the caller's training values. `fit_train_standardizer` returns its train count, mean, and scale; validation or holdout values are transformed only after that fitting step.

`evaluate_regression_metrics` reports MAE, RMSE, MAPE, and sMAPE with these conventions:

- Empty evaluation: all metric values are `null`/`None` and the `empty_evaluation` code is returned.
- MAPE excludes zero actuals and records `mape_excludes_zero_actuals` when any are excluded.
- If every actual value is zero, MAPE is undefined (`null`/`None`) with `mape_undefined_all_actuals_zero`.
- A zero/zero sMAPE term is treated as zero error; it is not dropped silently.

Experiment metadata records only safe evidence: status, manifest/dataset/config hashes, code revision, schema version, fixed seed, runtime, metrics, and safe failure codes. It is returned in memory. If a future command persists it, the destination must be ignored by Git.

## Bounded offline workflow

The configuration permits at most 12 rolling origins and one million estimated evaluation points. `estimate_evaluation_points` fails before a request exceeds its configured limit. This is a local research guard, not a production scheduler or a release threshold.

Run the harness tests in the isolated ML environment:

```powershell
Push-Location backend
try {
    & ./.venv-ml/Scripts/python.exe -m unittest ml_research.tests.test_temporal_evaluation -v
} finally {
    Pop-Location
}
```

Release acceptance thresholds, promotion criteria, and trained-model artifact handling remain governed by ML-DR-07 and ML-DR-08. No output from this harness authorizes live forecasting.
