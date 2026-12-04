from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("customers", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="customer",
            name="acquisition_channel",
            field=models.CharField(blank=True, default="NOT_RECORDED", max_length=32),
        ),
    ]
