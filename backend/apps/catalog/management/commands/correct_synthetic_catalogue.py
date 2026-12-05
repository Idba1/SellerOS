"""Safely correct the existing local Rupkotha synthetic catalogue.

The command is dry-run by default. ``--apply --confirm-local`` is required for
the narrowly scoped persistent correction; it never reseeds or deletes rows.
"""
from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.accounts.models import Account, Store
from apps.catalog.image_uploads import normalize_product_image
from apps.catalog.models import Product, ProductImage
from apps.catalog.synthetic_catalogue import category_for_product, render_representative_png


TARGET_DB = "selleros_dev"
TARGET_EMAIL = "moniraislam793@gmail.com"
TARGET_STORE = "Rupkotha"
EXPECTED_PRODUCTS = 80
EXPECTED_SKU_PREFIX = "RUP-SYN-P-"


class Command(BaseCommand):
    help = "Correct the existing local Rupkotha synthetic categories and generated catalogue media."

    def add_arguments(self, parser):
        parser.add_argument("--email", default=TARGET_EMAIL)
        parser.add_argument("--store", default=TARGET_STORE)
        parser.add_argument("--dry-run", action="store_true", help="Only report changes (the default).")
        parser.add_argument("--apply", action="store_true", help="Persist the verified correction.")
        parser.add_argument("--confirm-local", action="store_true", help="Confirm the exact local DB/store target.")
        parser.add_argument("--rollback-path", default="", help="Private path for the rollback manifest.")

    def handle(self, *args, **options):
        if options["dry_run"] and options["apply"]:
            raise CommandError("Choose either --dry-run or --apply, not both.")
        if not options["apply"]:
            self._dry_run = True
        else:
            self._dry_run = False
            if not options["confirm_local"]:
                raise CommandError("Persistent correction requires --confirm-local.")
        store, products = self._verify_target(options["email"], options["store"], options["apply"])
        changes = self._plan(products)
        self._report(store, products, changes, dry_run=self._dry_run)
        if self._dry_run:
            return
        rollback_path = self._write_rollback_manifest(store, changes, options["rollback_path"])
        with transaction.atomic():
            for change in changes:
                product = change["product"]
                if change["category_after"] != change["category_before"]:
                    Product.objects.filter(pk=product.pk).update(category=change["category_after"])
                if change["image_after"] is not None:
                    image = change["image"]
                    image_data = change["image_after"]
                    ProductImage.objects.filter(pk=image.pk).update(
                        image=image_data["image"], mime_type=image_data["mime_type"],
                        size_bytes=image_data["size_bytes"], width=image_data["width"],
                        height=image_data["height"], content_hash=image_data["content_hash"],
                        alt_text=change["alt_text"],
                    )
        self.stdout.write(self.style.SUCCESS(f"Applied {len(changes)} scoped catalogue corrections."))
        self.stdout.write(f"Rollback manifest: {rollback_path}")

    def _verify_target(self, email: str, store_name: str, applying: bool):
        db = connection.settings_dict
        if str(db.get("NAME", "")) != TARGET_DB or str(db.get("HOST", "")) not in {"", "127.0.0.1", "localhost"}:
            raise CommandError("Refusing a non-local database; expected selleros_dev on loopback.")
        if applying and not settings.DEBUG:
            raise CommandError("Persistent local correction requires DEBUG=True.")
        account = Account.objects.filter(email__iexact=email.strip()).first()
        if account is None:
            raise CommandError("The exact Rupkotha owner account was not found.")
        store = Store.objects.filter(owner=account, name=store_name.strip()).first()
        if store is None:
            raise CommandError("The exact Rupkotha owner/store was not found.")
        products = list(Product.objects.filter(store=store, sku__startswith=EXPECTED_SKU_PREFIX).order_by("sku"))
        if len(products) != EXPECTED_PRODUCTS or len({p.sku for p in products}) != EXPECTED_PRODUCTS:
            raise CommandError("Refusing correction: expected exactly 80 RUP-SYN products.")
        if any(category_for_product(p.name) is None for p in products):
            raise CommandError("Refusing correction: an unexpected synthetic product name was found.")
        return store, products

    def _plan(self, products):
        changes = []
        for product in products:
            expected_category = category_for_product(product.name)
            primary = product.images.filter(is_primary=True).first()
            generated = (
                primary is not None
                and primary.mime_type == "image/png"
                and primary.width == 720
                and primary.height == 480
                and product.sku.startswith(EXPECTED_SKU_PREFIX)
            )
            if primary is None:
                raise CommandError(f"Refusing correction: {product.sku} has no primary image.")
            if not generated and primary.mime_type != "image/webp":
                raise CommandError(f"Refusing correction: unsupported primary image provenance for {product.sku}.")
            image_after = None
            if generated:
                png, _, _ = render_representative_png(product.name)
                image_after = normalize_product_image(
                    SimpleUploadedFile(f"{product.sku}.png", png, content_type="image/png")
                )
            changes.append({
                "product": product,
                "category_before": product.category,
                "category_after": expected_category,
                "image": primary,
                "image_generated": generated,
                "image_before_hash": primary.content_hash,
                "image_before_bytes": bytes(primary.image),
                "image_after": image_after,
                "alt_text": f"Synthetic representative image — {product.name}",
            })
        return changes

    def _report(self, store, products, changes, dry_run: bool):
        category_changes = sum(c["category_before"] != c["category_after"] for c in changes)
        image_changes = sum(c["image_after"] is not None for c in changes)
        self.stdout.write(
            f"Target selleros_dev/{store.name} ({store.pk}); products={len(products)}; "
            f"category_changes={category_changes}; generated_media_replacements={image_changes}; "
            f"mode={'DRY-RUN' if dry_run else 'APPLY'}"
        )

    def _write_rollback_manifest(self, store, changes, requested: str) -> str:
        if requested:
            path = Path(requested)
        else:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            path = Path(settings.BASE_DIR) / "var" / "catalogue-correction" / f"rollback-{stamp}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "format": "selleros-catalogue-correction-v1",
            "database": TARGET_DB,
            "store_id": str(store.pk),
            "owner_email": TARGET_EMAIL,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "records": [
                {
                    "product_id": str(c["product"].pk),
                    "sku": c["product"].sku,
                    "category": c["category_before"],
                    "image_id": str(c["image"].pk),
                    "image_hash": c["image_before_hash"],
                    "image": base64.b64encode(c["image_before_bytes"]).decode("ascii"),
                }
                for c in changes
            ],
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
        return str(path)
