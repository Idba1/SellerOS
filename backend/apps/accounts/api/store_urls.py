from django.urls import path

from .store_views import CurrentStoreBrandingView, CurrentStoreProfileView

urlpatterns = [
    path("current/", CurrentStoreProfileView.as_view(), name="store-current-profile"),
    path("current/branding/", CurrentStoreBrandingView.as_view(), name="store-current-branding"),
]
