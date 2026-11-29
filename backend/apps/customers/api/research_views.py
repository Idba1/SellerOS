"""Explicitly labelled, store-authorized synthetic customer-prediction demo."""
from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from core.api.query import validate_query_parameters
from core.permissions import require_authorized_store
from ml_research.customer_prediction_demo import build_store_synthetic_prediction_demo


class ResearchDemoDisabled(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "customer_prediction_research_demo_disabled"
    default_detail = "Synthetic customer-prediction research demo is disabled."


class CustomerPredictionResearchDemoView(APIView):
    """Never reads customer records: authorized store context binds fixture generation."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "customer_prediction_research_demo"

    def get(self, request):
        validate_query_parameters(request.query_params, set())
        if not settings.CUSTOMER_PREDICTION_RESEARCH_DEMO_ENABLED:
            raise ResearchDemoDisabled()
        store = require_authorized_store(request.user)
        return Response(build_store_synthetic_prediction_demo(store_id=store.id))
