# Inventory forecasting data readiness

## Current verified sources

SML-26 reads only the store-scoped `inventory.StockUnit` cached balance and immutable `inventory.InventoryMovement` ledger. It performs no write, does not add a supplier, purchase-order, receipt, lead-time, or snapshot field, and does not use M5/UCI data as inventory evidence.

An as-of balance is considered reconstructable only when the stock unit existed at the cutoff, has an opening-balance movement at or before that cutoff, and the sum of all immutable ledger deltas equals the current cached quantity. The adapter subtracts only movements after the cutoff from that verified current quantity. A missing opening record, a cached/ledger mismatch, a future-created unit, or a negative reconstruction is `unknown`, never zero.

## Label contract and outcome

The proposed research horizon is seven calendar days to match the existing demand contract. A stockout event means a verified reconstructed as-of available stock of zero; it is not inferred from no sales. Known inbound quantity and supplier lead time are `unknown`, because the schema has no verified fields for either. Recorded sales may be stockout-censored, so lost demand is also unknown.

Current models contain no independently verified later stock snapshots. Thus every candidate outcome is either `outcome_window_not_elapsed` or `future_stock_snapshot_missing`; valid supervised stockout labels are zero and supervised training is not permitted. SML-27 may use only deterministic unavailable/coverage states until a separately governed historical snapshot, inbound, lead-time, and censored-demand source exists.

## Read-only report fields

`build_inventory_readiness_report(store, as_of, horizon_days=7)` returns store-only snapshot count, known balance count, valid-label count, source systems, blockers, and per-stock-unit availability/maturity/reason codes. It never returns customer data or writes inventory data.
