"""Extend the local Rupkotha synthetic history without reseeding existing rows.

The command is deliberately narrower than ``seed_rupkotha_data``.  It only
creates new, deterministically keyed records after the reviewed seed window,
and requires an explicit local-database confirmation before writes.
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from apps.accounts.models import Account, Store
from apps.catalog.models import Product, ProductVariant
from apps.customers.models import Customer
from apps.expenses.models import Expense
from apps.inventory.models import InventoryMovement, StockUnit
from apps.notifications.services import emit_event
from apps.orders.models import OrderItem, OrderStatusEvent, SalesOrder


TARGET_EMAIL = "moniraislam793@gmail.com"
TARGET_STORE = "Rupkotha"
TARGET_DB_ENV = "SELLEROS_RUPKOTHA_DATABASE_NAME"
SEED_PREFIX = "RUP-SYN-ORD-"
EXPENSE_PREFIX = "RUP-SYN-EXT-EXP-"
EXTENSION_ANCHOR = date(2026, 8, 28)
DEFAULT_END = date(2026, 12, 5)
TZ = ZoneInfo("Asia/Dhaka")
MONEY = Decimal("0.01")

CHANNELS = (
    SalesOrder.Channel.FACEBOOK,
    SalesOrder.Channel.INSTAGRAM,
    SalesOrder.Channel.WHATSAPP,
    SalesOrder.Channel.MARKETPLACE,
)
PAYMENT_METHODS = (
    SalesOrder.PaymentMethod.CASH_ON_DELIVERY,
    SalesOrder.PaymentMethod.MOBILE_WALLET,
    SalesOrder.PaymentMethod.BANK_TRANSFER,
)
EXPENSE_CATEGORIES = (
    "Facebook advertising",
    "Packaging materials",
    "Courier expenses",
    "Transportation",
    "Warehouse rent",
    "Staff salaries",
    "Internet bills",
)


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


def local_datetime(day: date, hour: int) -> datetime:
    return datetime.combine(day, time(hour, 15), tzinfo=TZ)


class Command(BaseCommand):
    help = "Extend the local Rupkotha synthetic history without reseeding existing records."

    def add_arguments(self, parser):
        parser.add_argument("--start", default=EXTENSION_ANCHOR.isoformat())
        parser.add_argument("--end", default=DEFAULT_END.isoformat())
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--confirm-rupkotha", action="store_true")
        parser.add_argument("--deterministic", action="store_true", default=True)
        parser.add_argument(
            "--rollback-path",
            default="backend/var/recent-dataset-extension/rollback.json",
        )

    def handle(self, *args, **options):
        if options["dry_run"] == options["apply"]:
            raise CommandError("Choose exactly one of --dry-run or --apply.")
        start = self._parse_date(options["start"], "--start")
        end = self._parse_date(options["end"], "--end")
        if start < EXTENSION_ANCHOR:
            raise CommandError(
                f"The extension cannot rewrite history before {EXTENSION_ANCHOR.isoformat()}."
            )
        if end < start:
            raise CommandError("--end must not precede --start.")
        latest_completed = timezone.localdate(timezone=TZ) - timedelta(days=1)
        if end > latest_completed:
            raise CommandError(
                f"--end must not exceed the latest completed store-local day ({latest_completed.isoformat()})."
            )
        self._require_safe_target(options["confirm_rupkotha"])
        owner, store = self._load_exact_store()
        products, variants, stocks = self._load_verified_catalogue(store)
        customers = list(Customer.objects.filter(store=store).order_by("email"))
        if len(customers) < 50:
            raise CommandError("The verified Rupkotha customer base is unexpectedly incomplete.")
        self._verify_legacy_orders(store)
        plan = self._build_plan(start, end, owner, store, products, variants, stocks, customers)
        summary = plan["summary"]
        self.stdout.write(self.style.WARNING("SYNTHETIC DATA — NOT SELLER PERFORMANCE"))
        self.stdout.write(
            f"Plan: {summary['orders']} orders ({summary['delivered_orders']} delivered, "
            f"{summary['cancelled_orders']} cancelled, {summary['pending_orders']} pending), "
            f"{summary['items']} items, {summary['expenses']} expenses, "
            f"{summary['movement_count']} inventory deductions over "
            f"{start.isoformat()}..{end.isoformat()}."
        )
        if options["dry_run"]:
            return
        with transaction.atomic():
            self._repair_existing_extension_history(store)
            result = self._apply_plan(plan, owner, store, stocks)
            emit_event(
                store=store,
                event_type="ROUTINE_ACTIVITY",
                severity="INFO",
                title="Recent synthetic history added",
                message=(
                    "Rupkotha synthetic history now includes recent orders and expenses "
                    "through the verified local cutoff."
                ),
                event_key="RUP-SYN-EXT-READY-20261205",
            )
        rollback_path = self._write_rollback_manifest(options["rollback_path"], result)
        self.stdout.write(
            self.style.SUCCESS(
                f"Applied {result['orders']} orders, {result['items']} items, "
                f"{result['expenses']} expenses and {result['movements']} movements. "
                f"Rollback manifest: {rollback_path}"
            )
        )

    @staticmethod
    def _parse_date(value: str, flag: str) -> date:
        try:
            return date.fromisoformat(value)
        except (TypeError, ValueError) as error:
            raise CommandError(f"{flag} must use YYYY-MM-DD.") from error

    @staticmethod
    def _require_safe_target(confirmed: bool):
        if not confirmed:
            raise CommandError("Pass --confirm-rupkotha to confirm persistent synthetic insertion.")
        if not settings.DEBUG:
            raise CommandError("Recent synthetic extension is local-only and requires DEBUG=True.")
        name = str(connection.settings_dict.get("NAME", ""))
        host = str(connection.settings_dict.get("HOST", ""))
        expected = os.environ.get(TARGET_DB_ENV, "").strip()
        if name not in {"selleros_dev", "selleros_local"} or host not in {"", "127.0.0.1", "localhost"}:
            raise CommandError("Refusing a non-local or production-like database target.")
        if expected != name:
            raise CommandError(f"{TARGET_DB_ENV} must exactly match the current local database name.")

    @staticmethod
    def _load_exact_store():
        owner = Account.objects.filter(email__iexact=TARGET_EMAIL).first()
        if owner is None:
            raise CommandError("The authorized Rupkotha owner account was not found.")
        store = Store.objects.filter(owner=owner, name=TARGET_STORE).first()
        if store is None:
            raise CommandError("The authorized Rupkotha store was not found.")
        configured_id = str(getattr(settings, "TRUSTED_SYNTHETIC_DEMO_STORE_ID", "")).lower()
        if configured_id != str(store.pk).lower():
            raise CommandError("The configured trusted store UUID does not match Rupkotha.")
        if store.currency_code != "BDT" or store.timezone != "Asia/Dhaka":
            raise CommandError("Rupkotha store currency/timezone provenance is invalid.")
        return owner, store

    @staticmethod
    def _load_verified_catalogue(store):
        manifest = getattr(settings, "TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS", {})
        products = {
            product.sku: product
            for product in Product.objects.filter(store=store, sku__in=manifest).order_by("sku")
        }
        if set(products) != set(manifest) or len(products) != 80:
            raise CommandError("The exact 80-product trusted catalogue is incomplete.")
        if any(str(products[sku].pk).lower() != str(product_id).lower() for sku, product_id in manifest.items()):
            raise CommandError("Trusted product UUID provenance does not match the local catalogue.")
        variants = {
            product.pk: list(ProductVariant.objects.filter(product=product).order_by("sku"))
            for product in products.values()
        }
        stocks = {}
        for product in products.values():
            targets = variants[product.pk] if product.has_variants else [None]
            for variant in targets:
                stock = StockUnit.objects.filter(store=store, product=product, variant=variant).first()
                if stock is None:
                    raise CommandError(f"Missing stock unit for trusted product {product.sku}.")
                stocks[(product.pk, variant.pk if variant else None)] = stock
        return list(products.values()), variants, stocks

    @staticmethod
    def _verify_legacy_orders(store):
        refs = set(
            SalesOrder.objects.filter(
                store=store, external_order_reference__startswith=SEED_PREFIX
            ).values_list("external_order_reference", flat=True)
        )
        legacy_refs = {
            reference
            for reference in refs
            if reference[len(SEED_PREFIX) :].isdigit()
            and int(reference[len(SEED_PREFIX) :]) <= 2000
        }
        expected = {f"{SEED_PREFIX}{index:04d}" for index in range(1, 2001)}
        if legacy_refs != expected:
            raise CommandError("The reviewed 2,000-order seed is not contiguous; no extension was attempted.")

    def _build_plan(self, start, end, owner, store, products, variants, stocks, customers):
        existing_refs = set(
            SalesOrder.objects.filter(
                store=store, external_order_reference__startswith=SEED_PREFIX
            ).values_list("external_order_reference", flat=True)
        )
        existing_expenses = set(
            Expense.objects.filter(
                store=store, receipt_reference__startswith=EXPENSE_PREFIX
            ).values_list("receipt_reference", flat=True)
        )
        available = {key: stock.quantity_on_hand for key, stock in stocks.items()}
        orders = []
        items = []
        order_item_specs = []
        events = []
        movements = []
        expenses = []
        day = start
        while day <= end:
            day_offset = (day - EXTENSION_ANCHOR).days
            for ordinal in range(3):
                number = 2001 + (day - EXTENSION_ANCHOR).days * 3 + ordinal
                reference = f"{SEED_PREFIX}{number:04d}"
                if reference in existing_refs:
                    day_offset += 0
                    continue
                status = SalesOrder.Status.DELIVERED
                if ordinal == 1 and day_offset % 9 == 0:
                    status = SalesOrder.Status.CANCELLED
                elif ordinal == 2 and day_offset % 12 == 0:
                    status = SalesOrder.Status.PENDING
                created_at = local_datetime(day, 9 + ordinal * 3)
                chosen = self._choose_lines(products, variants, available, day_offset, ordinal, status)
                if not chosen:
                    raise CommandError(f"Insufficient stock to build deterministic order {reference}.")
                gross = sum((qty * product.selling_price for product, _variant, _key, qty in chosen), Decimal("0.00"))
                discount = money(min(gross * Decimal("0.05"), Decimal("500.00"))) if (day_offset + ordinal) % 4 == 0 else Decimal("0.00")
                delivery = money(Decimal(70 + ((day_offset + ordinal) % 5) * 15))
                order = SalesOrder(
                    store=store,
                    customer=customers[(day_offset * 7 + ordinal * 19) % len(customers)],
                    status=status,
                    currency_code="BDT",
                    order_discount=discount,
                    seller_delivery_cost=delivery,
                    order_channel=CHANNELS[(day_offset + ordinal) % len(CHANNELS)],
                    external_order_reference=reference,
                    order_internal_note="Synthetic recent history; not a real customer transaction.",
                    courier_name=("Pathao Courier", "Steadfast", "RedX", "Paperfly")[(day_offset + ordinal) % 4] if status == SalesOrder.Status.DELIVERED else "",
                    tracking_reference=f"RUP-TRK-{number:05d}" if status == SalesOrder.Status.DELIVERED else "",
                    payment_method=PAYMENT_METHODS[(day_offset + ordinal) % len(PAYMENT_METHODS)],
                    payment_status=SalesOrder.PaymentStatus.PAID if status == SalesOrder.Status.DELIVERED else SalesOrder.PaymentStatus.NOT_RECORDED,
                    payment_reference=f"RUP-PAY-{number:05d}" if status == SalesOrder.Status.DELIVERED else "",
                    confirmed_at=(created_at + timedelta(hours=1)) if status == SalesOrder.Status.DELIVERED else None,
                    delivered_at=(created_at + timedelta(hours=6)) if status == SalesOrder.Status.DELIVERED else None,
                    cancelled_at=(created_at + timedelta(hours=3)) if status == SalesOrder.Status.CANCELLED else None,
                    created_at=created_at,
                    updated_at=created_at,
                )
                orders.append(order)
                allocations = self._allocate_discount(chosen, discount)
                for line_index, (product, variant, key, quantity) in enumerate(chosen):
                    item_specs = {
                        "product": product,
                        "variant": variant,
                        "key": key,
                        "quantity": quantity,
                        "discount": allocations[line_index],
                        "created_at": created_at,
                    }
                    order_item_specs.append(item_specs)
                    if status == SalesOrder.Status.DELIVERED:
                        available[key] -= quantity
                event_specs = []
                if status == SalesOrder.Status.CANCELLED:
                    event_specs.append(("PENDING", "CANCELLED", created_at + timedelta(hours=3)))
                elif status == SalesOrder.Status.DELIVERED:
                    event_specs.extend(
                        (from_status, to_status, created_at + delta)
                        for from_status, to_status, delta in (
                            ("PENDING", "CONFIRMED", timedelta(hours=1)),
                            ("CONFIRMED", "PROCESSING", timedelta(hours=2)),
                            ("PROCESSING", "SHIPPED", timedelta(hours=4)),
                            ("SHIPPED", "DELIVERED", timedelta(hours=6)),
                        )
                    )
                events.append((order, event_specs))
                movements.append((order, chosen, created_at + timedelta(hours=6) if status == SalesOrder.Status.DELIVERED else None))
            if day_offset % 7 in {0, 3}:
                reference = f"{EXPENSE_PREFIX}{day.strftime('%Y%m%d')}-{day_offset % 7}"
                if reference not in existing_expenses:
                    expenses.append(
                        Expense(
                            store=store,
                            description=f"Synthetic recent {EXPENSE_CATEGORIES[day_offset % len(EXPENSE_CATEGORIES)]}",
                            category=EXPENSE_CATEGORIES[day_offset % len(EXPENSE_CATEGORIES)],
                            amount=money(Decimal(900 + (day_offset * 173) % 12500)),
                            incurred_on=day,
                            vendor_label="Synthetic Bangladesh Vendor",
                            payment_method=("BANK_TRANSFER", "MOBILE_WALLET", "CASH")[day_offset % 3],
                            receipt_reference=reference,
                            recorded_by=owner,
                        )
                    )
            day += timedelta(days=1)
        return {
            "orders": orders,
            "order_item_specs": order_item_specs,
            "events": events,
            "movements": movements,
            "expenses": expenses,
            "stocks": stocks,
            "summary": {
                "orders": len(orders),
                "delivered_orders": sum(order.status == SalesOrder.Status.DELIVERED for order in orders),
                "cancelled_orders": sum(order.status == SalesOrder.Status.CANCELLED for order in orders),
                "pending_orders": sum(order.status == SalesOrder.Status.PENDING for order in orders),
                "items": len(order_item_specs),
                "expenses": len(expenses),
                "movement_count": sum(len(chosen) for order, chosen, at in movements if at is not None),
            },
        }

    @staticmethod
    def _repair_existing_extension_history(store):
        """Repair timestamps if an interrupted run was created by an older build."""
        extension_orders = SalesOrder.objects.filter(
            store=store, external_order_reference__startswith=SEED_PREFIX
        ).order_by("external_order_reference")
        for order in extension_orders.iterator(chunk_size=200):
            try:
                number = int(order.external_order_reference[len(SEED_PREFIX) :])
            except (TypeError, ValueError):
                continue
            if number < 2001:
                continue
            day = EXTENSION_ANCHOR + timedelta(days=(number - 2001) // 3)
            ordinal = (number - 2001) % 3
            created = local_datetime(day, 9 + ordinal * 3)
            confirmed = created + timedelta(hours=1) if order.status == SalesOrder.Status.DELIVERED else None
            delivered = created + timedelta(hours=6) if order.status == SalesOrder.Status.DELIVERED else None
            cancelled = created + timedelta(hours=3) if order.status == SalesOrder.Status.CANCELLED else None
            updated = delivered or cancelled or created
            SalesOrder.objects.filter(pk=order.pk).update(
                created_at=created,
                updated_at=updated,
                confirmed_at=confirmed,
                delivered_at=delivered,
                cancelled_at=cancelled,
            )
            OrderItem.objects.filter(order=order).update(created_at=created)
            event_times = {
                "CONFIRMED": created + timedelta(hours=1),
                "PROCESSING": created + timedelta(hours=2),
                "SHIPPED": created + timedelta(hours=4),
                "DELIVERED": created + timedelta(hours=6),
                "CANCELLED": created + timedelta(hours=3),
            }
            for event in OrderStatusEvent.objects.filter(order=order):
                occurred = event_times.get(event.to_status)
                if occurred:
                    OrderStatusEvent.objects.filter(pk=event.pk).update(
                        occurred_at=occurred, created_at=occurred, updated_at=occurred
                    )
        for expense in Expense.objects.filter(
            store=store, receipt_reference__startswith=EXPENSE_PREFIX
        ).only("pk", "incurred_on"):
            Expense.objects.filter(pk=expense.pk).update(
                created_at=local_datetime(expense.incurred_on, 18),
                updated_at=local_datetime(expense.incurred_on, 18),
            )

    @staticmethod
    def _choose_lines(products, variants, available, day_offset, ordinal, status):
        candidates = []
        for shift in range(len(products)):
            product = products[(day_offset * 5 + ordinal * 17 + shift) % len(products)]
            # Delivered synthetic history must have a trusted immutable cost
            # snapshot.  Products intentionally seeded without a unit cost
            # remain eligible for non-delivered demo orders, but are never
            # selected for new delivered evidence.
            if status == SalesOrder.Status.DELIVERED and product.unit_cost is None:
                continue
            product_variants = variants[product.pk]
            variant = product_variants[(day_offset + ordinal + shift) % len(product_variants)] if product_variants else None
            key = (product.pk, variant.pk if variant else None)
            quantity = 1 + ((day_offset + ordinal + shift) % 2)
            if status != SalesOrder.Status.DELIVERED or available.get(key, 0) >= quantity:
                candidates.append((product, variant, key, quantity))
            if len(candidates) >= 2:
                break
        if status == SalesOrder.Status.DELIVERED:
            return candidates
        return candidates[: 1 + ((day_offset + ordinal) % 2)]

    @staticmethod
    def _allocate_discount(chosen, discount):
        if not discount:
            return [Decimal("0.00") for _ in chosen]
        gross = sum((qty * product.selling_price for product, _variant, _key, qty in chosen), Decimal("0.00"))
        allocations = [money(discount * (qty * product.selling_price) / gross) for product, _variant, _key, qty in chosen]
        allocations[-1] = money(discount - sum(allocations[:-1], Decimal("0.00")))
        return allocations

    def _apply_plan(self, plan, owner, store, stocks):
        orders = plan["orders"]
        order_timing = {
            order.external_order_reference: (
                order.created_at,
                order.updated_at,
                order.confirmed_at,
                order.delivered_at,
                order.cancelled_at,
            )
            for order in orders
        }
        SalesOrder.objects.bulk_create(orders, batch_size=200)
        for order in orders:
            created_at, updated_at, confirmed_at, delivered_at, cancelled_at = order_timing[
                order.external_order_reference
            ]
            SalesOrder.objects.filter(pk=order.pk).update(
                created_at=created_at,
                updated_at=updated_at,
                confirmed_at=confirmed_at,
                delivered_at=delivered_at,
                cancelled_at=cancelled_at,
            )
        item_by_order = {}
        cursor = 0
        item_rows = []
        for order in orders:
            line_count = len(plan["movements"][orders.index(order)][1])
            specs = plan["order_item_specs"][cursor : cursor + line_count]
            cursor += line_count
            rows = [
                OrderItem(
                    order=order,
                    product=spec["product"],
                    variant=spec["variant"],
                    product_name_snapshot=spec["product"].name,
                    variant_name_snapshot=spec["variant"].name if spec["variant"] else None,
                    quantity=spec["quantity"],
                    selling_price_snapshot=spec["product"].selling_price,
                    unit_cost_snapshot=spec["product"].unit_cost,
                    discount_allocation=spec["discount"],
                )
                for spec in specs
            ]
            item_rows.extend(rows)
            item_by_order[order.pk] = rows
        OrderItem.objects.bulk_create(item_rows, batch_size=500)
        for order in orders:
            created_at = order_timing[order.external_order_reference][0]
            OrderItem.objects.filter(order=order).update(created_at=created_at)
        event_rows = []
        for order, event_specs in plan["events"]:
            event_rows.extend(
                OrderStatusEvent(order=order, from_status=from_status, to_status=to_status, initiated_by=owner)
                for from_status, to_status, _occurred in event_specs
            )
        OrderStatusEvent.objects.bulk_create(event_rows, batch_size=500)
        movement_rows = []
        for order, chosen, occurred in plan["movements"]:
            if occurred is None:
                continue
            for index, (product, variant, key, quantity) in enumerate(chosen):
                item = item_by_order[order.pk][index]
                movement_rows.append(
                    InventoryMovement(
                        store=store,
                        stock_unit=stocks[key],
                        order_item=item,
                        movement_type=InventoryMovement.MovementType.ORDER_CONFIRMATION_DEDUCTION,
                        quantity_delta=-quantity,
                        operation_id=uuid.uuid5(uuid.NAMESPACE_URL, f"selleros:recent:{order.external_order_reference}:{index}"),
                        reason="RUP-SYN recent order confirmation",
                        created_by=owner,
                    )
                )
        InventoryMovement.objects.bulk_create(movement_rows, batch_size=500)
        Expense.objects.bulk_create(plan["expenses"], batch_size=100)

        # auto_now fields are intentionally corrected after bulk insertion so the
        # evidence reflects the synthetic chronology rather than command time.
        for order, event_specs in plan["events"]:
            for event, (_from_status, to_status, occurred) in zip(
                OrderStatusEvent.objects.filter(order=order).order_by("created_at"), event_specs
            ):
                OrderStatusEvent.objects.filter(pk=event.pk).update(
                    occurred_at=occurred, created_at=occurred, updated_at=occurred
                )
            SalesOrder.objects.filter(pk=order.pk).update(
                updated_at=order_timing[order.external_order_reference][1]
            )
        for order, _chosen, occurred in plan["movements"]:
            if occurred is not None:
                InventoryMovement.objects.filter(
                    order_item__order=order, reason="RUP-SYN recent order confirmation"
                ).update(occurred_at=occurred, created_at=occurred, updated_at=occurred)
        for key, stock in stocks.items():
            deduction = sum(
                -movement.quantity_delta
                for movement in movement_rows
                if movement.stock_unit_id == stock.pk
            )
            if deduction:
                StockUnit.objects.filter(pk=stock.pk).update(quantity_on_hand=stock.quantity_on_hand - deduction)
        result = {
            "orders": len(orders),
            "items": len(item_rows),
            "expenses": len(plan["expenses"]),
            "movements": len(movement_rows),
            "order_references": [order.external_order_reference for order in orders],
            "expense_references": [expense.receipt_reference for expense in plan["expenses"]],
        }
        return result

    @staticmethod
    def _write_rollback_manifest(raw_path, result):
        path = Path(raw_path)
        if not path.is_absolute():
            path = Path.cwd() / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        return path
