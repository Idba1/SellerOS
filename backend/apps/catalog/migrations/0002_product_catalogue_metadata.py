from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]

    operations = [
        migrations.AddField(model_name="product", name="sku", field=models.CharField(blank=True, default=None, max_length=64, null=True)),
        migrations.AddField(model_name="product", name="description", field=models.CharField(blank=True, default="", max_length=2000)),
        migrations.AddField(model_name="product", name="brand", field=models.CharField(blank=True, default="", max_length=80)),
        migrations.AddField(model_name="product", name="supplier_name", field=models.CharField(blank=True, default="", max_length=120)),
        migrations.AddField(model_name="productvariant", name="sku", field=models.CharField(blank=True, default=None, max_length=64, null=True)),
        migrations.AddConstraint(model_name="product", constraint=models.UniqueConstraint(condition=models.Q(("sku__isnull", False)), fields=("store", "sku"), name="catalog_product_store_sku_unique")),
        migrations.AddConstraint(model_name="productvariant", constraint=models.UniqueConstraint(condition=models.Q(("sku__isnull", False)), fields=("product", "sku"), name="catalog_variant_product_sku_unique")),
    ]
