"""Read-only inventory-label readiness checks for future stockout research.

The current SellerOS ledger is not a historical stock-snapshot system.  This
adapter deliberately reports unknowns instead of turning absent records into
zero stock, known inbound supply, or stockout labels.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.utils import timezone

from apps.accounts.models import Store
from apps.inventory.models import InventoryMovement, StockUnit


DEFAULT_HORIZON_DAYS = 7


@dataclass(frozen=True)
class InventoryResearchSnapshot:
    stock_unit_id: str
    product_id: str
    as_of: datetime
    available_stock: int | None
    availability_state: str
    stockout_event: bool | None
    label_maturity_state: str
    inbound_stock_state: str
    lead_time_state: str
    lost_demand_state: str
    source_movement_count: int
    reason_codes: tuple[str, ...]


@dataclass(frozen=True)
class InventoryReadinessReport:
    as_of: datetime
    horizon_days: int
    snapshot_count: int
    known_stock_count: int
    valid_stockout_label_count: int
    supervised_training_possible: bool
    source_systems: tuple[str, ...]
    blockers: tuple[str, ...]
    snapshots: tuple[InventoryResearchSnapshot, ...]


def build_inventory_readiness_report(
    *, store: Store, as_of: datetime, horizon_days: int = DEFAULT_HORIZON_DAYS
) -> InventoryReadinessReport:
    """Audit store-scoped inventory evidence without writing any database row."""

    if not isinstance(store, Store):
        raise ValueError("A server-resolved store is required.")
    if timezone.is_naive(as_of):
        raise ValueError("The as-of timestamp must be timezone-aware.")
    if as_of > timezone.now():
        raise ValueError("The as-of timestamp cannot be in the future.")
    if isinstance(horizon_days, bool) or not isinstance(horizon_days, int) or horizon_days < 1:
        raise ValueError("The horizon must be a positive whole number of days.")

    snapshots = tuple(
        _build_snapshot(stock_unit=unit, as_of=as_of, horizon_days=horizon_days)
        for unit in StockUnit.objects.filter(store=store)
        .select_related("product")
        .prefetch_related("movements")
        .order_by("created_at", "pk")
    )
    known_stock_count = sum(snapshot.available_stock is not None for snapshot in snapshots)
    # Current models retain no independently verified post-as-of stock snapshot,
    # inbound receipt, or supplier lead time.  Therefore an event label is not
    # mature enough for supervised training even when a balance is reconstructable.
    blockers = (
        "historical_stock_snapshots_missing",
        "known_inbound_stock_missing",
        "supplier_lead_time_missing",
        "stockout_censored_sales_unknown",
    )
    return InventoryReadinessReport(
        as_of=as_of,
        horizon_days=horizon_days,
        snapshot_count=len(snapshots),
        known_stock_count=known_stock_count,
        valid_stockout_label_count=0,
        supervised_training_possible=False,
        source_systems=("inventory.StockUnit", "inventory.InventoryMovement"),
        blockers=blockers,
        snapshots=snapshots,
    )


def _build_snapshot(*, stock_unit: StockUnit, as_of: datetime, horizon_days: int) -> InventoryResearchSnapshot:
    movements = tuple(sorted(stock_unit.movements.all(), key=lambda item: (item.occurred_at, str(item.pk))))
    reasons: list[str] = []
    available_stock: int | None = None
    if stock_unit.created_at > as_of:
        reasons.append("stock_unit_not_created_at_as_of")
    else:
        opening = [
            movement
            for movement in movements
            if movement.movement_type == InventoryMovement.MovementType.OPENING_BALANCE
            and movement.occurred_at <= as_of
        ]
        movement_total = sum(movement.quantity_delta for movement in movements)
        if not opening:
            reasons.append("historical_opening_snapshot_missing")
        elif movement_total != stock_unit.quantity_on_hand:
            reasons.append("cached_balance_ledger_mismatch")
        else:
            later_delta = sum(
                movement.quantity_delta for movement in movements if movement.occurred_at > as_of
            )
            reconstructed = stock_unit.quantity_on_hand - later_delta
            if reconstructed < 0:
                reasons.append("reconstructed_stock_negative")
            else:
                available_stock = reconstructed

    if available_stock is None:
        availability_state = "unknown"
        stockout_event = None
    else:
        availability_state = "verified_ledger_reconstruction"
        stockout_event = available_stock == 0

    if as_of + timedelta(days=horizon_days) > timezone.now():
        maturity = "outcome_window_not_elapsed"
    else:
        maturity = "future_stock_snapshot_missing"
    reasons.extend(("known_inbound_stock_missing", "supplier_lead_time_missing", "stockout_censored_sales_unknown"))
    return InventoryResearchSnapshot(
        stock_unit_id=str(stock_unit.pk),
        product_id=str(stock_unit.product_id),
        as_of=as_of,
        available_stock=available_stock,
        availability_state=availability_state,
        stockout_event=stockout_event,
        label_maturity_state=maturity,
        inbound_stock_state="unknown",
        lead_time_state="unknown",
        lost_demand_state="unknown_stockout_censored_sales",
        source_movement_count=len(movements),
        reason_codes=tuple(reasons),
    )
