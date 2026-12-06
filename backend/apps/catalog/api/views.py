"""Store-scoped, read-only catalogue endpoints."""
from django.db import IntegrityError, transaction
from django.db.models import Q, Prefetch
from django.db.models.functions import Lower
from django.http import HttpResponse
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.renderers import BaseRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.pagination import StandardPagination
from core.api.query import validate_query_parameters
from core.permissions import require_authorized_store, scope_to_authorized_store

from apps.inventory.models import StockUnit

from ..image_uploads import normalize_product_image
from ..models import Product, ProductImage, ProductVariant
from ..recommendations import build_product_suggestions
from ..serializers import (
    ProductDetailSerializer,
    ProductSerializer,
    ProductVariantSerializer,
    ProductVariantWriteSerializer,
    ProductWriteSerializer,
    ProductImageSerializer,
    OrderProductOptionSerializer,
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
ORDER_OPTION_QUERY_PARAMETERS = {"search", "page", "page_size"}


class ProductImageRenderer(BaseRenderer):
    """Allow image Accept headers while the view returns a binary HttpResponse."""

    media_type = "image/*"
    format = "image"
    charset = None

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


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
        products = scope_to_authorized_store(Product.objects.prefetch_related("images"), request.user)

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


class OrderProductOptionListView(APIView):
    """Return only active, positively stocked product/variant options for new orders."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, ORDER_OPTION_QUERY_PARAMETERS)
        store = require_authorized_store(request.user)
        eligible_stock = StockUnit.objects.filter(
            store=store,
            quantity_on_hand__gt=0,
        ).filter(
            Q(product__has_variants=False, variant__isnull=True)
            | Q(product__has_variants=True, variant__isnull=False, variant__is_active=True)
        ).select_related("variant").order_by("variant__name", "id")
        products = Product.objects.filter(
            store=store,
            is_active=True,
            stock_units__in=eligible_stock,
        ).prefetch_related(
            "images",
            Prefetch("stock_units", queryset=eligible_stock, to_attr="order_stock_units"),
        ).distinct().order_by(Lower("name").asc(), "id")

        search = request.query_params.get("search")
        if search is not None:
            search = search.strip()
            if not search:
                raise ValidationError({"search": ["Use a non-blank search term."]})
            products = products.filter(
                Q(name__icontains=search)
                | Q(sku__icontains=search)
                | Q(variants__name__icontains=search)
                | Q(variants__sku__icontains=search)
            ).distinct()

        paginator = StandardPagination()
        page = paginator.paginate_queryset(products, request, view=self)
        return paginator.get_paginated_response(
            OrderProductOptionSerializer(page, many=True).data
        )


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
            Product.objects.prefetch_related("variants", "images"), request.user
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


class ProductImageListView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get_product(self, request, product_id):
        return get_object_or_404(scope_to_authorized_store(Product.objects.all(), request.user), pk=product_id)

    def get(self, request, product_id):
        validate_query_parameters(request.query_params, set())
        return Response(ProductImageSerializer(self.get_product(request, product_id).images.all(), many=True).data)

    def post(self, request, product_id):
        normalized = normalize_product_image(request.FILES.get("image"))
        requested_primary = str(request.data.get("is_primary", "false")).lower() in {"1", "true", "yes"}
        with transaction.atomic():
            product = get_object_or_404(
                scope_to_authorized_store(Product.objects.all(), request.user).select_for_update(),
                pk=product_id,
            )
            images = product.images.select_for_update()
            duplicate = images.filter(content_hash=normalized["content_hash"]).first()
            if duplicate is not None:
                if requested_primary and not duplicate.is_primary:
                    images.filter(is_primary=True).update(is_primary=False)
                    duplicate.is_primary = True
                    duplicate.save(update_fields=["is_primary", "updated_at"])
                return Response(ProductImageSerializer(duplicate).data, status=200)
            if images.count() >= 5:
                raise ValidationError({"image": ["A product can have at most five images."]})
            make_primary = requested_primary or not images.filter(is_primary=True).exists()
            try:
                if make_primary:
                    images.filter(is_primary=True).update(is_primary=False)
                image = ProductImage.objects.create(product=product, is_primary=make_primary, display_order=images.count(), alt_text=request.data.get("alt_text", ""), **normalized)
            except IntegrityError as error:
                raise ValidationError({"image": ["This image is already in the product gallery."]}) from error
        return Response(ProductImageSerializer(image).data, status=201)


class ProductImageDetailView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_image(self, request, product_id, image_id):
        products = scope_to_authorized_store(Product.objects.all(), request.user)
        return get_object_or_404(ProductImage.objects.filter(product_id=product_id, product__in=products), pk=image_id)

    def patch(self, request, product_id, image_id):
        with transaction.atomic():
            product = get_object_or_404(
                scope_to_authorized_store(Product.objects.all(), request.user).select_for_update(),
                pk=product_id,
            )
            image = get_object_or_404(ProductImage.objects.select_for_update(), product=product, pk=image_id)
            serializer = ProductImageSerializer(image, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            requested_primary = serializer.validated_data.get("is_primary", image.is_primary)
            if image.is_primary and requested_primary is False:
                raise ValidationError({"is_primary": ["Select another gallery image as primary before demoting this image."]})
            if requested_primary:
                ProductImage.objects.filter(product=product, is_primary=True).exclude(pk=image.pk).update(is_primary=False)
            try:
                saved = serializer.save()
            except IntegrityError as error:
                raise ValidationError({"image": ["This image is already in the product gallery."]}) from error
        return Response(ProductImageSerializer(saved).data)

    def put(self, request, product_id, image_id):
        """Atomically replace image bytes while preserving the gallery slot."""
        normalized = normalize_product_image(request.FILES.get("image"))
        with transaction.atomic():
            product = get_object_or_404(
                scope_to_authorized_store(Product.objects.all(), request.user).select_for_update(),
                pk=product_id,
            )
            image = get_object_or_404(ProductImage.objects.select_for_update(), product=product, pk=image_id)
            if ProductImage.objects.filter(product=product, content_hash=normalized["content_hash"]).exclude(pk=image.pk).exists():
                raise ValidationError({"image": ["This image is already in the product gallery."]})
            image.image = normalized["image"]
            image.mime_type = normalized["mime_type"]
            image.size_bytes = normalized["size_bytes"]
            image.width = normalized["width"]
            image.height = normalized["height"]
            image.content_hash = normalized["content_hash"]
            if "alt_text" in request.data:
                image.alt_text = str(request.data.get("alt_text", "")).strip()[:160]
            image.save()
        return Response(ProductImageSerializer(image).data)

    def delete(self, request, product_id, image_id):
        with transaction.atomic():
            product = get_object_or_404(
                scope_to_authorized_store(Product.objects.all(), request.user).select_for_update(),
                pk=product_id,
            )
            image = get_object_or_404(ProductImage.objects.select_for_update(), product=product, pk=image_id)
            was_primary = image.is_primary
            replacement = None
            if was_primary:
                replacement = product.images.exclude(pk=image.pk).order_by("display_order", "created_at").first()
            image.delete()
            if was_primary and replacement:
                # Delete the old primary before promoting its replacement so
                # the immediate uniqueness constraint is never violated.
                ProductImage.objects.filter(pk=replacement.pk).update(is_primary=True)
        return Response(status=204)


class ProductImageContentView(APIView):
    permission_classes = [IsAuthenticated]
    renderer_classes = [ProductImageRenderer]

    def get(self, request, product_id, image_id):
        products = scope_to_authorized_store(Product.objects.all(), request.user)
        image = get_object_or_404(ProductImage.objects.filter(product_id=product_id, product__in=products), pk=image_id)
        response = HttpResponse(bytes(image.image), content_type=image.mime_type)
        response["Content-Length"] = str(image.size_bytes)
        response["Cache-Control"] = "private, max-age=300"
        return response
