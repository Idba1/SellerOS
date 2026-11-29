from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import Product
from apps.inventory.models import InventoryMovement, StockUnit
from apps.inventory.services import apply_stock_adjustment
from ml_research.inventory_readiness import build_inventory_readiness_report
from tests.factories import FactoryContext, create_store_graph


class InventoryReadinessTests(TestCase):
    def setUp(self):
        self.graph = create_store_graph(FactoryContext(namespace="inventory-readiness"))
        self.foreign = create_store_graph(FactoryContext(namespace="inventory-readiness-foreign"))
        self.now = timezone.now()

    def stock_unit(self, *, store=None, name="Readiness product"):
        active_store = store or self.graph.store
        product = Product.objects.create(store=active_store, name=name, selling_price="100.00")
        return StockUnit.objects.create(store=active_store, product=product)

    def apply_movement(self, stock_unit, delta, movement_type, occurred_at, reason=None):
        movement = apply_stock_adjustment(
            stock_unit_id=stock_unit.pk,
            movement_type=movement_type,
            quantity_delta=delta,
            reason=reason,
            created_by=self.graph.owner,
        )
        InventoryMovement.objects.filter(pk=movement.pk).update(occurred_at=occurred_at)
        return movement

    def verified_ledger_unit(self):
        unit = self.stock_unit()
        StockUnit.objects.filter(pk=unit.pk).update(created_at=self.now - timedelta(days=12))
        self.apply_movement(
            unit,
            10,
            InventoryMovement.MovementType.OPENING_BALANCE,
            self.now - timedelta(days=10),
        )
        self.apply_movement(
            unit,
            -3,
            InventoryMovement.MovementType.MANUAL_ADJUSTMENT,
            self.now - timedelta(days=2),
            reason="Cycle count",
        )
        unit.refresh_from_db()
        return unit

    def test_reconstructs_as_of_stock_without_using_later_movement(self):
        unit = self.verified_ledger_unit()

        report = build_inventory_readiness_report(
            store=self.graph.store,
            as_of=self.now - timedelta(days=5),
        )

        snapshot = next(item for item in report.snapshots if item.stock_unit_id == str(unit.pk))
        self.assertEqual(snapshot.available_stock, 10)
        self.assertFalse(snapshot.stockout_event)
        self.assertEqual(snapshot.availability_state, "verified_ledger_reconstruction")
        self.assertEqual(snapshot.label_maturity_state, "outcome_window_not_elapsed")
        self.assertFalse(report.supervised_training_possible)
        self.assertEqual(report.valid_stockout_label_count, 0)

    def test_missing_opening_snapshot_is_unknown_not_zero(self):
        unit = self.stock_unit()
        StockUnit.objects.filter(pk=unit.pk).update(created_at=self.now - timedelta(days=10))

        report = build_inventory_readiness_report(store=self.graph.store, as_of=self.now - timedelta(days=1))
        snapshot = next(item for item in report.snapshots if item.stock_unit_id == str(unit.pk))

        self.assertIsNone(snapshot.available_stock)
        self.assertIsNone(snapshot.stockout_event)
        self.assertIn("historical_opening_snapshot_missing", snapshot.reason_codes)
        self.assertIn("known_inbound_stock_missing", snapshot.reason_codes)

    def test_verified_zero_balance_is_a_stockout_event_not_missing_data(self):
        unit = self.stock_unit(name="Zero balance readiness product")
        StockUnit.objects.filter(pk=unit.pk).update(created_at=self.now - timedelta(days=12))
        self.apply_movement(
            unit,
            5,
            InventoryMovement.MovementType.OPENING_BALANCE,
            self.now - timedelta(days=10),
        )
        self.apply_movement(
            unit,
            -5,
            InventoryMovement.MovementType.MANUAL_ADJUSTMENT,
            self.now - timedelta(days=8),
            reason="Verified count",
        )

        report = build_inventory_readiness_report(store=self.graph.store, as_of=self.now - timedelta(days=7))
        snapshot = next(item for item in report.snapshots if item.stock_unit_id == str(unit.pk))

        self.assertEqual(snapshot.available_stock, 0)
        self.assertTrue(snapshot.stockout_event)
        self.assertEqual(snapshot.availability_state, "verified_ledger_reconstruction")

    def test_store_scope_time_ordering_and_maturity_fail_closed(self):
        self.verified_ledger_unit()
        foreign_unit = self.stock_unit(store=self.foreign.store, name="Foreign readiness product")
        StockUnit.objects.filter(pk=foreign_unit.pk).update(created_at=self.now - timedelta(days=10))

        report = build_inventory_readiness_report(store=self.graph.store, as_of=self.now - timedelta(days=8))

        self.assertNotIn(str(foreign_unit.pk), [item.stock_unit_id for item in report.snapshots])
        self.assertTrue(all(item.label_maturity_state == "future_stock_snapshot_missing" for item in report.snapshots))
        with self.assertRaisesRegex(ValueError, "future"):
            build_inventory_readiness_report(store=self.graph.store, as_of=self.now + timedelta(minutes=1))
