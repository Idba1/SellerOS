# SellerOS synthetic repeat-purchase model card

## Purpose and boundary

SML-15 evaluates whether a fictional seller's eligible customer has another eligible delivery within the approved 30-day horizon. It uses only SML-14 synthetic, point-in-time snapshots. It is not a live SellerOS feature, a customer-targeting rule, a churn prediction, or an automated action. Existing rule-based segmentation remains unchanged.

## Method

For each synthetic store independently, the experiment compares a historical repeat-rate baseline with class-balanced logistic-regression and bounded decision-tree classifiers. Inputs are only prior purchase count, prior delivered revenue, and recency at the snapshot cutoff; raw customer IDs are never model features. The split is chronological and purges the 90-day outcome window between cohorts. Training and candidate selection use train/validation cohorts only; the later test cohort is evaluated once after selection is frozen. Scaling is fitted inside the logistic pipeline on each training cohort only.

Validation evidence includes PR-AUC, ROC-AUC where both classes exist, precision, recall, F1, Brier score, expected calibration error, score distribution, and errors grouped by eligible purchase-history band. Class weights address imbalance. One-class, empty, incomplete, non-synthetic, or temporally overlapping cohorts fail closed without a fitted result.

## Decision and artifact boundary

The validation F1-maximizing cutoff is evaluation-only diagnostic evidence. It is neither a persisted operational threshold nor a customer-contact policy. No threshold, API, UI score, model binary, or live artifact is created. The returned non-persisted manifest records the SML-11-style model/version/schema/fingerprint/store/provenance evidence and always states `research_only_not_persisted`.

Artifacts cannot be promoted while ML-DR-07 release criteria remain unresolved. Any future persistence must use the approved signed, store-bound SML-11 artifact controls and must not pool stores.

## Observed synthetic test evidence

The deterministic focused test creates two isolated fictional stores, eight customers per store, four train cutoffs, two validation cutoffs, and two final holdout cutoffs. It observes valid [0,1] probabilities and both-class holdout metrics for each store. These tests prove pipeline behavior only; they do not establish real seller accuracy or production readiness.
