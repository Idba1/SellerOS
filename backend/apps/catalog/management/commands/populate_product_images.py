"""Populate deterministic original illustrative product images in a local demo DB."""
from io import BytesIO

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from PIL import Image, ImageDraw

from apps.accounts.models import Account, Store
from apps.catalog.models import Product, ProductImage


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
                data, width, height = self.render_image(product)
                ProductImage.objects.create(
                    product=product, image=data, mime_type="image/png", size_bytes=len(data),
                    width=width, height=height, content_hash=__import__("hashlib").sha256(data).hexdigest(),
                    alt_text=product.name, is_primary=True, display_order=0,
                )
                created += 1
        self.stdout.write(self.style.SUCCESS(f"Product image population complete: created={created}, skipped={skipped}, total={products.count()}"))

    @staticmethod
    def render_image(product):
        width, height = 720, 480
        seed = sum(ord(char) for char in (product.name + (product.category or "")))
        palette = ((35 + seed % 80, 104 + seed % 70, 155 + seed % 80), (220, 240, 248), (248, 249, 252))
        image = Image.new("RGB", (width, height), palette[2])
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((28, 28, width - 28, height - 28), radius=28, fill=palette[1], outline=palette[0], width=5)
        draw.ellipse((105, 90, 360, 345), fill=palette[0])
        draw.rectangle((390, 115, 620, 320), fill=palette[0], outline=(255, 255, 255), width=8)
        draw.text((65, 370), product.name[:38], fill=(22, 38, 58))
        return_bytes = BytesIO()
        image.save(return_bytes, format="PNG", optimize=True)
        return return_bytes.getvalue(), width, height
