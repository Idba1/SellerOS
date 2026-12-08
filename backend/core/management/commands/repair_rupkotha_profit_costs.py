"""Complete recoverable costs for the existing local Rupkotha demo.

The original synthetic seed deliberately left four products without costs to
exercise the incomplete-profit disclosure.  The owner has now requested a
usable profit demonstration, so this command applies only the deterministic
costs from that seed formula to those exact synthetic rows.  It never changes
prices, known snapshots, orders, or non-synthetic seller records.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.accounts.models import Account, Store
from apps.catalog.models import Product
from apps.orders.models import OrderItem


TARGET_DB = "selleros_dev"
TARGET_EMAIL = "moniraislam793@gmail.com"
TARGET_STORE = "Rupkotha"
ORDER_PREFIX = "RUP-SYN-ORD-"

# These values are the original seed formula evaluated for the four rows that
# were intentionally omitted (price * 0.38 + (index % 5) * 17).
REPAIR_MANIFEST = {
    "RUP-SYN-P-075": {
        "name": "Phone Cover 4",
        "selling_price": Decimal("1938.00"),
        "unit_cost": Decimal("804.44"),
    },
    "RUP-SYN-P-077": {
        "name": "Kitchen Accessories 4",
        "selling_price": Decimal("2212.00"),
        "unit_cost": Decimal("857.56"),
    },
    "RUP-SYN-P-079": {
        "name": "Eid Gift Box 4",
        "selling_price": Decimal("2486.00"),
        "unit_cost": Decimal("995.68"),
    },
    "RUP-SYN-P-080": {
        "name": "Desk Organizer 4",
        "selling_price": Decimal("2623.00"),
        "unit_cost": Decimal("1064.74"),
    },
}


class Command(BaseCommand):
    help = "Repair recoverable synthetic product costs and order-item snapshots for local Rupkotha."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report the exact repair without writing (default).")
        parser.add_argument("--apply", action="store_true", help="Persist the verified local repair.")
        parser.add_argument("--confirm-local", action="store_true", help="Confirm selleros_dev and the Rupkotha owner/store.")
        parser.add_argument("--rollback-path", default="", help="Private path for the rollback manifest.")

    def handle(self, *args, **options):
        if options["dry_run"] and options["apply"]:
            raise CommandError("Choose either --dry-run or --apply, not both.")
        applying = bool(options["apply"])
        if applying and not options["confirm_local"]:
            raise CommandError("Persistent repair requires --confirm-local.")
        store = self._verify_target(applying)
        plan = self._plan(store)
        self._report(store, plan, applying)
        if not applying:
            return
        rollback_path = self._write_rollback_manifest(store, plan, options["rollback_path"])
        with transaction.atomic():
            for row in plan:
                Product.objects.filter(pk=row["product"].pk, unit_cost__isnull=True).update(
                    unit_cost=row["expected_cost"]
                )
                OrderItem.objects.filter(pk__in=row["item_ids"], unit_cost_snapshot__isnull=True).update(
                    unit_cost_snapshot=row["expected_cost"]
                )
        self.stdout.write(self.style.SUCCESS(
            f"Applied {sum(row['product_needs_repair'] for row in plan)} product-cost repairs and "
            f"{sum(len(row['item_ids']) for row in plan)} order-item snapshot repairs."
        ))
        self.stdout.write(f"Rollback manifest: {rollback_path}")

    def _verify_target(self, applying: bool):
        db = connection.settings_dict
        if str(db.get("NAME", "")) != TARGET_DB or str(db.get("HOST", "")) not in {"", "127.0.0.1", "localhost"}:
            raise CommandError("Refusing a non-local database; expected selleros_dev on loopback.")
        if applying and not settings.DEBUG:
            raise CommandError("Persistent local repair requires DEBUG=True.")
        owner = Account.objects.filter(email__iexact=TARGET_EMAIL).first()
        store = Store.objects.filter(owner=owner, name=TARGET_STORE).first() if owner else None
        if store is None:
            raise CommandError("The exact Rupkotha owner/store was not found.")
        return store

    def _plan(self, store):
        plan = []
        for sku, expected in REPAIR_MANIFEST.items():
            product = Product.objects.filter(store=store, sku=sku).first()
            if product is None:
                raise CommandError(f"Missing expected synthetic product {sku}.")
            if product.name != expected["name"] or product.selling_price != expected["selling_price"]:
                raise CommandError(f"Refusing repair: {sku} no longer matches its reviewed seed evidence.")
            if product.unit_cost not in (None, expected["unit_cost"]):
                raise CommandError(f"Refusing repair: {sku} has an unexpected existing catalogue cost.")
            items = OrderItem.objects.filter(
                order__store=store,
                order__external_order_reference__startswith=ORDER_PREFIX,
                product=product,
            )
            unexpected = items.exclude(unit_cost_snapshot__isnull=True).exclude(unit_cost_snapshot=expected["unit_cost"])
            if unexpected.exists():
                raise CommandError(f"Refusing repair: {sku} has an unexpected historical cost snapshot.")
            plan.append({
                "product": product,
                "expected_cost": expected["unit_cost"],
                "product_needs_repair": product.unit_cost is None,
                "item_ids": list(items.filter(unit_cost_snapshot__isnull=True).values_list("pk", flat=True)),
            })
        return plan

    def _report(self, store, plan, applying):
        self.stdout.write(
            f"Target {TARGET_DB}/{store.name} ({store.pk}); "
            f"products={len(plan)}; missing_catalogue_costs={sum(row['product_needs_repair'] for row in plan)}; "
            f"missing_synthetic_snapshots={sum(len(row['item_ids']) for row in plan)}; "
            f"mode={'APPLY' if applying else 'DRY-RUN'}"
        )
        for row in plan:
            self.stdout.write(f"{row['product'].sku}: BDT {row['expected_cost']}; snapshots={len(row['item_ids'])}")

    def _write_rollback_manifest(self, store, plan, requested):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = Path(requested) if requested else Path(settings.BASE_DIR) / "var" / "profit-cost-correction" / f"rollback-{stamp}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        records = []
        for row in plan:
            product = row["product"]
            records.append({
                "product_id": str(product.pk),
                "sku": product.sku,
                "previous_unit_cost": str(product.unit_cost) if product.unit_cost is not None else None,
                "order_item_ids": [str(item_id) for item_id in row["item_ids"]],
                "previous_snapshot_cost": None,
            })
        path.write_text(json.dumps({
            "format": "selleros-rupkotha-profit-cost-repair-v1",
            "database": TARGET_DB,
            "store_id": str(store.pk),
            "owner_email": TARGET_EMAIL,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "records": records,
        }, indent=2), encoding="utf-8")
        return str(path)
