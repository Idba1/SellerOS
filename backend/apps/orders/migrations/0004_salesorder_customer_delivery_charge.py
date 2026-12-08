from django.db import migrations, models
from django.core.validators import MinValueValidator
from decimal import Decimal


class Migration(migrations.Migration):
    dependencies = [("orders", "0003_salesorder_courier_name_and_more")]

    operations = [
        migrations.AddField(
            model_name="salesorder",
            name="customer_delivery_charge",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                default=None,
                max_digits=12,
                null=True,
                validators=[MinValueValidator(Decimal("0.00"))],
            ),
        ),
        migrations.AddConstraint(
            model_name="salesorder",
            constraint=models.CheckConstraint(
                condition=models.Q(customer_delivery_charge__gte=0)
                | models.Q(customer_delivery_charge__isnull=True),
                name="orders_sales_order_customer_charge_nonnegative_or_null",
            ),
        ),
    ]
