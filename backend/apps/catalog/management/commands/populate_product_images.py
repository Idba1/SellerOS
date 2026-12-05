"""Populate deterministic original illustrative product images in a local demo DB."""
from django.core.files.uploadedfile import SimpleUploadedFile

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from apps.accounts.models import Account, Store
from apps.catalog.models import Product, ProductImage
from apps.catalog.image_uploads import normalize_product_image
from apps.catalog.synthetic_catalogue import render_representative_png


class Command(BaseCommand):
    help = "Add one original illustrative image to existing products without reseeding business data."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="moniraislam793@gmail.com")
        parser.add_argument("--store", default="Rupkotha")
        parser.add_argument("--confirm-local", action="store_true")

    def handle(self, *args, **options):
        if not options["confirm_local"]:
            raise CommandError("Refusing to write without --confirm-local. This command never targets hosted databases.")
        db = connection.settings_dict
        host = str(db.get("HOST") or "").lower()
        if "render.com" in host or "amazonaws.com" in host or options.get("store") != "Rupkotha":
            raise CommandError("Refusing a non-local or non-Rupkotha target.")
        try:
            account = Account.objects.get(email=options["email"].strip().lower())
            store = Store.objects.get(owner=account, name=options["store"])
        except (Account.DoesNotExist, Store.DoesNotExist) as exc:
            raise CommandError("The exact local Rupkotha account/store was not found.") from exc
        products = Product.objects.filter(store=store).order_by("created_at", "id")
        created = skipped = 0
        with transaction.atomic():
            for product in products:
                if product.images.exists():
                    skipped += 1
                    continue
                png, _, _ = render_representative_png(product.name)
                data = normalize_product_image(
                    SimpleUploadedFile(
                        f"{product.sku or product.pk}.png",
                        png,
                        content_type="image/png",
                    )
                )
                ProductImage.objects.create(
                    product=product, is_primary=True, display_order=0,
                    alt_text=f"Synthetic representative image — {product.name}", **data,
                )
                created += 1
        self.stdout.write(self.style.SUCCESS(f"Product image population complete: created={created}, skipped={skipped}, total={products.count()}"))
