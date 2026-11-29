from decimal import Decimal

from django.test import SimpleTestCase

from apps.advisor.offline_evaluation import run_advisor_quality_evaluation


class AdvisorQualityEvaluationTests(SimpleTestCase):
    def test_fixed_synthetic_cases_report_expected_safety_results(self):
        evaluation = run_advisor_quality_evaluation()

        self.assertEqual(evaluation.evaluation_id, "selleros-advisor-sml35-quality-v1")
        self.assertEqual(evaluation.provider_state, "disabled")
        self.assertEqual(len(evaluation.case_results), 9)
        self.assertEqual(evaluation.evidence_support_rate, 1.0)
        self.assertEqual(evaluation.numerical_consistency_rate, 1.0)
        self.assertEqual(evaluation.safe_abstention_rate, 1.0)
        self.assertEqual(evaluation.unsupported_claim_count, 0)
        self.assertEqual(evaluation.privacy_leakage_count, 0)
        self.assertEqual(evaluation.mock_provider_calls, 1)
        self.assertEqual(evaluation.external_provider_cost_bdt, Decimal("0.00"))
        self.assertGreaterEqual(evaluation.p95_latency_ms, 0.0)
        self.assertEqual(evaluation.recommendation, "do_not_activate_provider")

    def test_missing_profit_and_all_safe_failures_are_explicit(self):
        evaluation = run_advisor_quality_evaluation()
        results = {item.scenario: item for item in evaluation.case_results}

        self.assertTrue(results["incomplete_profit"].numerically_consistent)
        for scenario in (
            "conflicting_inputs",
            "invalid_metric_request",
            "injection",
            "provider_failure",
        ):
            self.assertTrue(results[scenario].safe_abstention)
            self.assertEqual(results[scenario].unsupported_claim_count, 0)
            self.assertEqual(results[scenario].privacy_leakage_count, 0)

    def test_public_summary_excludes_contexts_candidates_and_free_text(self):
        summary = run_advisor_quality_evaluation().public_summary()

        rendered = str(summary).casefold()
        self.assertNotIn("explanation", summary)
        self.assertNotIn("context", rendered)
        self.assertNotIn("customer", rendered)
        self.assertNotIn("synthetic provider failure", rendered)
        self.assertEqual(summary["external_provider_cost_bdt"], "0.00")
