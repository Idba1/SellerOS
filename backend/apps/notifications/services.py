from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import StoreMembership

from .models import NotificationEvent, NotificationPreference, NotificationReceipt


def _preference_field(event_type: str) -> str:
    return {
        NotificationEvent.EventType.ORDER_LIFECYCLE: "order_lifecycle",
        NotificationEvent.EventType.INVENTORY_ATTENTION: "inventory_attention",
        NotificationEvent.EventType.DATA_QUALITY: "data_quality",
        NotificationEvent.EventType.ROUTINE_ACTIVITY: "routine_activity",
    }[event_type]


def authorized_recipients(store):
    accounts = [store.owner]
    accounts.extend(
        membership.account
        for membership in StoreMembership.objects.filter(store=store, is_active=True).select_related("account")
    )
    return {account.pk: account for account in accounts}


def emit_event(*, store, event_type, severity, title, message, event_key, resource_type="", resource_id=None):
    """Create one event and current-recipient receipts inside the caller transaction."""
    if event_type not in {value for value, _ in NotificationEvent.EventType.choices}:
        raise ValueError("Unsupported notification event type")
    if severity not in {value for value, _ in NotificationEvent.Severity.choices}:
        raise ValueError("Unsupported notification severity")
    try:
        event, created = NotificationEvent.objects.get_or_create(
            store=store,
            event_key=event_key,
            defaults={
                "event_type": event_type,
                "severity": severity,
                "title": title.strip()[:160],
                "message": message.strip()[:500],
                "resource_type": resource_type,
                "resource_id": resource_id,
            },
        )
    except IntegrityError:
        event = NotificationEvent.objects.get(store=store, event_key=event_key)
        created = False
    if not created:
        return event
    field = _preference_field(event_type)
    for account_id, account in authorized_recipients(store).items():
        preference, _ = NotificationPreference.objects.get_or_create(store=store, account=account)
        if getattr(preference, field):
            NotificationReceipt.objects.get_or_create(event=event, account_id=account_id)
    return event


def mark_receipt_read(*, receipt):
    if receipt.read_at is None:
        receipt.read_at = timezone.now()
        receipt.save(update_fields=("read_at", "updated_at"))
    return receipt
