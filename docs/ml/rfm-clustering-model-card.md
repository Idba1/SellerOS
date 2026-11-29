# SellerOS synthetic RFM clustering research

SML-20 clusters only eligible synthetic per-store snapshots with past-only recency, purchase count and delivered BDT revenue. No-purchase and insufficient-history records are excluded. `log1p` transformation and `StandardScaler` are fitted only on the chronological training cohort; original-scale centroids and profiles are reported for interpretation.

K-Means compares `k=2,3,4` using silhouette, Davies–Bouldin, cluster sizes, seed stability and temporal-cohort adjusted Rand index (which is invariant to arbitrary cluster-ID permutations). Empty/constant features, tiny clusters and unstable candidates fail closed. IDs remain neutral (`cluster_n`); they are not customer types, outcomes, protected traits, or replacements for `segment-v1`.

Results are synthetic research evidence only. No cluster artifact, assignment API, UI, targeting or customer action is created. Larger noisy approved data and independent stability review are required before SML-21 naming/integration.

## Executed synthetic evidence

The deterministic focused fixture selected `k=4` by silhouette (`0.52465`) over `k=3` (`0.41947`) and `k=2` (`0.33922`). Davies–Bouldin was `0.65376`; seed and temporal adjusted-Rand stability were both `1.0`. Cluster sizes were 6, 10, 6 and 2, meeting the minimum size of two. Original-scale centroid evidence was:

| Neutral cluster | Size | Recency days | Purchase count | Delivered revenue (BDT) |
| --- | ---: | ---: | ---: | ---: |
| cluster_0 | 6 | 1.00 | 2.91 | 654.29 |
| cluster_1 | 10 | 23.85 | 1.70 | 438.58 |
| cluster_2 | 6 | 19.99 | 3.64 | 1,018.34 |
| cluster_3 | 2 | 1.00 | 1.00 | 100.00 |

These are visualization-ready profile tables, not names or claims about real customer groups.
