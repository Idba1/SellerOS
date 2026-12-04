from rest_framework import serializers

from apps.notifications.models import NotificationPreference


class NotificationSerializer(serializers.Serializer):
    id = serializers.UUIDField(source="event.id", read_only=True)
    event_type = serializers.CharField(source="event.event_type", read_only=True)
    severity = serializers.CharField(source="event.severity", read_only=True)
    title = serializers.CharField(source="event.title", read_only=True)
    message = serializers.CharField(source="event.message", read_only=True)
    resource_type = serializers.CharField(source="event.resource_type", read_only=True)
    resource_id = serializers.UUIDField(source="event.resource_id", read_only=True, allow_null=True)
    occurred_at = serializers.DateTimeField(source="event.occurred_at", read_only=True)
    read_at = serializers.DateTimeField(read_only=True, allow_null=True)


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = ("order_lifecycle", "inventory_attention", "data_quality", "routine_activity")

    def to_internal_value(self, data):
        unexpected = set(data.keys()) - set(self.fields) if hasattr(data, "keys") else set()
        if unexpected:
            raise serializers.ValidationError({field: ["This field is not allowed."] for field in sorted(unexpected)})
        return super().to_internal_value(data)
