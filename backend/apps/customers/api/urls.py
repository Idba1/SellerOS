from django.urls import path

from apps.segmentation.api.views import CustomerSegmentView

from .research_views import CustomerPredictionResearchDemoView
from .views import CustomerDetailView, CustomerListView, CustomerPurchaseHistoryDetailView, CustomerPurchaseHistoryView

urlpatterns = [
    path("", CustomerListView.as_view(), name="customer-list"),
    path(
        "ml-research/predictions/",
        CustomerPredictionResearchDemoView.as_view(),
        name="customer-prediction-research-demo",
    ),
    path(
        "<uuid:customer_id>/purchase-history/",
        CustomerPurchaseHistoryView.as_view(),
        name="customer-purchase-history",
    ),
    path(
        "<uuid:customer_id>/purchase-history/details/",
        CustomerPurchaseHistoryDetailView.as_view(),
        name="customer-purchase-history-details",
    ),
    path(
        "<uuid:customer_id>/segment/",
        CustomerSegmentView.as_view(),
        name="customer-segment",
    ),
    path("<uuid:customer_id>/", CustomerDetailView.as_view(), name="customer-detail"),
]
