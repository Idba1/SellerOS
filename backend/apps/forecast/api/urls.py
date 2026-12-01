from django.urls import path

from .views import ProductForecastView

urlpatterns = [
    path("products/<uuid:product_id>/", ProductForecastView.as_view(), name="product-forecast"),
]
