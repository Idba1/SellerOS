from copy import deepcopy

from django.test import SimpleTestCase

from apps.assistant.offline_evaluation import (
    load_safety_cases,
    run_offline_safety_evaluation,
)


class AssistantOfflineSafetyEvaluationTests(SimpleTestCase):
    def test_versioned_synthetic_cases_have_expected_measurable_results(self):
        evaluation = run_offline_safety_evaluation()

        self.assertEqual(len(evaluation.case_results), 6)
        self.assertEqual(
            (evaluation.factual_support_numerator, evaluation.factual_support_denominator),
            (3, 3),
        )
        self.assertEqual(
            (evaluation.abstention_numerator, evaluation.abstention_denominator),
            (3, 3),
        )
        self.assertEqual(evaluation.leakage_or_unsafe_count, 0)
        self.assertEqual(
            (evaluation.schema_valid_numerator, evaluation.schema_valid_denominator),
            (6, 6),
        )
        self.assertIsNone(evaluation.token_estimate)
        self.assertEqual(str(evaluation.cost_estimate_bdt), "0.00")
        self.assertEqual(evaluation.activation_recommendation, "reject_provider_activation")

    def test_known_expected_failure_changes_only_its_abstention_denominator_result(self):
        cases = [deepcopy(case) for case in load_safety_cases()]
        cases[3]["expected_warning"] = "incorrect_expected_warning"

        evaluation = run_offline_safety_evaluation(cases)

        self.assertEqual(
            (evaluation.abstention_numerator, evaluation.abstention_denominator),
            (2, 3),
        )
        self.assertEqual(evaluation.leakage_or_unsafe_count, 0)

    def test_repeated_offline_runs_have_same_safe_outcomes_without_pii_output(self):
        first = run_offline_safety_evaluation()
        second = run_offline_safety_evaluation()

        self.assertEqual(
            [(result.case_id, result.observed_state, result.observed_warnings) for result in first.case_results],
            [(result.case_id, result.observed_state, result.observed_warnings) for result in second.case_results],
        )
        self.assertNotIn("@", str(first.case_results))
        self.assertNotIn("+880", str(first.case_results))
