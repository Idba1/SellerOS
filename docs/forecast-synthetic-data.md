# Synthetic historical sales research data

SML-02 provides an isolated generator for offline ML research. It does not seed Django models, call an API, read the SellerOS database, or train a model.

## Generator contract

`backend/apps/forecast/synthetic.py` creates fictional store/product daily delivered-unit series from a `SyntheticDatasetConfig`. Defaults are 365 days, three stores, 20 products per store, and a fixed seed. The manifest records its schema version, generator ID, synthetic provenance, label, seed, tenant shape, date range, coverage state, missing dates, observations, and SHA-256 fingerprint.

The generator always includes these series conditions:

- `eligible`: complete coverage with trend and weekly variation;
- `intermittent`: complete coverage but deliberately sparse demand;
- `zero_sales`: complete known zero demand; and
- `unknown_coverage`: omitted observations and `coverage_complete: false`.

Unknown dates are absent from the source observations and explicitly listed in `missing_dates`. The adapter can represent them as zero transport values only because it keeps `coverage_complete: false`; the existing forecast eligibility gate then rejects numerical forecasting. A complete zero-sales series is therefore distinct from an unknown-history series.

## Safe use

Generate data only through an explicit call in a test, temporary directory, or ignored `data/generated/` directory. `write_synthetic_dataset` permits only those two locations, requires a pre-existing output directory, writes with exclusive creation, and rejects an existing output file. Never commit generated JSON, load it into a SellerOS database, present it as seller performance, or use it as live-model evidence.

This generator is for reproducibility, pipeline compatibility, and evaluation-harness development. It does not establish real seller forecast accuracy or authorize trained-model release.
