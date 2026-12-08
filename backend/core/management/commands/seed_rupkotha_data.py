"""Populate the configured local database with a deterministic Rupkotha demo.

This command is intentionally separate from the disposable ``seed_demo_data``
workflow.  It only creates records carrying the ``RUP-SYN`` provenance prefix;
it never deletes, truncates, or resets existing seller data.
"""
from __future__ import annotations

import os
import random
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.accounts.models import Account, Store
from apps.catalog.models import Product, ProductVariant
from apps.catalog.synthetic_catalogue import category_for_product
from apps.customers.models import Customer
from apps.expenses.models import Expense
from apps.inventory.models import InventoryMovement, StockUnit
from apps.notifications.models import NotificationEvent, NotificationReceipt
from apps.notifications.services import emit_event
from apps.orders.models import OrderItem, OrderStatusEvent, SalesOrder


SEED_PREFIX = "RUP-SYN"
TARGET_EMAIL = "moniraislam793@gmail.com"
TARGET_STORE = "Rupkotha"
TARGET_DB_ENV = "SELLEROS_RUPKOTHA_DATABASE_NAME"
PASSWORD_ENV = "RUPKOTHA_SEED_PASSWORD"
LOCAL_DB_NAMES = {"selleros_dev", "selleros_local"}
BASE_DATE = date(2025, 1, 1)
HISTORY_DAYS = 600
TZ = ZoneInfo("Asia/Dhaka")
MONEY = Decimal("0.01")

CATEGORIES = (
    "Women's Fashion",
    "Men's Fashion",
    "Traditional Clothing",
    "Jewelry",
    "Bags & Accessories",
    "Beauty & Skincare",
    "Footwear",
    "Home & Lifestyle",
    "Electronics Accessories",
    "Gifts & Lifestyle",
)
PRODUCT_NAMES = (
    "Jamdani Saree", "Cotton Saree", "Printed Three Piece", "Embroidered Kurti",
    "Salwar Kameez", "Chiffon Hijab", "Cotton Panjabi", "Casual T-shirt",
    "Women's Handbag", "Leather Wallet", "Fashion Earrings", "Bangles",
    "Sneakers", "Sandals", "Phone Cover", "Wireless Earbuds",
    "Kitchen Accessories", "Aloe Vera Skincare Set", "Eid Gift Box", "Desk Organizer",
)
FIRST_NAMES = ("Ayesha", "Nusrat", "Fahim", "Sadia", "Rafi", "Mim", "Tanvir", "Jannat", "Nabil", "Sumaiya")
LAST_NAMES = ("Rahman", "Akter", "Hossain", "Islam", "Chowdhury", "Ahmed", "Sultana", "Khan", "Begum", "Hasan")
LOCATIONS = ("Dhaka", "Savar", "Gazipur", "Narayanganj", "Chattogram", "Sylhet", "Rajshahi", "Khulna", "Rangpur", "Cumilla", "Mymensingh", "Bogura")
EXPENSE_CATEGORIES = (
    "Facebook advertising", "Social media promotion", "Packaging materials", "Courier expenses",
    "Transportation", "Warehouse rent", "Staff salaries", "Internet bills", "Electricity bills",
    "Office supplies", "Photography and content creation", "Business maintenance",
)
COURIERS = ("Pathao Courier", "Steadfast", "RedX", "Paperfly")
PAYMENT_METHODS = (
    SalesOrder.PaymentMethod.CASH_ON_DELIVERY,
    SalesOrder.PaymentMethod.MOBILE_WALLET,
    SalesOrder.PaymentMethod.BANK_TRANSFER,
)


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


class Command(BaseCommand):
    help = "Populate the current local PostgreSQL database with synthetic Rupkotha records."

    def add_arguments(self, parser):
        parser.add_argument(
            "--confirm-rupkotha",
            action="store_true",
            help="Confirm the exact configured local database and persistent synthetic insertion.",
        )
        parser.add_argument(
            "--hosted-demo",
            action="store_true",
            help="Allow an explicitly configured hosted synthetic demo database (never a reset).",
        )

    def handle(self, *args, **options):
        self._require_safe_target(options["confirm_rupkotha"], options["hosted_demo"])
        self.random = random.Random(3312026)
        with transaction.atomic():
            owner, store = self._ensure_account_and_store()
            products, stock_units = self._ensure_products(store)
            customers = self._ensure_customers(store)
            self._ensure_expenses(owner, store)
            self._ensure_orders(owner, store, products, stock_units, customers)
            self._ensure_notifications(owner, store, stock_units)
        self._report(store)

    @staticmethod
    def _require_safe_target(confirmed: bool, hosted_demo: bool):
        database_name = str(connection.settings_dict.get("NAME", ""))
        database_host = str(connection.settings_dict.get("HOST", ""))
        expected_name = os.environ.get(TARGET_DB_ENV, "").strip()
        deployment_demo = os.environ.get("SELLEROS_DEPLOYMENT_DEMO", "false").strip().lower() == "true"
        if not confirmed:
            raise CommandError("Pass --confirm-rupkotha to confirm persistent synthetic insertion.")
        if hosted_demo:
            if settings.DEBUG or not deployment_demo:
                raise CommandError("Hosted demo seeding requires DEBUG=False and SELLEROS_DEPLOYMENT_DEMO=true.")
            if not expected_name or database_name != expected_name:
                raise CommandError(f"{TARGET_DB_ENV} must exactly match the hosted database name.")
        else:
            if not settings.DEBUG:
                raise CommandError("Local persistent demo loading requires DEBUG=True.")
            if database_name not in LOCAL_DB_NAMES or database_host not in {"", "127.0.0.1", "localhost"}:
                raise CommandError("Rupkotha seeding accepts only the configured local PostgreSQL database.")
            if expected_name != database_name:
                raise CommandError(f"{TARGET_DB_ENV} must exactly match the current local database name.")
        if database_name in {"postgres", "production", "selleros_prod", "selleros_test"}:
            raise CommandError("Refusing a production-like database target.")

    def _ensure_account_and_store(self):
        owner = Account.objects.filter(email__iexact=TARGET_EMAIL).first()
        if owner is None:
            password = os.environ.get(PASSWORD_ENV, "").strip()
            if len(password) < 12:
                raise CommandError(f"{PASSWORD_ENV} must be supplied (12+ characters) when creating the target account.")
            owner = Account.objects.create_user(
                TARGET_EMAIL,
                password,
                display_name="Monira Islam",
            )
        else:
            if owner.display_name != "Monira Islam":
                owner.display_name = "Monira Islam"
                owner.save(update_fields={"display_name", "updated_at"})
        store = Store.objects.filter(owner=owner).first()
        if store is None:
            store = Store.objects.create(
                owner=owner,
                name=TARGET_STORE,
                timezone="Asia/Dhaka",
                currency_code="BDT",
                business_category="Bangladeshi online retail and social commerce",
                primary_channel=Store.Channel.FACEBOOK,
                business_contact_email=TARGET_EMAIL,
                description="Synthetic demonstration workspace; records are fictional.",
            )
        elif store.name != TARGET_STORE:
            raise CommandError("Target account already owns a different store; no rename or replacement was attempted.")
        return owner, store

    def _ensure_products(self, store):
        products = {}
        stock_units = {}
        for index in range(80):
            sku = f"{SEED_PREFIX}-P-{index + 1:03d}"
            product = Product.objects.filter(store=store, sku=sku).first()
            if product is None:
                base_name = PRODUCT_NAMES[index % len(PRODUCT_NAMES)]
                suffix = f" {index // len(PRODUCT_NAMES) + 1}" if index >= len(PRODUCT_NAMES) else ""
                price = money(Decimal(350 + ((index * 137) % 2850)))
                # Every synthetic product has a deterministic cost so delivered
                # order snapshots remain complete for profit intelligence.
                unit_cost = money(price * Decimal("0.38") + Decimal((index % 5) * 17))
                product = Product.objects.create(
                    store=store,
                    name=f"{base_name}{suffix}",
                    sku=sku,
                    category=category_for_product(f"{base_name}{suffix}") or CATEGORIES[index % len(CATEGORIES)],
                    description=f"Fictional {(category_for_product(f'{base_name}{suffix}') or CATEGORIES[index % len(CATEGORIES)]).lower()} item for the Rupkotha synthetic demo.",
                    brand="Rupkotha Studio",
                    supplier_name="Synthetic Bangladesh Supply Co.",
                    selling_price=price,
                    unit_cost=unit_cost,
                    has_variants=index < 40,
                    is_active=True,
                )
            # The hosted synthetic demo owns its deterministic historical clock.
            # Repair only RUP-SYN rows created by an earlier seed run; seller
            # products are never rewritten by this command.
            historical_created = datetime.combine(
                BASE_DATE + timedelta(days=index % 30), time(8, 0), tzinfo=TZ
            )
            if product.sku and product.sku.startswith(f"{SEED_PREFIX}-") and product.created_at > historical_created:
                Product.objects.filter(pk=product.pk).update(
                    created_at=historical_created,
                    updated_at=historical_created,
                )
                product.created_at = historical_created
            products[index] = product
            variants = list(ProductVariant.objects.filter(product=product).order_by("sku"))
            if product.has_variants and not variants:
                for variant_index, label in enumerate(("Black / M", "Navy / L", "Maroon / XL"), 1):
                    variants.append(ProductVariant.objects.create(
                        product=product,
                        name=label,
                        sku=f"{SEED_PREFIX}-V-{index + 1:03d}-{variant_index}",
                        is_active=True,
                    ))
            targets = variants if product.has_variants else [None]
            for variant in targets:
                key = (product.pk, variant.pk if variant else None)
                stock = StockUnit.objects.filter(product=product, variant=variant).first()
                if stock is None:
                    opening = 55 + ((index * 11 + (variant.pk.int % 17 if variant else 0)) % 45)
                    stock = StockUnit.objects.create(
                        store=store,
                        product=product,
                        variant=variant,
                        quantity_on_hand=opening,
                        low_stock_threshold=8 + (index % 8),
                    )
                stock_units[key] = stock
                opening = InventoryMovement.objects.filter(stock_unit=stock, reason__startswith=f"{SEED_PREFIX} opening").first()
                if opening is None:
                    opening = InventoryMovement.objects.create(
                        store=store,
                        stock_unit=stock,
                        movement_type=InventoryMovement.MovementType.OPENING_BALANCE,
                        quantity_delta=stock.quantity_on_hand,
                        reason=f"{SEED_PREFIX} opening balance",
                        created_by=store.owner,
                    )
                opening_time = datetime.combine(BASE_DATE + timedelta(days=index % 30), time(9, 0), tzinfo=TZ)
                InventoryMovement.objects.filter(pk=opening.pk).update(
                    occurred_at=opening_time,
                    created_at=opening_time,
                    updated_at=opening_time,
                )
        return products, stock_units

    def _ensure_customers(self, store):
        customers = []
        for index in range(400):
            email = f"synthetic.rupkotha.{index + 1:04d}@example.test"
            customer = Customer.objects.filter(store=store, email=email).first()
            if customer is None:
                customer = Customer.objects.create(
                    store=store,
                    display_name=f"{FIRST_NAMES[index % len(FIRST_NAMES)]} {LAST_NAMES[(index * 3) % len(LAST_NAMES)]} {index + 1:03d}",
                    email=email,
                    phone=None,
                    acquisition_channel=("FACEBOOK", "INSTAGRAM", "MARKETPLACE", "WHATSAPP")[index % 4],
                )
            customers.append(customer)
        return customers

    def _ensure_expenses(self, owner, store):
        existing = set(Expense.objects.filter(store=store, receipt_reference__startswith=f"{SEED_PREFIX}-EXP-").values_list("receipt_reference", flat=True))
        records = []
        for index in range(250):
            reference = f"{SEED_PREFIX}-EXP-{index + 1:04d}"
            if reference in existing:
                continue
            incurred_on = BASE_DATE + timedelta(days=(index * 13 + index // 7) % HISTORY_DAYS)
            amount = money(Decimal(450 + ((index * 271) % 18500)))
            records.append(Expense(
                store=store,
                description=f"Synthetic {EXPENSE_CATEGORIES[index % len(EXPENSE_CATEGORIES)]} record {index + 1}",
                category=EXPENSE_CATEGORIES[index % len(EXPENSE_CATEGORIES)],
                amount=amount,
                incurred_on=incurred_on,
                vendor_label="Synthetic Bangladesh Vendor",
                payment_method=("BANK_TRANSFER", "MOBILE_WALLET", "CASH")[index % 3],
                receipt_reference=reference,
                recorded_by=owner,
            ))
        if records:
            Expense.objects.bulk_create(records, batch_size=200)

    def _ensure_orders(self, owner, store, products, stock_units, customers):
        self._repair_existing_order_history(store)
        existing_refs = set(SalesOrder.objects.filter(store=store, external_order_reference__startswith=f"{SEED_PREFIX}-ORD-").values_list("external_order_reference", flat=True))
        orders, items, events, movements = [], [], [], []
        demand = {}
        available = {key: stock.quantity_on_hand for key, stock in stock_units.items()}
        for index in range(2000):
            reference = f"{SEED_PREFIX}-ORD-{index + 1:04d}"
            if reference in existing_refs:
                continue
            is_cancelled = 1700 <= index < 1850
            is_pending = index >= 1950
            status = SalesOrder.Status.PENDING if is_pending else (SalesOrder.Status.CANCELLED if is_cancelled else SalesOrder.Status.DELIVERED)
            order_date = BASE_DATE + timedelta(days=(index * 7 + (index * index) % 29) % HISTORY_DAYS)
            created_at = datetime.combine(order_date, time(10 + index % 8, index % 60), tzinfo=TZ)
            customer = customers[index % len(customers)] if index < len(customers) else customers[(index * 17 + 3) % 380]
            chosen = []
            target_lines = 1 + (index % 3)
            candidates = list(range(70 if not is_cancelled and not is_pending else 80))
            self.random.shuffle(candidates)
            for product_index in candidates:
                product = products[product_index]
                variants = list(ProductVariant.objects.filter(product=product).order_by("sku"))
                variant = variants[index % len(variants)] if variants else None
                key = (product.pk, variant.pk if variant else None)
                quantity = 1 + ((index + product_index) % 3)
                if not is_cancelled and not is_pending and available.get(key, 0) < quantity:
                    continue
                chosen.append((product, variant, key, quantity))
                if len(chosen) >= target_lines:
                    break
            if not chosen:
                chosen = [(products[0], None, (products[0].pk, None), 1)]
            gross = sum((item[3] * item[0].selling_price for item in chosen), Decimal("0.00"))
            discount = money(min(gross * Decimal("0.06"), Decimal("420.00"))) if index % 5 == 0 else Decimal("0.00")
            delivery_cost = money(Decimal(65 + (index % 5) * 15))
            order = SalesOrder(
                store=store,
                customer=customer,
                status=status,
                currency_code="BDT",
                order_discount=discount,
                seller_delivery_cost=delivery_cost,
                order_channel=("FACEBOOK", "INSTAGRAM", "WHATSAPP", "MARKETPLACE")[index % 4],
                external_order_reference=reference,
                order_internal_note="Synthetic demonstration order; not a real customer transaction.",
                courier_name=COURIERS[index % len(COURIERS)] if status == SalesOrder.Status.DELIVERED else "",
                tracking_reference=f"RUP-TRK-{index + 1:05d}" if status == SalesOrder.Status.DELIVERED else "",
                payment_method=PAYMENT_METHODS[index % len(PAYMENT_METHODS)],
                payment_status=SalesOrder.PaymentStatus.PAID if status == SalesOrder.Status.DELIVERED else SalesOrder.PaymentStatus.NOT_RECORDED,
                payment_reference=f"RUP-PAY-{index + 1:05d}" if index % 3 else "",
                confirmed_at=(created_at + timedelta(hours=1)) if status != SalesOrder.Status.PENDING else None,
                delivered_at=(created_at + timedelta(days=2)) if status == SalesOrder.Status.DELIVERED else None,
                cancelled_at=(created_at + timedelta(hours=5)) if status == SalesOrder.Status.CANCELLED else None,
                created_at=created_at,
                updated_at=created_at,
            )
            orders.append(order)
            line_discounts = self._allocate_discount(chosen, discount)
            for line_index, (product, variant, key, quantity) in enumerate(chosen):
                item = OrderItem(
                    order=order,
                    product=product,
                    variant=variant,
                    product_name_snapshot=product.name,
                    variant_name_snapshot=variant.name if variant else None,
                    quantity=quantity,
                    selling_price_snapshot=product.selling_price,
                    unit_cost_snapshot=product.unit_cost,
                    discount_allocation=line_discounts[line_index],
                    created_at=created_at,
                )
                items.append(item)
                if status == SalesOrder.Status.DELIVERED:
                    available[key] -= quantity
                    demand[key] = demand.get(key, 0) + quantity
            if status == SalesOrder.Status.CANCELLED:
                event_time = created_at + timedelta(hours=5)
                events.append(OrderStatusEvent(order=order, from_status="PENDING", to_status="CANCELLED", initiated_by=owner, occurred_at=event_time, created_at=event_time, updated_at=event_time))
            elif status == SalesOrder.Status.DELIVERED:
                for event_index, to_status in enumerate(("CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED"), 1):
                    from_status = ("PENDING", "CONFIRMED", "PROCESSING", "SHIPPED")[event_index - 1]
                    event_time = created_at + timedelta(hours=event_index, days=event_index if to_status == "DELIVERED" else 0)
                    events.append(OrderStatusEvent(order=order, from_status=from_status, to_status=to_status, initiated_by=owner, occurred_at=event_time, created_at=event_time, updated_at=event_time))
                delivered_time = created_at + timedelta(days=2, hours=4)
                for line_index, item in enumerate(items[-len(chosen):]):
                    key = (item.product_id, item.variant_id)
                    movements.append(InventoryMovement(stock_unit=stock_units[key], order_item=item, store=store, movement_type=InventoryMovement.MovementType.ORDER_CONFIRMATION_DEDUCTION, quantity_delta=-item.quantity, operation_id=uuid.uuid5(uuid.NAMESPACE_URL, f"{SEED_PREFIX}:{reference}:{line_index}"), reason=f"{SEED_PREFIX} order confirmation", created_by=owner, occurred_at=delivered_time, created_at=delivered_time, updated_at=delivered_time))
        if orders:
            SalesOrder.objects.bulk_create(orders, batch_size=200)
            OrderItem.objects.bulk_create(items, batch_size=500)
            OrderStatusEvent.objects.bulk_create(events, batch_size=500)
            InventoryMovement.objects.bulk_create(movements, batch_size=500)
            for key, quantity in demand.items():
                stock = stock_units[key]
                stock.quantity_on_hand = available[key]
                StockUnit.objects.filter(pk=stock.pk).update(quantity_on_hand=available[key])

    def _repair_existing_order_history(self, store):
        """Repair only legacy generated rows from an interrupted seed version."""
        generated_orders = SalesOrder.objects.filter(
            store=store,
            external_order_reference__startswith=f"{SEED_PREFIX}-ORD-",
        )
        for order in generated_orders.iterator(chunk_size=200):
            try:
                index = int(order.external_order_reference.rsplit("-", 1)[1]) - 1
            except (TypeError, ValueError):
                continue
            order_date = BASE_DATE + timedelta(days=(index * 7 + (index * index) % 29) % HISTORY_DAYS)
            created_at = datetime.combine(order_date, time(10 + index % 8, index % 60), tzinfo=TZ)
            SalesOrder.objects.filter(pk=order.pk).update(
                created_at=created_at,
                updated_at=created_at,
                confirmed_at=(created_at + timedelta(hours=1)) if order.status != SalesOrder.Status.PENDING else None,
                delivered_at=(created_at + timedelta(days=4, hours=0)) if order.status == SalesOrder.Status.DELIVERED else None,
                cancelled_at=(created_at + timedelta(hours=5)) if order.status == SalesOrder.Status.CANCELLED else None,
                seller_delivery_cost=(money(Decimal(65 + (index % 5) * 15)) if order.status == SalesOrder.Status.DELIVERED else order.seller_delivery_cost),
            )
            events = list(OrderStatusEvent.objects.filter(order=order).order_by("id"))
            kept = {}
            for event in events:
                if event.to_status in kept:
                    # Legacy generated duplicates are the only rows removed;
                    # the model intentionally blocks normal application deletes.
                    with connection.cursor() as cursor:
                        cursor.execute("DELETE FROM orders_orderstatusevent WHERE id = %s", [event.pk])
                else:
                    kept[event.to_status] = event
            for event_index, to_status in enumerate(("CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED"), 1):
                event = kept.get(to_status)
                if event is not None:
                    event_time = created_at + timedelta(hours=event_index, days=event_index if to_status == "DELIVERED" else 0)
                    OrderStatusEvent.objects.filter(pk=event.pk).update(occurred_at=event_time, created_at=event_time, updated_at=event_time)
            event = kept.get("CANCELLED")
            if event is not None:
                event_time = created_at + timedelta(hours=5)
                OrderStatusEvent.objects.filter(pk=event.pk).update(occurred_at=event_time, created_at=event_time, updated_at=event_time)
            delivered = kept.get("DELIVERED")
            if delivered is not None:
                delivered_time = created_at + timedelta(days=4, hours=4)
                InventoryMovement.objects.filter(
                    order_item__order=order,
                    reason=f"{SEED_PREFIX} order confirmation",
                ).update(occurred_at=delivered_time, created_at=delivered_time, updated_at=delivered_time)

    @staticmethod
    def _allocate_discount(chosen, discount):
        if not discount:
            return [Decimal("0.00") for _ in chosen]
        gross = sum((item[3] * item[0].selling_price for item in chosen), Decimal("0.00"))
        allocations = [money(discount * (item[3] * item[0].selling_price) / gross) for item in chosen]
        allocations[-1] = money(discount - sum(allocations[:-1], Decimal("0.00")))
        return allocations

    def _ensure_notifications(self, owner, store, stock_units):
        events = [
            ("ORDER_LIFECYCLE", "INFO", "New order received", "Rupkotha synthetic order activity is available for review."),
            ("ORDER_LIFECYCLE", "INFO", "Delivery activity recorded", "Synthetic delivery history is available in order analytics."),
            ("INVENTORY_ATTENTION", "WARNING", "Low stock warning", "Synthetic stock records include items near their seller threshold."),
            ("INVENTORY_ATTENTION", "CRITICAL", "Out of stock warning", "Synthetic stock history includes an out-of-stock research case."),
            ("DATA_QUALITY", "WARNING", "Missing cost review", "Some synthetic catalogue records intentionally omit unit cost for disclosure testing."),
            ("ROUTINE_ACTIVITY", "INFO", "Synthetic demo ready", "Rupkotha synthetic demonstration data is clearly labelled and store-scoped."),
        ]
        for index, (event_type, severity, title, message) in enumerate(events, 1):
            emit_event(store=store, event_type=event_type, severity=severity, title=title, message=message, event_key=f"{SEED_PREFIX}-NOTIFY-{index:02d}")
        receipts = list(NotificationReceipt.objects.filter(event__store=store).order_by("created_at")[:2])
        for receipt in receipts:
            if receipt.read_at is None:
                receipt.read_at = datetime.now(TZ)
                receipt.save(update_fields={"read_at", "updated_at"})

    def _report(self, store):
        self.stdout.write(self.style.WARNING("SYNTHETIC DATA — NOT SELLER PERFORMANCE"))
        self.stdout.write(self.style.SUCCESS(
            f"Rupkotha persistent seed ready: products={Product.objects.filter(store=store).count()}, "
            f"variants={ProductVariant.objects.filter(product__store=store).count()}, "
            f"customers={Customer.objects.filter(store=store).count()}, "
            f"orders={SalesOrder.objects.filter(store=store, external_order_reference__startswith=f'{SEED_PREFIX}-').count()}, "
            f"items={OrderItem.objects.filter(order__store=store).count()}, "
            f"expenses={Expense.objects.filter(store=store, receipt_reference__startswith=f'{SEED_PREFIX}-').count()}, "
            f"movements={InventoryMovement.objects.filter(store=store, reason__startswith=f'{SEED_PREFIX}').count()}, "
            f"notifications={NotificationEvent.objects.filter(store=store, event_key__startswith=f'{SEED_PREFIX}-').count()}"
        ))
