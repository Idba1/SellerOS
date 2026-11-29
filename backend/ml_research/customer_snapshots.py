"""Point-in-time synthetic customer labels for later, separately approved research."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID


FEATURE_LOOKBACK_DAYS = 365
REPEAT_PURCHASE_HORIZON_DAYS = 30
INACTIVITY_HORIZON_DAYS = 90
VALUE_HORIZON_DAYS = 90
ELIGIBLE_STATUS = "DELIVERED"


class CustomerSnapshotError(ValueError):
    """Raised when a synthetic research snapshot cannot be reconstructed safely."""


@dataclass(frozen=True)
class StatusEvidence:
    observed_on: date
    status: str


@dataclass(frozen=True)
class ResearchDeliveryOrder:
    store_id: UUID
    customer_id: UUID
    order_id: UUID
    delivered_on: date
    delivered_revenue_bdt: Decimal
    statuses: tuple[StatusEvidence, ...]


@dataclass(frozen=True)
class StoreObservationCoverage:
    store_id: UUID
    start_date: date
    end_date: date
    complete: bool


@dataclass(frozen=True)
class SyntheticCustomerResearchDataset:
    provenance: str
    orders: tuple[ResearchDeliveryOrder, ...]
    coverage: tuple[StoreObservationCoverage, ...]


@dataclass(frozen=True)
class CustomerSnapshot:
    store_id: UUID
    customer_id: UUID
    cutoff_date: date
    prior_purchase_count: int
    prior_delivered_revenue_bdt: Decimal
    recency_days: int
    repeat_purchase_within_30_days: bool
    inactivity_risk_within_90_days: bool
    fixed_horizon_delivered_revenue_90_days_bdt: Decimal


@dataclass(frozen=True)
class ExcludedCustomerSnapshot:
    store_id: UUID
    customer_id: UUID
    cutoff_date: date
    reason_codes: tuple[str, ...]


@dataclass(frozen=True)
class CustomerSnapshotDataset:
    snapshots: tuple[CustomerSnapshot, ...]
    excluded: tuple[ExcludedCustomerSnapshot, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class PurgedCustomerSplit:
    train_cutoffs: tuple[date, ...]
    validation_cutoffs: tuple[date, ...]
    test_cutoffs: tuple[date, ...]
    purged_cutoffs: tuple[date, ...]


def build_customer_snapshots(*, dataset: SyntheticCustomerResearchDataset, cutoff_dates: tuple[date, ...]) -> CustomerSnapshotDataset:
    """Build only labels whose 365-day features and complete 90-day outcomes are observable."""

    _validate_dataset(dataset)
    if not cutoff_dates or tuple(sorted(set(cutoff_dates))) != cutoff_dates:
        raise CustomerSnapshotError("Snapshot cutoffs must be sorted, unique dates.")
    coverage = {item.store_id: item for item in dataset.coverage}
    customers = sorted({(order.store_id, order.customer_id) for order in dataset.orders}, key=lambda item: (str(item[0]), str(item[1])))
    snapshots: list[CustomerSnapshot] = []
    excluded: list[ExcludedCustomerSnapshot] = []
    for store_id, customer_id in customers:
        customer_orders = tuple(order for order in dataset.orders if order.store_id == store_id and order.customer_id == customer_id)
        for cutoff in cutoff_dates:
            reasons = _snapshot_exclusion_reasons(customer_orders, coverage[store_id], cutoff)
            prior = _eligible_orders_as_of(customer_orders, cutoff)
            if not prior:
                reasons.append("no_eligible_prior_purchase")
            if reasons:
                excluded.append(ExcludedCustomerSnapshot(store_id, customer_id, cutoff, tuple(sorted(set(reasons)))))
                continue
            outcome_cutoff = cutoff + timedelta(days=VALUE_HORIZON_DAYS)
            outcomes = _eligible_orders_as_of(customer_orders, outcome_cutoff)
            future = tuple(order for order in outcomes if cutoff < order.delivered_on <= outcome_cutoff)
            last_purchase = max(order.delivered_on for order in prior)
            repeat_window_end = cutoff + timedelta(days=REPEAT_PURCHASE_HORIZON_DAYS)
            snapshots.append(CustomerSnapshot(
                store_id=store_id,
                customer_id=customer_id,
                cutoff_date=cutoff,
                prior_purchase_count=len(prior),
                prior_delivered_revenue_bdt=sum((order.delivered_revenue_bdt for order in prior), Decimal("0.00")),
                recency_days=(cutoff - last_purchase).days,
                repeat_purchase_within_30_days=any(order.delivered_on <= repeat_window_end for order in future),
                inactivity_risk_within_90_days=not future,
                fixed_horizon_delivered_revenue_90_days_bdt=sum((order.delivered_revenue_bdt for order in future), Decimal("0.00")),
            ))
    return CustomerSnapshotDataset(
        snapshots=tuple(snapshots),
        excluded=tuple(excluded),
        limitations=(
            "synthetic_research_only",
            "fixed_horizon_value_not_lifetime_value_or_profit",
            "inactivity_risk_not_permanent_churn",
            "rule_based_segmentation_remains_authoritative",
        ),
    )


def build_purged_customer_split(*, cutoff_dates: tuple[date, ...], validation_start: date, test_start: date) -> PurgedCustomerSplit:
    """Keep 90-day outcome windows disjoint across chronological train/validation/test splits."""

    if tuple(sorted(set(cutoff_dates))) != cutoff_dates or not validation_start < test_start:
        raise CustomerSnapshotError("Customer split boundaries are invalid.")
    purge_before_validation = validation_start - timedelta(days=INACTIVITY_HORIZON_DAYS)
    purge_before_test = test_start - timedelta(days=INACTIVITY_HORIZON_DAYS)
    train = tuple(value for value in cutoff_dates if value <= purge_before_validation)
    validation = tuple(value for value in cutoff_dates if validation_start <= value <= purge_before_test)
    test = tuple(value for value in cutoff_dates if value >= test_start)
    purged = tuple(value for value in cutoff_dates if value not in set(train + validation + test))
    if not train or not validation or not test:
        raise CustomerSnapshotError("Customer split needs non-empty train, validation, and test cutoffs.")
    return PurgedCustomerSplit(train, validation, test, purged)


def _snapshot_exclusion_reasons(orders, coverage, cutoff):
    reasons = []
    feature_start = cutoff - timedelta(days=FEATURE_LOOKBACK_DAYS - 1)
    outcome_end = cutoff + timedelta(days=VALUE_HORIZON_DAYS)
    if not coverage.complete or coverage.start_date > feature_start or coverage.end_date < outcome_end:
        reasons.append("feature_or_outcome_coverage_unverified")
    relevant = [order for order in orders if order.delivered_on <= outcome_end]
    if any(_status_as_of(order, cutoff) is None for order in relevant if order.delivered_on <= cutoff):
        reasons.append("historical_status_not_reconstructable")
    if any(_status_as_of(order, outcome_end) is None for order in relevant if order.delivered_on > cutoff):
        reasons.append("outcome_status_not_reconstructable")
    return reasons


def _eligible_orders_as_of(orders, cutoff):
    return tuple(order for order in orders if order.delivered_on <= cutoff and _status_as_of(order, cutoff) == ELIGIBLE_STATUS)


def _status_as_of(order, cutoff):
    statuses = [item for item in order.statuses if item.observed_on <= cutoff]
    if not statuses:
        return None
    return max(statuses, key=lambda item: item.observed_on).status


def _validate_dataset(dataset):
    if dataset.provenance != "synthetic":
        raise CustomerSnapshotError("Customer prediction research accepts synthetic data only.")
    coverage_ids = [item.store_id for item in dataset.coverage]
    if not dataset.orders or len(coverage_ids) != len(set(coverage_ids)):
        raise CustomerSnapshotError("Synthetic customer dataset is incomplete.")
    order_ids = set()
    for order in dataset.orders:
        if order.order_id in order_ids or order.store_id not in coverage_ids or order.delivered_revenue_bdt < 0:
            raise CustomerSnapshotError("Synthetic customer order evidence is invalid.")
        order_ids.add(order.order_id)
        if order.statuses and tuple(sorted(item.observed_on for item in order.statuses)) != tuple(item.observed_on for item in order.statuses):
            raise CustomerSnapshotError("Order status evidence must be chronological.")
