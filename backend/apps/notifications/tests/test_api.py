from django.urls import reverse
from django.db import transaction
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.notifications.models import NotificationEvent, NotificationPreference, NotificationReceipt
from apps.notifications.services import emit_event
from tests.factories import FactoryContext, create_store_graph


class NotificationApiTests(APITestCase):
    def setUp(self):
        self.graph = create_store_graph(FactoryContext(namespace="notifications-api"))
        self.foreign = create_store_graph(FactoryContext(namespace="notifications-foreign"))
        self.list_url = reverse("notification-list")
        self.authenticate(self.graph.owner)
        emit_event(
            store=self.graph.store,
            event_type="INVENTORY_ATTENTION",
            severity="WARNING",
            title="Synthetic stock warning",
            message="Synthetic product is below its configured threshold.",
            event_key="inventory-transition:synthetic-1",
            resource_type="stock_unit",
        )

    def authenticate(self, account):
        token, _ = Token.objects.get_or_create(user=account)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_list_count_read_and_mark_all_are_store_scoped_and_idempotent(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        event_id = response.data["results"][0]["id"]
        self.assertNotIn(str(self.foreign.store.pk), str(response.data))
        unread = self.client.get(reverse("notification-unread-count"))
        self.assertEqual(unread.data["count"], 1)
        marked = self.client.patch(reverse("notification-read", args=[event_id]), {}, format="json")
        self.assertEqual(marked.status_code, 200)
        self.assertIsNotNone(marked.data["read_at"])
        self.assertEqual(self.client.get(reverse("notification-unread-count")).data["count"], 0)
        self.assertEqual(self.client.post(reverse("notification-mark-all-read")).status_code, 200)

    def test_preferences_control_future_receipts_and_foreign_events_are_hidden(self):
        preferences = self.client.get(reverse("notification-preferences"))
        self.assertEqual(preferences.status_code, 200)
        self.assertTrue(preferences.data["inventory_attention"])
        updated = self.client.patch(
            reverse("notification-preferences"),
            {"inventory_attention": False},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        emit_event(
            store=self.graph.store,
            event_type="INVENTORY_ATTENTION",
            severity="WARNING",
            title="Second synthetic warning",
            message="No receipt should be created when disabled.",
            event_key="inventory-transition:synthetic-2",
        )
        emit_event(
            store=self.foreign.store,
            event_type="INVENTORY_ATTENTION",
            severity="WARNING",
            title="Foreign warning",
            message="Must not be visible.",
            event_key="inventory-transition:foreign-1",
        )
        # Existing receipts remain visible; the preference applies only to future events.
        self.assertEqual(self.client.get(self.list_url).data["count"], 1)

    def test_unauthenticated_and_unknown_query_fail_closed(self):
        self.client.credentials()
        self.assertEqual(self.client.get(self.list_url).status_code, 401)
        self.authenticate(self.graph.owner)
        response = self.client.get(f"{self.list_url}?store_id={self.foreign.store.pk}")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "validation_error")

    def test_event_rolls_back_with_primary_transaction(self):
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                emit_event(
                    store=self.graph.store,
                    event_type="ORDER_LIFECYCLE",
                    severity="INFO",
                    title="Rolled back event",
                    message="This must not persist.",
                    event_key="rollback-event",
                )
                raise RuntimeError("rollback")
        self.assertFalse(NotificationEvent.objects.filter(event_key="rollback-event").exists())
