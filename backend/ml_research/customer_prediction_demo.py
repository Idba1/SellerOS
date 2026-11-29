"""Authenticated-store synthetic demonstration for customer prediction research.

The generated subjects are fictional and never map to SellerOS customers. This
module trains real in-memory research candidates on deterministic synthetic
snapshots each time it is invoked; no seller data or model artifact is read.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID, uuid5

import numpy as np

from ml_research.customer_snapshots import CustomerSnapshot, CustomerSnapshotDataset, PurgedCustomerSplit
from ml_research.inactivity_risk_training import (
    InactivityRiskTrainingConfig,
    fit_inactivity_risk_candidate,
    predict_inactivity_risk_probability,
    run_inactivity_risk_research,
)
from ml_research.repeat_purchase_training import (
    RepeatPurchaseTrainingConfig,
    fit_repeat_purchase_candidate,
    predict_repeat_purchase_probability,
    run_repeat_purchase_research,
)
from ml_research.customer_value_training import (
    CustomerValueTrainingConfig,
    fit_fixed_horizon_value_candidate,
    predict_fixed_horizon_value_bdt,
    run_fixed_horizon_value_research,
)
from ml_research.rfm_clustering import RfmClusteringConfig, assign_rfm_cluster, fit_rfm_clusterer, run_rfm_clustering_research


DEMO_AS_OF = date(2026, 8, 1)
REPEAT_HORIZON_DAYS = 30
INACTIVITY_HORIZON_DAYS = 90


def build_store_synthetic_prediction_demo(*, store_id: UUID) -> dict[str, object]:
    """Return real in-memory predictions for generic fictional research subjects."""

    dataset, split, targets = _build_fixture(store_id)
    repeat_config = RepeatPurchaseTrainingConfig(minimum_training_rows=12)
    inactivity_config = InactivityRiskTrainingConfig(minimum_training_rows=12)
    repeat_report = run_repeat_purchase_research(
        snapshot_dataset=dataset,
        temporal_split=split,
        code_revision="sml17-synthetic-demo",
        config=repeat_config,
    ).stores[0]
    inactivity_report = run_inactivity_risk_research(
        snapshot_dataset=dataset,
        temporal_split=split,
        code_revision="sml17-synthetic-demo",
        config=inactivity_config,
    ).stores[0]
    value_config = CustomerValueTrainingConfig(minimum_training_rows=12)
    value_report = run_fixed_horizon_value_research(
        snapshot_dataset=dataset,
        temporal_split=split,
        code_revision="sml19-synthetic-demo",
        config=value_config,
    ).stores[0]
    rfm_config = RfmClusteringConfig()
    rfm_result = run_rfm_clustering_research(snapshot_dataset=dataset, temporal_split=split, config=rfm_config)[0]
    selected_rfm = next(item for item in rfm_result.candidates if item.k == rfm_result.selected_k)
    rfm_train = tuple(item for item in dataset.snapshots if item.cutoff_date in split.train_cutoffs)
    rfm_scaler, rfm_model = fit_rfm_clusterer(snapshots=rfm_train, k=selected_rfm.k, config=rfm_config)
    label_map = {raw: f"Exploratory RFM cluster {chr(65 + rank)}" for rank, raw in enumerate(sorted(range(selected_rfm.k), key=lambda index: tuple(getattr(selected_rfm.profiles[index], field) for field in ("centroid_recency_days", "centroid_purchase_count", "centroid_delivered_revenue_bdt"))))}
    pretest = tuple(item for item in dataset.snapshots if item.cutoff_date in split.train_cutoffs + split.validation_cutoffs)
    repeat_model = fit_repeat_purchase_candidate(
        snapshots=pretest,
        strategy_key=repeat_report.selected_strategy or "",
        config=repeat_config,
    )
    value_identity = value_report.selected_strategy or "unavailable"
    value_model = None
    if not value_identity.endswith("_baseline_retained"):
        value_model = fit_fixed_horizon_value_candidate(
            snapshots=pretest,
            strategy_key=value_identity,
            config=value_config,
        )

    inactivity_identity = inactivity_report.selected_strategy or "unavailable"
    inactivity_model = None
    recency_bounds = None
    if inactivity_identity != "recency_baseline_retained":
        inactivity_model = fit_inactivity_risk_candidate(
            snapshots=pretest,
            strategy_key=inactivity_identity,
            config=inactivity_config,
        )
    else:
        recencies = [item.recency_days for item in pretest]
        recency_bounds = (min(recencies), max(recencies))

    predictions = []
    for index, target in enumerate(targets, start=1):
        repeat_probability = predict_repeat_purchase_probability(estimator=repeat_model, snapshot=target)
        if inactivity_model is not None:
            inactivity_probability = predict_inactivity_risk_probability(estimator=inactivity_model, snapshot=target)
        else:
            lower, upper = recency_bounds
            inactivity_probability = 0.5 if upper <= lower else float(np.clip((target.recency_days - lower) / (upper - lower), 0.0, 1.0))
        predictions.append({
            "synthetic_subject": f"Synthetic customer {index}",
            "eligibility": {"state": "eligible_synthetic_snapshot", "reason": "complete synthetic history and outcome coverage"},
            "feature_summary": {
                "prior_purchase_count": target.prior_purchase_count,
                "prior_delivered_revenue_bdt": f"{target.prior_delivered_revenue_bdt:.2f}",
                "recency_days": target.recency_days,
            },
            "repeat_purchase": _score(repeat_probability, REPEAT_HORIZON_DAYS, repeat_report.selected_strategy or "unavailable"),
            "inactivity_risk": _score(inactivity_probability, INACTIVITY_HORIZON_DAYS, inactivity_identity),
            "estimated_90_day_revenue": _value_score(
                predict_fixed_horizon_value_bdt(estimator=value_model, snapshot=target) if value_model is not None else _baseline_value(value_identity, target, pretest),
                value_identity,
            ),
            "exploratory_rfm_cluster": label_map[assign_rfm_cluster(scaler=rfm_scaler, model=rfm_model, snapshot=target)],
        })
    return {
        "state": "synthetic_research_demo",
        "as_of": DEMO_AS_OF.isoformat(),
        "provenance": "synthetic_research",
        "freshness": {"state": "fixed_synthetic_fixture", "as_of": DEMO_AS_OF.isoformat()},
        "models": {
            "repeat_purchase": {"identity": repeat_report.selected_strategy, "version": "research-v1", "artifact_state": "in_memory_not_persisted"},
            "inactivity_risk": {"identity": inactivity_identity, "version": "research-v1", "artifact_state": "in_memory_not_persisted"},
            "estimated_90_day_revenue": {"identity": value_identity, "version": "research-v1", "artifact_state": "in_memory_not_persisted"},
        },
        "rfm_clustering": {
            "model_identity": f"kmeans-rfm-v1-k{selected_rfm.k}",
            "selected_k": selected_rfm.k,
            "provenance": "synthetic_research",
            "evaluation": {"silhouette": selected_rfm.silhouette, "davies_bouldin": selected_rfm.davies_bouldin, "seed_stability_ari": selected_rfm.seed_stability_ari, "temporal_stability_ari": selected_rfm.temporal_stability_ari},
            "profiles": [{"label": label_map[index], "customer_count": profile.size, "mean_recency_days": profile.mean_recency_days, "mean_purchase_count": profile.mean_purchase_count, "mean_delivered_revenue_bdt": f"{profile.mean_delivered_revenue_bdt:.2f}"} for index, profile in enumerate(selected_rfm.profiles)],
            "assignment_state": "synthetic_research_unqualified",
        },
        "predictions": predictions,
        "limitations": [
            "synthetic_demo_not_seller_customer_data",
            "research_probabilities_not_live_qualified_or_calibrated_for_seller_use",
            "no_operational_targeting_or_automatic_outreach",
            "larger_noisier_approved_data_and_independent_evaluation_required_before_release",
            "rule_based_segmentation_remains_authoritative",
        ],
    }


def _score(probability: float, horizon_days: int, identity: str) -> dict[str, object]:
    return {
        "probability": round(probability, 6),
        "probability_type": "synthetic_research_estimate",
        "horizon_days": horizon_days,
        "model_identity": identity,
        "qualification_state": "research_unqualified",
    }


def _value_score(value_bdt: Decimal, identity: str) -> dict[str, object]:
    if not value_bdt.is_finite() or value_bdt < 0:
        raise ValueError("Synthetic value estimate is invalid.")
    return {
        "estimated_revenue_bdt": f"{value_bdt:.2f}",
        "target_definition": "estimated_90_day_eligible_delivered_revenue",
        "currency_code": "BDT",
        "horizon_days": 90,
        "model_identity": identity,
        "estimate_type": "synthetic_research_estimate",
        "qualification_state": "research_unqualified",
    }


def _baseline_value(identity: str, target: CustomerSnapshot, pretest: tuple[CustomerSnapshot, ...]) -> Decimal:
    if identity == "cohort_mean_baseline_retained":
        value = sum((item.fixed_horizon_delivered_revenue_90_days_bdt for item in pretest), Decimal("0.00")) / len(pretest)
    elif identity == "cohort_median_baseline_retained":
        values = sorted(item.fixed_horizon_delivered_revenue_90_days_bdt for item in pretest)
        value = values[len(values) // 2]
    else:
        value = target.prior_delivered_revenue_bdt * Decimal("90") / Decimal("365")
    return max(value, Decimal("0.00")).quantize(Decimal("0.01"))


def _build_fixture(store_id: UUID):
    split = PurgedCustomerSplit(
        train_cutoffs=(date(2025, 1, 1), date(2025, 3, 1), date(2025, 5, 1), date(2025, 7, 1)),
        validation_cutoffs=(date(2026, 1, 1), date(2026, 2, 1)),
        test_cutoffs=(date(2026, 6, 1), date(2026, 7, 1)),
        purged_cutoffs=(date(2025, 10, 1),),
    )
    records = []
    targets = []
    for number in range(8):
        customer_id = uuid5(store_id, f"sml17-synthetic-customer-{number}")
        repeat = number % 2 == 0
        for cutoff in split.train_cutoffs + split.validation_cutoffs + split.test_cutoffs:
            records.append(_snapshot(store_id, customer_id, cutoff, number, repeat))
        if number < 4:
            targets.append(_snapshot(store_id, customer_id, DEMO_AS_OF, number, repeat))
    return CustomerSnapshotDataset(tuple(records), (), ("synthetic_research_only",)), split, tuple(targets)


def _snapshot(store_id, customer_id, cutoff, number, repeat):
    return CustomerSnapshot(
        store_id=store_id,
        customer_id=customer_id,
        cutoff_date=cutoff,
        prior_purchase_count=(number % 5) + 1,
        prior_delivered_revenue_bdt=Decimal((number + 1) * 100),
        recency_days=2 if repeat else 30,
        repeat_purchase_within_30_days=repeat,
        inactivity_risk_within_90_days=not repeat,
        fixed_horizon_delivered_revenue_90_days_bdt=Decimal("100.00") if repeat else Decimal("0.00"),
    )
