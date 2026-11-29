from unittest import TestCase
from uuid import UUID

from ml_research.customer_prediction_demo import build_store_synthetic_prediction_demo


class CustomerPredictionDemoTests(TestCase):
    store_id = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")

    def test_demo_is_deterministic_computed_and_explicitly_synthetic(self):
        first = build_store_synthetic_prediction_demo(store_id=self.store_id)
        second = build_store_synthetic_prediction_demo(store_id=self.store_id)

        self.assertEqual(first, second)
        self.assertEqual(first["state"], "synthetic_research_demo")
        self.assertEqual(first["models"]["repeat_purchase"]["identity"], "logistic_regression_c_1")
        self.assertEqual(first["models"]["inactivity_risk"]["identity"], "recency_baseline_retained")
        self.assertEqual(first["models"]["estimated_90_day_revenue"]["identity"], "ridge_alpha_0.25")
        self.assertEqual(first["rfm_clustering"]["selected_k"], 4)
        self.assertEqual(len(first["rfm_clustering"]["profiles"]), 4)
        self.assertEqual(len(first["predictions"]), 4)
        self.assertNotIn(str(self.store_id), str(first))
        for prediction in first["predictions"]:
            for key in ("repeat_purchase", "inactivity_risk"):
                score = prediction[key]
                self.assertGreaterEqual(score["probability"], 0)
                self.assertLessEqual(score["probability"], 1)
                self.assertEqual(score["qualification_state"], "research_unqualified")
            self.assertGreaterEqual(float(prediction["estimated_90_day_revenue"]["estimated_revenue_bdt"]), 0)
            self.assertEqual(prediction["estimated_90_day_revenue"]["target_definition"], "estimated_90_day_eligible_delivered_revenue")
            self.assertTrue(prediction["exploratory_rfm_cluster"].startswith("Exploratory RFM cluster "))
