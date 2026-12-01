# SellerOS ML dataset adapters and quality audit

SML-05 implements only the approved synthetic-data path. It reads an SML-02 manifest as immutable input and returns normalized daily delivered-unit observations plus aggregate quality metadata. It does not read/write Django models, import public data, fit a model, or impute future/missing values.

## Synthetic adapter contract

`ml_research.dataset_adapters.load_synthetic_historical_sales` requires the SML-02 schema version, synthetic provenance label, generator/seed metadata, declared tenant IDs, date range, and valid SHA-256 fingerprint. It rejects malformed JSON, changed fingerprint, invalid UUID/date values, non-integer/negative/non-finite units, duplicate store/product/day keys, inconsistent coverage, missing observations without explicit unknown dates, and out-of-range dates.

The adapter preserves source meaning:

- an omitted date remains unknown and contributes `history_coverage_unknown`;
- an observed `delivered_units: 0` remains a known zero; and
- a complete all-zero series is reported as `complete_known_zero_sales`.

It does not fill missing dates, treat transaction records as delivered orders, add currency, invent cancellation/return status, or expose raw rows in a quality report. The report includes only fingerprint, aggregate/series counts, coverage, sparsity, non-blocking outlier-candidate counts, and issue-code totals. The outlier check is descriptive (`abs(value - mean) > 4 * population_standard_deviation`) and never drops or changes source values.

## Public benchmark gate

Public benchmark readers are intentionally unavailable until their SML-03 registry entry is `approved_research` and a manual checksum receipt passes verification. UCI and M5 remain blocked by their current approval statuses. Their transaction/cancellation/currency/domain semantics must be implemented in source-specific adapters only after approval; this synthetic adapter does not pretend those fields exist.

## Local workflow

Run the adapter only in the dedicated research environment:

```powershell
Push-Location backend
try {
    & ./.venv-ml/Scripts/python.exe -m unittest ml_research.tests.test_dataset_adapters -v
} finally {
    Pop-Location
}
```

Source manifests remain outside the seller database. Generated/processed research data belongs in ignored local storage and must carry its source fingerprint and synthetic label.
