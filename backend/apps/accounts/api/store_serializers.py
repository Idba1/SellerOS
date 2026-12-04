"""Minimal store-profile representation and creation validation."""
import base64
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.models import Store


class StoreProfileSerializer(serializers.ModelSerializer):
    logo_image_data_url = serializers.SerializerMethodField()

    def get_logo_image_data_url(self, obj):
        if not obj.logo_image or not obj.logo_image_mime_type:
            return None
        encoded = base64.b64encode(bytes(obj.logo_image)).decode("ascii")
        return f"data:{obj.logo_image_mime_type};base64,{encoded}"

    class Meta:
        model = Store
        fields = (
            "id", "name", "timezone", "currency_code", "business_category",
            "primary_channel", "business_contact_email", "business_contact_phone", "description",
            "logo_image_data_url",
        )
        read_only_fields = fields


class StoreUpdateSerializer(serializers.ModelSerializer):
    primary_channel = serializers.ChoiceField(choices=Store.Channel.choices, required=False)

    class Meta:
        model = Store
        fields = (
            "name", "business_category", "primary_channel", "business_contact_email",
            "business_contact_phone", "description",
        )

    def validate_name(self, value):
        return value.strip()

    def validate_business_category(self, value):
        return value.strip()

    def validate_business_contact_email(self, value):
        return value.strip().lower()

    def validate_business_contact_phone(self, value):
        return value.strip()

    def validate_description(self, value):
        return value.strip()


class StoreCreateSerializer(serializers.ModelSerializer):
    timezone = serializers.CharField(max_length=64, required=False)
    primary_channel = serializers.ChoiceField(choices=Store.Channel.choices, required=False)

    class Meta:
        model = Store
        fields = (
            "name", "timezone", "business_category", "primary_channel",
            "business_contact_email", "business_contact_phone", "description",
        )

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unexpected = set(data.keys()) - set(self.fields)
            if unexpected:
                raise serializers.ValidationError(
                    {
                        field: ["This field is not allowed."]
                        for field in sorted(unexpected)
                    }
                )
        return super().to_internal_value(data)

    def validate_timezone(self, value):
        value = value.strip()
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError:
            raise serializers.ValidationError("Use a valid IANA timezone.") from None
        return value

    def validate_name(self, value):
        return value.strip()

    def validate_business_category(self, value):
        return value.strip()

    def validate_business_contact_email(self, value):
        return value.strip().lower()

    def validate_business_contact_phone(self, value):
        return value.strip()

    def validate_description(self, value):
        return value.strip()

    def create(self, validated_data):
        try:
            return Store.objects.create(**validated_data)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.message_dict) from error
