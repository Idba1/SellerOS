# SellerOS product demand feature contract

SML-08 provides a reproducible feature builder for research-only, synthetic product-demand experiments. It does not train or persist a model, create an API, read live SellerOS records, or change deterministic forecast results.

## Forecast framing

The approved forecast window remains seven days. This task uses a direct multi-step representation: the origin date is the first forecast target day, and it emits one row for each target horizon day from 1 through 7. Each row records its origin date, target date, and horizon day. Its sales features stop on the day before the origin, matching the existing weekly baseline's available history. It does not use recursive predictions, so an estimated earlier future day cannot be reused as input for a later future day.

Only a complete, eligible store/product daily series can create rows. The existing v1 gate is reused: 56 complete days, 14 non-zero days, known coverage, and no duplicate-delivery or return evidence. Unknown coverage, calendar gaps, all-zero histories, and cold starts are skipped with explicit safe reason codes. The output retains store and product identifiers on every row and never pools their sales histories.

## Past-only feature schema

Schema version: `selleros.product-demand-features.v1`

| Feature group | Fields | Availability at origin |
| --- | --- | --- |
| Sales lags | `lag_1`, `lag_7`, `lag_14`, `lag_28` | Strictly before the origin date |
| Shifted rolling features | mean and population standard deviation for 7, 14, and 28 previous days | Strictly before the origin date |
| Calendar | origin weekday, target weekday, target month, horizon day | Calendar-known at origin |
| Target | observed delivered units on the target date | Training/evaluation only; never a feature |

No price, discount, stock, return, order status, future sales, external signal, or customer field is included. Price is absent because there is no approved value guaranteed to be known at inference. Delivered units remain a sales proxy, not true demand.

The maximum history requirement is 28 days. The builder intentionally has no encoder or imputer: eligible complete series have numeric, contiguous daily values. A future categorical encoder or missing-value imputer must be fitted from its training partition only through the SML-06 temporal harness.

## Local verification

```powershell
Push-Location backend
try {
    & ./.venv-ml/Scripts/python.exe -m unittest ml_research.tests.test_forecast_features -v
} finally {
    Pop-Location
}
```

The synthetic output is in memory only. If future research writes it locally, it must use an ignored path, preserve the source fingerprint, and remain separate from tenant database records or public benchmark data.
