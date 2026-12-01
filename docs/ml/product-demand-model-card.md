# SellerOS synthetic product demand model card

## Intended use

This research workflow estimates fictional daily delivered-unit sales for the approved seven-day product-demand window. It is for reproducibility and capstone evaluation only. It is not a live SellerOS feature, stock decision, purchase recommendation, or automated action.

## Data and method

The observed run used the versioned SML-02 synthetic daily-demand generator and SML-05 adapter. It trained separate research candidates per fictional store/product, with Ridge and HistGradientBoosting candidates selected against validation-only trailing-mean and seasonal-naive baselines. The final chronological holdout was scored once after validation selection. No real seller/customer data, public M5 data, model artifact, or external provider was used.

## Observed synthetic evidence

| Measure | Observed result |
| --- | ---: |
| Eligible series qualified on holdout | 15 |
| Series excluded by data/eligibility gates | 45 |
| Mean selected-strategy holdout MAE | 0.783925 |
| Selected strategies beating at least one baseline | 14 of 15 |
| Promotion recommendation | Research only |

These values are observed only for deterministic fictional data. They do not demonstrate accuracy for a SellerOS seller, Bangladesh social-commerce market, or any public benchmark.

## Limitations and release decision

The workflow uses delivered units as a sales proxy, not latent demand. It has no calibrated prediction intervals, live tenant artifact, unseen-series fallback, real-cost evidence, or M5 comparison. ML-DR-07 acceptance thresholds and ML-DR-08 artifact controls remain unapproved. Therefore the model card decision is **no promotion**: retain deterministic baselines and use research evidence only.
