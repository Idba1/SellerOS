from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.pagination import StandardPagination
from core.api.query import validate_query_parameters
from core.permissions import require_authorized_store

from ..models import NotificationEvent, NotificationPreference, NotificationReceipt
from ..services import mark_receipt_read
from .serializers import NotificationPreferenceSerializer, NotificationSerializer


def _receipts(request):
    store = require_authorized_store(request.user)
    return NotificationReceipt.objects.filter(account=request.user, event__store=store).select_related("event")


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, {"page", "page_size", "unread", "event_type"})
        receipts = _receipts(request).order_by("-event__occurred_at", "-event_id")
        unread = request.query_params.get("unread")
        if unread is not None:
            if unread not in {"true", "false"}:
                raise ValidationError({"unread": ["Use true or false."]})
            receipts = receipts.filter(read_at__isnull=unread == "true")
        event_type = request.query_params.get("event_type")
        if event_type is not None:
            allowed = {value for value, _ in NotificationEvent.EventType.choices}
            if event_type not in allowed:
                raise ValidationError({"event_type": ["Choose a supported notification category."]})
            receipts = receipts.filter(event__event_type=event_type)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(receipts, request, view=self)
        return paginator.get_paginated_response(NotificationSerializer(page, many=True).data)


class NotificationUnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, set())
        return Response({"count": _receipts(request).filter(read_at__isnull=True).count()})


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, event_id):
        validate_query_parameters(request.query_params, set())
        receipt = get_object_or_404(_receipts(request), event_id=event_id)
        mark_receipt_read(receipt=receipt)
        return Response(NotificationSerializer(receipt).data)


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        validate_query_parameters(request.query_params, set())
        cutoff = timezone.now()
        with transaction.atomic():
            updated = _receipts(request).filter(read_at__isnull=True, event__occurred_at__lte=cutoff).update(read_at=cutoff, updated_at=cutoff)
        return Response({"updated": updated, "cutoff": cutoff.isoformat()})


class NotificationPreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, set())
        store = require_authorized_store(request.user)
        preference, _ = NotificationPreference.objects.get_or_create(store=store, account=request.user)
        return Response(NotificationPreferenceSerializer(preference).data)

    def patch(self, request):
        validate_query_parameters(request.query_params, set())
        store = require_authorized_store(request.user)
        preference, _ = NotificationPreference.objects.get_or_create(store=store, account=request.user)
        serializer = NotificationPreferenceSerializer(preference, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
