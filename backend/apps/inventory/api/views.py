"""Store-scoped stock balances, movement history, and manual adjustments."""
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import F, Q
from django.db.models.functions import Lower
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.inventory.models import InventoryMovement, StockUnit
from apps.inventory.services import apply_stock_adjustment
from apps.inventory.risk import build_inventory_risk_insight
from core.api.pagination import StandardPagination
from core.api.query import validate_query_parameters
from core.permissions import scope_to_authorized_store

from .serializers import (
    InventoryMovementSerializer,
    ManualStockAdjustmentSerializer,
    OpeningBalanceSerializer,
    StockUnitSerializer,
    StockUnitSettingsSerializer,
)


PAGINATION_QUERY_PARAMETERS = {"page", "page_size", "search", "stock_state"}


def get_store_stock_unit_or_404(account, stock_unit_id):
    """Look up a unit only inside the authenticated account's current store."""

    stock_units = scope_to_authorized_store(
        StockUnit.objects.select_related("product", "variant"), account
    )
    return get_object_or_404(stock_units, pk=stock_unit_id)


class InventoryListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, PAGINATION_QUERY_PARAMETERS)
        stock_units = scope_to_authorized_store(
            StockUnit.objects.select_related("product", "variant"), request.user
        )
        search = request.query_params.get("search")
        if search is not None:
            search = search.strip()
            if not search:
                raise ValidationError({"search": ["Use a non-blank search term."]})
            stock_units = stock_units.filter(Q(product__name__icontains=search) | Q(product__sku__icontains=search) | Q(variant__name__icontains=search) | Q(variant__sku__icontains=search))
        stock_state = request.query_params.get("stock_state")
        if stock_state is not None:
            if stock_state not in {"in_stock", "low", "out", "no_threshold"}:
                raise ValidationError({"stock_state": ["Use in_stock, low, out, or no_threshold."]})
            if stock_state == "out":
                stock_units = stock_units.filter(quantity_on_hand=0)
            elif stock_state == "no_threshold":
                stock_units = stock_units.filter(low_stock_threshold__isnull=True)
            elif stock_state == "low":
                stock_units = stock_units.filter(low_stock_threshold__isnull=False, quantity_on_hand__gt=0, quantity_on_hand__lte=F("low_stock_threshold"))
            else:
                stock_units = stock_units.filter(low_stock_threshold__isnull=False, quantity_on_hand__gt=F("low_stock_threshold"))
        stock_units = stock_units.order_by(Lower("product__name").asc(), "id")
        summary = {
            "matching_stock_units": stock_units.count(),
            "low_stock_units": stock_units.filter(low_stock_threshold__isnull=False, quantity_on_hand__gt=0, quantity_on_hand__lte=F("low_stock_threshold")).count(),
            "out_of_stock_units": stock_units.filter(quantity_on_hand=0).count(),
            "without_threshold_units": stock_units.filter(low_stock_threshold__isnull=True).count(),
        }

        paginator = StandardPagination()
        page = paginator.paginate_queryset(stock_units, request, view=self)
        response = paginator.get_paginated_response(StockUnitSerializer(page, many=True).data)
        response.data["summary"] = summary
        return response


class InventoryMovementListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, stock_unit_id):
        validate_query_parameters(request.query_params, PAGINATION_QUERY_PARAMETERS)
        stock_unit = get_store_stock_unit_or_404(request.user, stock_unit_id)
        movements = stock_unit.movements.order_by("-occurred_at", "-id")

        paginator = StandardPagination()
        page = paginator.paginate_queryset(movements, request, view=self)
        return paginator.get_paginated_response(
            InventoryMovementSerializer(page, many=True).data
        )


class InventoryRiskView(APIView):
    """Human-review-only coverage insight with no inventory mutation route."""

    permission_classes = [IsAuthenticated]

    def get(self, request, stock_unit_id):
        validate_query_parameters(request.query_params, set())
        stock_unit = get_store_stock_unit_or_404(request.user, stock_unit_id)
        return Response(build_inventory_risk_insight(store=stock_unit.store, stock_unit=stock_unit))


class ManualStockAdjustmentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, stock_unit_id):
        validate_query_parameters(request.query_params, set())
        stock_unit = get_store_stock_unit_or_404(request.user, stock_unit_id)
        serializer = ManualStockAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            movement = apply_stock_adjustment(
                stock_unit_id=stock_unit.pk,
                movement_type=InventoryMovement.MovementType.MANUAL_ADJUSTMENT,
                quantity_delta=serializer.validated_data["quantity_delta"],
                reason=serializer.validated_data["reason"],
                created_by=request.user,
            )
        except DjangoValidationError as error:
            raise ValidationError(error.message_dict) from error

        return Response(
            InventoryMovementSerializer(movement).data,
            status=status.HTTP_201_CREATED,
        )


class StockUnitDetailView(APIView):
    """Update the seller-configured threshold without accepting ownership data."""

    permission_classes = [IsAuthenticated]

    def get(self, request, stock_unit_id):
        validate_query_parameters(request.query_params, set())
        return Response(StockUnitSerializer(get_store_stock_unit_or_404(request.user, stock_unit_id)).data)

    def patch(self, request, stock_unit_id):
        validate_query_parameters(request.query_params, set())
        stock_unit = get_store_stock_unit_or_404(request.user, stock_unit_id)
        serializer = StockUnitSettingsSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if not serializer.validated_data:
            raise ValidationError({"low_stock_threshold": ["Supply a threshold or null."]})
        stock_unit.low_stock_threshold = serializer.validated_data["low_stock_threshold"]
        stock_unit.save(update_fields={"low_stock_threshold", "updated_at"})
        return Response(StockUnitSerializer(stock_unit).data)


class OpeningBalanceView(APIView):
    """Record a one-time opening balance for a brand-new zero-balance unit."""

    permission_classes = [IsAuthenticated]

    def post(self, request, stock_unit_id):
        validate_query_parameters(request.query_params, set())
        stock_unit = get_store_stock_unit_or_404(request.user, stock_unit_id)
        serializer = OpeningBalanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if stock_unit.quantity_on_hand != 0 or stock_unit.movements.exists():
            raise ValidationError({"quantity": ["Opening balance is available only before stock activity begins."]})
        try:
            movement = apply_stock_adjustment(
                stock_unit_id=stock_unit.pk,
                movement_type=InventoryMovement.MovementType.OPENING_BALANCE,
                quantity_delta=serializer.validated_data["quantity"],
                created_by=request.user,
            )
        except DjangoValidationError as error:
            raise ValidationError(error.message_dict) from error
        return Response(InventoryMovementSerializer(movement).data, status=status.HTTP_201_CREATED)
