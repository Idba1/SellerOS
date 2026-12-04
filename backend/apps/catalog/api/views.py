"""Store-scoped, read-only catalogue endpoints."""
from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Lower
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.pagination import StandardPagination
from core.api.query import validate_query_parameters
from core.permissions import require_authorized_store, scope_to_authorized_store

from apps.inventory.models import StockUnit

from ..models import Product, ProductVariant
from ..recommendations import build_product_suggestions
from ..serializers import (
    ProductDetailSerializer,
    ProductSerializer,
    ProductVariantSerializer,
    ProductVariantWriteSerializer,
    ProductWriteSerializer,
)


PRODUCT_LIST_QUERY_PARAMETERS = {
    "category",
    "search",
    "is_active",
    "ordering",
    "page",
    "page_size",
}
PRODUCT_ORDERINGS = {"name", "-name", "created_at", "-created_at", "sku", "-sku"}


def parse_boolean_query(value, field):
    normalized = value.strip().casefold()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ValidationError({field: ["Use true or false."]})


def ordered_products(queryset, ordering):
    if ordering == "name":
        return queryset.order_by(Lower("name").asc(), "id")
    if ordering == "-name":
        return queryset.order_by(Lower("name").desc(), "-id")
    if ordering == "created_at":
        return queryset.order_by("created_at", "id")
    if ordering == "-created_at":
        return queryset.order_by("-created_at", "-id")
    if ordering == "sku":
        return queryset.order_by(Lower("sku").asc(nulls_last=True), "id")
    if ordering == "-sku":
        return queryset.order_by(Lower("sku").desc(nulls_first=True), "-id")
    raise ValidationError({"ordering": ["Unsupported ordering value."]})


class ProductListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, PRODUCT_LIST_QUERY_PARAMETERS)
        products = scope_to_authorized_store(Product.objects.all(), request.user)

        category = request.query_params.get("category")
        if category is not None:
            category = category.strip()
            if not category:
                raise ValidationError({"category": ["Use a non-blank category."]})
            products = products.filter(category__iexact=category)

        search = request.query_params.get("search")
        if search is not None:
            search = search.strip()
            if not search:
                raise ValidationError({"search": ["Use a non-blank search term."]})
            products = products.filter(Q(name__icontains=search) | Q(sku__icontains=search))

        is_active = request.query_params.get("is_active")
        if is_active is not None:
            products = products.filter(
                is_active=parse_boolean_query(is_active, "is_active")
            )

        ordering = request.query_params.get("ordering", "name")
        if ordering not in PRODUCT_ORDERINGS:
            raise ValidationError({"ordering": ["Unsupported ordering value."]})
        products = ordered_products(products, ordering)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(products, request, view=self)
        return paginator.get_paginated_response(ProductSerializer(page, many=True).data)

    def post(self, request):
        store = require_authorized_store(request.user)
        serializer = ProductWriteSerializer(data=request.data, context={"store": store})
        serializer.is_valid(raise_exception=True)
        # Every standalone catalogue product gets a zero-balance stock unit so
        # the seller can immediately record its opening stock in Inventory.
        # Variant products receive units only after their variants exist.
        with transaction.atomic():
            product = serializer.save()
            if not product.has_variants:
                StockUnit.objects.create(store=store, product=product)
        return Response(ProductSerializer(product).data, status=201)


class ProductSuggestionsView(APIView):
    """Read-only seller-review suggestions using only the authorized store."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, set())
        store = require_authorized_store(request.user)
        return Response(build_product_suggestions(store=store).as_dict())


class ProductDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, product_id):
        validate_query_parameters(request.query_params, set())
        products = scope_to_authorized_store(
            Product.objects.prefetch_related("variants"), request.user
        )
        product = get_object_or_404(products, pk=product_id)
        return Response(ProductDetailSerializer(product).data)

    def patch(self, request, product_id):
        products = scope_to_authorized_store(Product.objects.all(), request.user)
        product = get_object_or_404(products, pk=product_id)
        serializer = ProductWriteSerializer(product, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated_product = serializer.save()
        return Response(ProductSerializer(updated_product).data)


class ProductVariantListView(APIView):
    """Create variant stock units only inside the product's authorized store."""

    permission_classes = [IsAuthenticated]

    def post(self, request, product_id):
        validate_query_parameters(request.query_params, set())
        product = get_object_or_404(
            scope_to_authorized_store(Product.objects.all(), request.user),
            pk=product_id,
        )
        serializer = ProductVariantWriteSerializer(
            data=request.data,
            context={"product": product},
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            variant = serializer.save()
            StockUnit.objects.create(
                store=product.store,
                product=product,
                variant=variant,
            )
        return Response(ProductVariantSerializer(variant).data, status=201)
