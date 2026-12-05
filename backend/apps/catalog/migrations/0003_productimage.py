import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_product_catalogue_metadata")]
    operations = [
        migrations.CreateModel(
            name="ProductImage",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("image", models.BinaryField(editable=False)),
                ("mime_type", models.CharField(editable=False, max_length=32)),
                ("size_bytes", models.PositiveIntegerField(editable=False)),
                ("width", models.PositiveIntegerField(editable=False)),
                ("height", models.PositiveIntegerField(editable=False)),
                ("content_hash", models.CharField(editable=False, max_length=64)),
                ("alt_text", models.CharField(blank=True, default="", max_length=160)),
                ("is_primary", models.BooleanField(default=False)),
                ("display_order", models.PositiveSmallIntegerField(default=0)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="images", to="catalog.product")),
            ],
            options={"ordering": ("display_order", "created_at", "id")},
        ),
        migrations.AddConstraint(model_name="productimage", constraint=models.UniqueConstraint(fields=("product", "content_hash"), name="catalog_product_image_hash_unique")),
        migrations.AddConstraint(model_name="productimage", constraint=models.UniqueConstraint(condition=models.Q(is_primary=True), fields=("product",), name="catalog_product_one_primary_image")),
    ]
