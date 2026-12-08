import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("orders", "0004_salesorder_customer_delivery_charge")]

    operations = [
        migrations.CreateModel(
            name="OrderCorrection",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("reason", models.CharField(max_length=240)),
                ("previous_snapshot", models.JSONField()),
                ("updated_snapshot", models.JSONField()),
                ("inventory_effects", models.JSONField(default=list)),
                ("corrected_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="order_corrections", to="accounts.account")),
                ("order", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="corrections", to="orders.salesorder")),
            ],
            options={"ordering": ("-created_at", "-id")},
        ),
    ]
