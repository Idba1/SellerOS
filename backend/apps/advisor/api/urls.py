from django.urls import path

from .views import AdvisorSummaryView


urlpatterns = [
    path("summary/", AdvisorSummaryView.as_view(), name="advisor-summary"),
]
