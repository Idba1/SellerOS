from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_store_currency_bdt")]

    operations = [
        migrations.AddField(
            model_name="account",
            name="display_name",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.AddField(
            model_name="account",
            name="contact_phone",
            field=models.CharField(blank=True, default="", max_length=32),
        ),
        migrations.AddField(
            model_name="store",
            name="business_category",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.AddField(
            model_name="store",
            name="primary_channel",
            field=models.CharField(blank=True, default="NOT_RECORDED", max_length=32),
        ),
        migrations.AddField(
            model_name="store",
            name="business_contact_email",
            field=models.EmailField(blank=True, default="", max_length=254),
        ),
        migrations.AddField(
            model_name="store",
            name="business_contact_phone",
            field=models.CharField(blank=True, default="", max_length=32),
        ),
        migrations.AddField(
            model_name="store",
            name="description",
            field=models.CharField(blank=True, default="", max_length=500),
        ),
    ]
