from django.urls import path

from .views import CatalogueForecastOverviewView, ProductForecastView

urlpatterns = [
    path("catalogue/", CatalogueForecastOverviewView.as_view(), name="catalogue-forecast-overview"),
    path("products/<uuid:product_id>/", ProductForecastView.as_view(), name="product-forecast"),
]
