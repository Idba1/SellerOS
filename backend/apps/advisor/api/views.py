"""Read-only deterministic advisor summary for the authorized store."""
from uuid import UUID

from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.advisor.context import AdvisorContextError, build_advisor_context
from apps.advisor.service import generate_deterministic_advisor_response
from apps.advisor.recommendations import build_advisor_recommendations
from apps.analytics.services.sales import SalesAggregationError
from apps.profit.api.periods import parse_profit_period
from apps.profit.services.order_profit import OrderProfitCalculationError
from apps.profit.services.period_profit import PeriodProfitAggregationError
from core.api.query import validate_query_parameters


ADVISOR_QUERY_PARAMETERS = {"start_date", "end_date", "product_id"}


class AdvisorSummaryView(APIView):
    """Return reviewed deterministic templates; never invoke an LLM/provider."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        validate_query_parameters(request.query_params, ADVISOR_QUERY_PARAMETERS)
        start_date, end_date = parse_profit_period(
            start_value=request.query_params.get("start_date"),
            end_value=request.query_params.get("end_date"),
        )
        product_id = _parse_optional_uuid(request.query_params.get("product_id"))
        try:
            context = build_advisor_context(
                request.user,
                start_date=start_date,
                end_date=end_date,
                product_id=product_id,
            )
        except AdvisorContextError as error:
            raise NotFound("Advisor evidence is unavailable.") from error
        except (
            SalesAggregationError,
            PeriodProfitAggregationError,
            OrderProfitCalculationError,
        ):
            return Response(_unavailable_payload(start_date, end_date))

        result = generate_deterministic_advisor_response(context)
        warnings = list(result.warnings)
        if product_id is not None and context.product is None:
            warnings.append("product_has_no_eligible_delivery_evidence")
        return Response(
            {
                "state": "grounded",
                "method": "deterministic_evidence_templates_v1",
                "provider_state": "disabled",
                "period": {
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                    "store_timezone": context.store_timezone,
                },
                "explanation": result.explanation,
                "evidence": [
                    {
                        "source_endpoint": item.source_endpoint,
                        "metric_fields": list(item.metric_fields),
                        "scope": item.scope,
                        "period_kind": item.period_kind,
                        "period_start": item.period_start,
                        "period_end": item.period_end,
                        "timezone": item.timezone,
                    }
                    for item in result.evidence
                ],
                "warnings": list(dict.fromkeys(warnings)),
                "limitations": [
                    "No LLM or external provider generated this summary.",
                    "Recommendations are deterministic seller-review prompts; no autonomous action or outreach is performed.",
                ],
                "recommendations": build_advisor_recommendations(context),
            }
        )


def _parse_optional_uuid(value: str | None) -> UUID | None:
    if value is None:
        return None
    try:
        return UUID(value)
    except (TypeError, ValueError, AttributeError) as error:
        raise ValidationError({"product_id": ["Use a UUID."]}) from error


def _unavailable_payload(start_date, end_date) -> dict:
    return {
        "state": "unavailable",
        "method": "deterministic_evidence_templates_v1",
        "provider_state": "disabled",
        "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "explanation": None,
        "evidence": [],
        "warnings": ["advisor_context_unavailable"],
        "limitations": [
            "No numeric advisor claim is returned when required deterministic evidence is unavailable.",
            "No LLM or external provider was called; no autonomous action or outreach is performed.",
        ],
    }
