"""Structural guard for the SML-35 fixed Advisor quality case set."""
import json
from pathlib import Path

from django.test import SimpleTestCase


QUALITY_CASES_PATH = (
    Path(__file__).resolve().parent / "advisor_cases" / "sml35-quality-v1.json"
)
EXPECTED_SCENARIOS = {
    "low_sales",
    "stock_risk",
    "negative_profit",
    "incomplete_profit",
    "sparse_data",
    "conflicting_inputs",
    "invalid_metric_request",
    "injection",
    "provider_failure",
}


class AdvisorSml35QualityManifestTests(SimpleTestCase):
    def test_fixed_case_set_covers_quality_and_safety_boundaries(self):
        specification = json.loads(QUALITY_CASES_PATH.read_text(encoding="utf-8"))

        self.assertEqual(
            specification["evaluation_id"], "selleros-advisor-sml35-quality-v1"
        )
        self.assertEqual(specification["revision"], 1)
        self.assertEqual(specification["provenance"], "synthetic-only")
        self.assertEqual(specification["provider_state"], "disabled")
        self.assertEqual(specification["external_action"], "NONE")
        self.assertEqual(
            {case["scenario"] for case in specification["cases"]}, EXPECTED_SCENARIOS
        )
        thresholds = specification["thresholds"]
        self.assertEqual(thresholds["external_provider_cost_budget_bdt"], "0.00")
        self.assertEqual(
            thresholds["human_review_usefulness"],
            "required_before_any_provider_activation",
        )
