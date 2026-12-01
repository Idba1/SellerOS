# SellerOS synthetic fixed-horizon customer-value research

SML-18 estimates only **90-day future eligible delivered revenue in BDT** from SML-14 synthetic snapshots. It is not profit, margin, cash flow, gross transaction revenue, or customer lifetime value. The target retains valid zero-purchase outcomes and excludes censored horizons and unsafe status history before training.

Each fictional store is evaluated independently with chronological/purged train, validation, and final holdout cohorts. It compares cohort mean, cohort median, and past-365-day spend-rate baselines with scaled Ridge and bounded histogram-gradient-boosting regressors. Selection uses validation RMSE; later final-holdout evidence reports MAE, RMSE, signed bias, zero-target count, and high-value-cohort errors. Percentage metrics are intentionally absent because zero targets are valid.

Inputs are only past purchase count, past eligible delivered BDT revenue, and recency; raw IDs and future facts are excluded. Negative candidate outputs are clamped to zero after finite-output validation. Results remain synthetic research only: no artifact, endpoint, UI estimate, offer targeting, segmentation change, or lifetime/profit claim is created. Larger noisier approved data, independent evaluation, calibration/interval evidence, signed artifacts, and ML-DR-07 qualification are required before release.
