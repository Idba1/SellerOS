# SellerOS customer snapshots and prediction labels

SML-14 defines synthetic, point-in-time research labels for later customer-model tasks. It does not train a customer model, alter the existing rule-based segments, call a provider, or expose a customer score.

## Snapshot and outcome definitions

A snapshot is taken at the end of completed store-local day `T`. Its features use only eligible prior delivery evidence within the preceding 365 days. A record is eligible exactly when its latest recorded status at that cutoff is `DELIVERED`. The builder intentionally excludes cancelled, return-requested, returned, and refunded records at the applicable feature or outcome cutoff.

The repeat-purchase label is whether one or more eligible deliveries occur in the next 30 days. Inactivity risk is whether no eligible delivery occurs in the next 90 days; it is not permanent churn. Fixed-horizon value is the supplied approved delivered-revenue snapshot total in the next 90 days; it is not lifetime value, revenue recognition beyond the existing input contract, or profit. Revenue arithmetic is not duplicated: the research input supplies the existing approved delivered-revenue snapshot amount.

## Safety and leakage controls

Only synthetic datasets are accepted. Each dataset declares per-store observation coverage. A snapshot is excluded if its 365-day feature or 90-day outcome window is not completely observed, if it has no prior eligible purchase, or if status evidence cannot be reconstructed as of the feature/outcome cutoff. The chronological split utility purges cutoffs whose 90-day outcomes could overlap train/validation/test boundaries. The data structures contain opaque IDs, dates, statuses, and revenue values only—never customer contact or profile fields.
