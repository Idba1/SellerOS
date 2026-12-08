"""Authenticated, store-scoped order list and detail reads."""
from datetime import date

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import BaseRenderer
from django.http import HttpResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.models import SalesOrder
from apps.orders.serializers import OrderCorrectionSerializer as OrderCorrectionInputSerializer, OrderCreateSerializer
from apps.orders.services import OrderConfirmationError, create_and_confirm_order, correct_order
from apps.orders.services import transition_order_status
from apps.orders.invoice import build_invoice_pdf, invoice_payload
from core.api.pagination import StandardPagination
from core.api.query import validate_query_parameters
from core.permissions import require_authorized_store, scope_to_authorized_store

from .serializers import (
    OrderCorrectionSerializer,
    OrderDetailSerializer,
    OrderSerializer,
    OrderStatusEventSerializer,
    OrderStatusUpdateSerializer,
)


ORDER_LIST_QUERY_PARAMETERS = {"status", "created_from", "created_to", "search", "page", "page_size"}
ORDER_STATUSES = {choice for choice, _ in SalesOrder.Status.choices}


class InvoicePdfRenderer(BaseRenderer):
    """Allow PDF Accept headers while the view returns a binary response."""

    media_type = "application/pdf"
    format = "pdf"
    charset = None

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


def parse_iso_date(value, field):
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError({field: ["Use an ISO date in YYYY-MM-DD format."]}) from None


class OrderListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, ORDER_LIST_QUERY_PARAMETERS)
        orders = scope_to_authorized_store(
            SalesOrder.objects.select_related("customer"), request.user
        )

        status = request.query_params.get("status")
        if status is not None:
            if status not in ORDER_STATUSES:
                raise ValidationError({"status": ["Unsupported order status."]})
            orders = orders.filter(status=status)

        created_from = request.query_params.get("created_from")
        created_to = request.query_params.get("created_to")
        start_date = parse_iso_date(created_from, "created_from") if created_from else None
        end_date = parse_iso_date(created_to, "created_to") if created_to else None
        if start_date and end_date and start_date > end_date:
            raise ValidationError(
                {"created_to": ["Use a date on or after created_from."]}
            )
        if start_date:
            orders = orders.filter(created_at__date__gte=start_date)
        if end_date:
            orders = orders.filter(created_at__date__lte=end_date)
        search = request.query_params.get("search")
        if search is not None:
            search = search.strip()
            if not search:
                raise ValidationError({"search": ["Use a non-blank search term."]})
            orders = orders.filter(
                Q(customer__display_name__icontains=search)
                | Q(external_order_reference__icontains=search)
                | Q(id__icontains=search)
            )
        orders = orders.order_by("-created_at", "-id")

        paginator = StandardPagination()
        page = paginator.paginate_queryset(orders, request, view=self)
        return paginator.get_paginated_response(OrderSerializer(page, many=True).data)

    def post(self, request):
        """Create and confirm a server-priced order in one atomic operation."""

        validate_query_parameters(request.query_params, set())
        store = require_authorized_store(request.user)
        serializer = OrderCreateSerializer(data=request.data, context={"store": store})
        serializer.is_valid(raise_exception=True)
        try:
            order = create_and_confirm_order(serializer=serializer, created_by=request.user)
        except OrderConfirmationError as error:
            raise ValidationError(error.message_dict) from error
        return Response(OrderDetailSerializer(order).data, status=201)


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):
        validate_query_parameters(request.query_params, set())
        orders = scope_to_authorized_store(
            SalesOrder.objects.select_related("customer").prefetch_related("items"),
            request.user,
        )
        order = get_object_or_404(orders, pk=order_id)
        return Response(OrderDetailSerializer(order).data)


class OrderInvoiceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):
        validate_query_parameters(request.query_params, set())
        orders = scope_to_authorized_store(
            SalesOrder.objects.select_related("customer", "store").prefetch_related("items"),
            request.user,
        )
        order = get_object_or_404(orders, pk=order_id)
        return Response(invoice_payload(order))


class OrderInvoicePdfView(APIView):
    permission_classes = [IsAuthenticated]
    renderer_classes = [InvoicePdfRenderer]

    def get(self, request, order_id):
        validate_query_parameters(request.query_params, set())
        orders = scope_to_authorized_store(
            SalesOrder.objects.select_related("customer", "store").prefetch_related("items"),
            request.user,
        )
        order = get_object_or_404(orders, pk=order_id)
        response = HttpResponse(
            build_invoice_pdf(invoice_payload(order)),
            content_type="application/pdf",
        )
        response["Content-Disposition"] = f'attachment; filename="{invoice_payload(order)["invoice_number"]}.pdf"'
        return response


class OrderCorrectionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_id):
        validate_query_parameters(request.query_params, set())
        orders = scope_to_authorized_store(SalesOrder.objects.all(), request.user)
        get_object_or_404(orders, pk=order_id)
        serializer = OrderCorrectionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item_quantities = {item["order_item_id"]: item["quantity"] for item in serializer.validated_data["items"]}
        try:
            order, correction = correct_order(
                order_id=order_id,
                item_quantities=item_quantities,
                order_discount=serializer.validated_data.get("order_discount"),
                customer_delivery_charge=serializer.validated_data.get("customer_delivery_charge"),
                seller_delivery_cost=serializer.validated_data.get("seller_delivery_cost"),
                reason=serializer.validated_data["reason"],
                corrected_by=request.user,
            )
        except DjangoValidationError as error:
            raise ValidationError(error.message_dict) from error
        order.refresh_from_db()
        return Response({"order": OrderDetailSerializer(order).data, "correction": OrderCorrectionSerializer(correction).data})


class OrderStatusUpdateView(APIView):
    """Apply one approved transition and return its immutable audit record."""

    permission_classes = [IsAuthenticated]

    def post(self, request, order_id):
        validate_query_parameters(request.query_params, set())
        orders = scope_to_authorized_store(
            SalesOrder.objects.select_related("customer"), request.user
        )
        get_object_or_404(orders, pk=order_id)

        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order, event = transition_order_status(
                order_id=order_id,
                to_status=serializer.validated_data["status"],
                initiated_by=request.user,
            )
        except DjangoValidationError as error:
            raise ValidationError(error.message_dict) from error

        return Response(
            {
                "order": OrderSerializer(order).data,
                "status_event": OrderStatusEventSerializer(event).data,
            }
        )
