import uuid

from django.conf import settings
from django.db import models

from apps.accounts.models import Store, UUIDTimeStampedModel


class NotificationEvent(UUIDTimeStampedModel):
    class EventType(models.TextChoices):
        ORDER_LIFECYCLE = "ORDER_LIFECYCLE", "Order lifecycle"
        INVENTORY_ATTENTION = "INVENTORY_ATTENTION", "Inventory attention"
        DATA_QUALITY = "DATA_QUALITY", "Data quality"
        ROUTINE_ACTIVITY = "ROUTINE_ACTIVITY", "Routine activity"

    class Severity(models.TextChoices):
        INFO = "INFO", "Info"
        WARNING = "WARNING", "Warning"
        CRITICAL = "CRITICAL", "Critical"

    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="notification_events")
    event_type = models.CharField(max_length=32, choices=EventType.choices)
    severity = models.CharField(max_length=16, choices=Severity.choices)
    title = models.CharField(max_length=160)
    message = models.CharField(max_length=500)
    resource_type = models.CharField(max_length=32, blank=True, default="")
    resource_id = models.UUIDField(null=True, blank=True, default=None)
    event_key = models.CharField(max_length=180)
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("store", "event_key"), name="notifications_store_event_key_unique"),
        ]
        indexes = [models.Index(fields=("store", "-occurred_at"), name="notifications_store_time_idx")]


class NotificationReceipt(UUIDTimeStampedModel):
    event = models.ForeignKey(NotificationEvent, on_delete=models.PROTECT, related_name="receipts")
    account = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="notification_receipts")
    read_at = models.DateTimeField(null=True, blank=True, default=None)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("event", "account"), name="notifications_event_account_unique"),
        ]
        indexes = [models.Index(fields=("account", "read_at", "-created_at"), name="notifications_account_read_idx")]


class NotificationPreference(UUIDTimeStampedModel):
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="notification_preferences")
    account = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="notification_preferences")
    order_lifecycle = models.BooleanField(default=True)
    inventory_attention = models.BooleanField(default=True)
    data_quality = models.BooleanField(default=True)
    routine_activity = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("store", "account"), name="notifications_store_account_preference_unique"),
        ]
