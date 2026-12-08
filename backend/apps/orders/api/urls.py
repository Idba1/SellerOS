from django.urls import path

from .views import OrderCorrectionView, OrderDetailView, OrderInvoicePdfView, OrderInvoiceView, OrderListView, OrderStatusUpdateView

urlpatterns = [
    path("", OrderListView.as_view(), name="order-list"),
    path("<uuid:order_id>/invoice/", OrderInvoiceView.as_view(), name="order-invoice"),
    path("<uuid:order_id>/invoice.pdf/", OrderInvoicePdfView.as_view(), name="order-invoice-pdf"),
    path("<uuid:order_id>/correction/", OrderCorrectionView.as_view(), name="order-correction"),
    path("<uuid:order_id>/status/", OrderStatusUpdateView.as_view(), name="order-status"),
    path("<uuid:order_id>/", OrderDetailView.as_view(), name="order-detail"),
]
