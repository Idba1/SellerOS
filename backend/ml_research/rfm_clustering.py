"""Synthetic, per-store RFM clustering research; never replaces segment-v1."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Iterable
from uuid import UUID

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler

from ml_research.customer_snapshots import CustomerSnapshot, CustomerSnapshotDataset, PurgedCustomerSplit

FEATURE_SCHEMA_VERSION = "customer-rfm-cluster-v1"
FEATURE_NAMES = ("recency_days", "prior_purchase_count", "prior_delivered_revenue_bdt")


class RfmClusteringError(ValueError): pass


@dataclass(frozen=True)
class RfmClusteringConfig:
    k_values: tuple[int, ...] = (2, 3, 4)
    random_seed: int = 20261129
    minimum_cluster_size: int = 2
    stability_seed_offset: int = 101

    def validate(self):
        if self.k_values != (2, 3, 4) or self.minimum_cluster_size < 2:
            raise RfmClusteringError("Approved clustering uses k=2,3,4 and clusters of at least two rows.")


@dataclass(frozen=True)
class ClusterProfile:
    cluster_id: str
    size: int
    mean_recency_days: float
    mean_purchase_count: float
    mean_delivered_revenue_bdt: float
    centroid_recency_days: float
    centroid_purchase_count: float
    centroid_delivered_revenue_bdt: float


@dataclass(frozen=True)
class ClusterCandidate:
    k: int
    silhouette: float | None
    davies_bouldin: float | None
    seed_stability_ari: float | None
    temporal_stability_ari: float | None
    profiles: tuple[ClusterProfile, ...]
    rejection_reasons: tuple[str, ...]


@dataclass(frozen=True)
class StoreRfmClusteringResult:
    store_id: UUID
    eligible_train_rows: int
    excluded_no_purchase_rows: int
    candidates: tuple[ClusterCandidate, ...]
    selected_k: int | None
    failure_reasons: tuple[str, ...]


def run_rfm_clustering_research(*, snapshot_dataset: CustomerSnapshotDataset, temporal_split: PurgedCustomerSplit, config: RfmClusteringConfig = RfmClusteringConfig()) -> tuple[StoreRfmClusteringResult, ...]:
    config.validate()
    if "synthetic_research_only" not in snapshot_dataset.limitations:
        raise RfmClusteringError("RFM research accepts synthetic snapshots only.")
    if max(temporal_split.train_cutoffs) > min(temporal_split.validation_cutoffs) - timedelta(days=90):
        raise RfmClusteringError("RFM temporal cohorts must retain the approved label-window purge.")
    results = []
    for store_id in sorted({item.store_id for item in snapshot_dataset.snapshots}, key=str):
        rows = tuple(item for item in snapshot_dataset.snapshots if item.store_id == store_id)
        train = tuple(item for item in rows if item.cutoff_date in temporal_split.train_cutoffs and item.prior_purchase_count > 0)
        validation = tuple(item for item in rows if item.cutoff_date in temporal_split.validation_cutoffs and item.prior_purchase_count > 0)
        excluded = sum(1 for item in rows if item.cutoff_date in temporal_split.train_cutoffs and item.prior_purchase_count <= 0)
        if len(train) < max(config.k_values) * config.minimum_cluster_size:
            results.append(StoreRfmClusteringResult(store_id, len(train), excluded, (), None, ("insufficient_eligible_rfm_rows",)))
            continue
        train_x = _matrix(train)
        if np.any(np.ptp(train_x, axis=0) == 0):
            results.append(StoreRfmClusteringResult(store_id, len(train), excluded, (), None, ("constant_rfm_feature",)))
            continue
        scaler = StandardScaler().fit(_transform(train_x))
        scaled_train = scaler.transform(_transform(train_x))
        candidates = tuple(_candidate(k, train, validation, train_x, scaled_train, scaler, config) for k in config.k_values)
        valid = [item for item in candidates if not item.rejection_reasons and item.silhouette is not None]
        selected = max(valid, key=lambda item: (item.silhouette, -(item.davies_bouldin or float("inf")), item.seed_stability_ari or -1)) if valid else None
        results.append(StoreRfmClusteringResult(store_id, len(train), excluded, candidates, selected.k if selected else None, ()))
    return tuple(results)


def fit_rfm_clusterer(*, snapshots: Iterable[CustomerSnapshot], k: int, config: RfmClusteringConfig = RfmClusteringConfig()):
    """Fit one same-store train-only RFM scaler/K-Means pair for research inference."""
    config.validate()
    records = tuple(item for item in snapshots if item.prior_purchase_count > 0)
    if k not in config.k_values or len({item.store_id for item in records}) != 1 or len(records) < k * config.minimum_cluster_size:
        raise RfmClusteringError("RFM clusterer input is not eligible.")
    values = _matrix(records)
    if np.any(np.ptp(values, axis=0) == 0): raise RfmClusteringError("RFM clusterer has a constant feature.")
    scaler = StandardScaler().fit(_transform(values))
    return scaler, KMeans(n_clusters=k, random_state=config.random_seed, n_init=20).fit(scaler.transform(_transform(values)))


def assign_rfm_cluster(*, scaler, model, snapshot: CustomerSnapshot) -> int:
    values = _matrix((snapshot,))
    return int(model.predict(scaler.transform(_transform(values)))[0])


def _candidate(k, train, validation, train_x, scaled_train, scaler, config):
    first = KMeans(n_clusters=k, random_state=config.random_seed, n_init=20).fit(scaled_train)
    labels = first.labels_
    sizes = np.bincount(labels, minlength=k)
    reasons = []
    if np.any(sizes < config.minimum_cluster_size): reasons.append("tiny_cluster")
    silhouette = float(silhouette_score(scaled_train, labels)) if len(set(labels)) > 1 and len(train) > k else None
    db = float(davies_bouldin_score(scaled_train, labels)) if silhouette is not None else None
    second_labels = KMeans(n_clusters=k, random_state=config.random_seed + config.stability_seed_offset, n_init=20).fit_predict(scaled_train)
    seed_ari = float(adjusted_rand_score(labels, second_labels))
    temporal_ari = _temporal_stability(k, train, validation, first, scaler, config)
    if seed_ari < .5: reasons.append("seed_unstable")
    if temporal_ari is not None and temporal_ari < .5: reasons.append("temporally_unstable")
    centers_original = _inverse_centers(first.cluster_centers_, scaler)
    profiles = tuple(ClusterProfile(f"cluster_{index}", int(sizes[index]), float(np.mean(train_x[labels == index, 0])), float(np.mean(train_x[labels == index, 1])), float(np.mean(train_x[labels == index, 2])), *[float(value) for value in centers_original[index]]) for index in range(k))
    return ClusterCandidate(k, silhouette, db, seed_ari, temporal_ari, profiles, tuple(reasons))


def _temporal_stability(k, train, validation, trained, scaler, config):
    if not validation: return None
    validation_x = _matrix(validation)
    if len(validation) < k or np.any(np.ptp(validation_x, axis=0) == 0): return None
    current = trained.predict(scaler.transform(_transform(validation_x)))
    independent = KMeans(n_clusters=k, random_state=config.random_seed, n_init=20).fit_predict(StandardScaler().fit_transform(_transform(validation_x)))
    return float(adjusted_rand_score(current, independent))


def _matrix(rows: Iterable[CustomerSnapshot]):
    values = np.asarray([[float(item.recency_days), float(item.prior_purchase_count), float(item.prior_delivered_revenue_bdt)] for item in rows], dtype=float)
    if not np.all(np.isfinite(values)) or np.any(values < 0): raise RfmClusteringError("RFM features must be finite and nonnegative.")
    return values


def _transform(values): return np.log1p(values)
def _inverse_centers(centers, scaler): return np.expm1(scaler.inverse_transform(centers))
