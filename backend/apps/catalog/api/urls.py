from django.urls import path

from .views import (
    ProductDetailView,
    ProductListView,
    ProductSuggestionsView,
    ProductVariantListView,
    ProductImageListView,
    ProductImageDetailView,
    ProductImageContentView,
)

urlpatterns = [
    path("suggestions/", ProductSuggestionsView.as_view(), name="product-suggestions"),
    path("", ProductListView.as_view(), name="product-list"),
    path("<uuid:product_id>/variants/", ProductVariantListView.as_view(), name="product-variant-list"),
    path("<uuid:product_id>/images/", ProductImageListView.as_view(), name="product-image-list"),
    path("<uuid:product_id>/images/<uuid:image_id>/", ProductImageDetailView.as_view(), name="product-image-detail"),
    path("<uuid:product_id>/images/<uuid:image_id>/content/", ProductImageContentView.as_view(), name="product-image-content"),
    path("<uuid:product_id>/", ProductDetailView.as_view(), name="product-detail"),
]
