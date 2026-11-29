# SellerOS synthetic 90-day inactivity-risk model card

## Scope and data analysis

SML-16 uses the approved SML-14 label: no eligible delivery in the next 90 days after a completed store-local snapshot cutoff. It is an inactivity-risk target, **not permanent churn**. The research population has an eligible past purchase, full 365-day feature coverage, verified 90-day outcome coverage, and reconstructable point-in-time delivery status. It excludes censored/unknown records before training.

The reproducible test experiment has two isolated fictional stores. Each has eight synthetic customers over four train cutoffs, two validation cutoffs, one purged cutoff, and two final holdout cutoffs: 32/16/16 snapshots per store. The positive class rate is 50%; no real customer data, UCI data, names, contact fields, IDs-as-features, or cross-store pooling is used.

## Models, evaluation, and visual evidence

The experiment compares an inactivity-rate baseline, a training-fitted recency baseline, class-balanced logistic regression, and bounded decision trees. Logistic scaling is fitted within the training pipeline. Selection uses validation PR-AUC, then ROC-AUC and Brier score; the final chronological cohort is evaluated once after selection. A validation F1-maximizing cutoff exists only for research diagnostics, not seller actions.

Structured results include a score-distribution summary, calibration ECE/Brier score, period drift table, feature-association table, confusion matrix, and precision/recall/F1/ROC-AUC/PR-AUC report. These are deliberately data structures rather than committed image files so a later approved UI can render them without fabricated charts.

| Synthetic final-holdout evidence | Observed value |
| --- | ---: |
| Selected strategy | `recency_baseline_retained` |
| PR-AUC / ROC-AUC / precision / recall / F1 | 1.0 / 1.0 / 1.0 / 1.0 / 1.0 |
| Brier score / ECE | 0.0 / 0.0 |
| Inactivity-rate baseline PR-AUC / ROC-AUC / Brier | 0.5 / 0.5 / 0.25 |

The candidate logistic model was genuinely trained and evaluated on validation, but it did not strictly improve on this fixture's recency baseline (candidate validation Brier `0.00606` versus recency baseline `0.0`); the baseline is therefore retained. This deliberately separable fictional fixture proves execution and reproducibility, not real seller performance or causal drivers. Feature associations describe observed synthetic correlations only.

## Release boundary

No operational threshold, outreach, pricing, restriction, API, UI score, binary artifact, or automatic action is added. A research manifest is returned only when a trained candidate strictly beats the recency baseline; otherwise the baseline is retained with no candidate artifact. Existing segmentation remains authoritative. ML-DR-07 continues to block production qualification; later SML-17 work requires its own approved integration and release controls.
