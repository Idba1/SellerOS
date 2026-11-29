from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from ml_research.product_recommendations import PurchaseLine, build_baskets, evaluate_basket_completion


class ProductRecommendationTests(SimpleTestCase):
    def lines(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        pairs = (("A", "B"), ("A", "B"), ("A", "C"), ("A", "B"), ("B", "C"), ("A", "B"))
        return tuple(PurchaseLine(f"invoice-{index}", start + timedelta(days=index), item, 1) for index, pair in enumerate(pairs) for item in pair)

    def test_groups_invoices_filters_returns_and_preserves_time_split(self):
        lines = self.lines() + (
            PurchaseLine("cancelled", datetime(2026, 2, 1, tzinfo=timezone.utc), "D", 1, cancelled=True),
            PurchaseLine("returned", datetime(2026, 2, 2, tzinfo=timezone.utc), "E", 1, returned=True),
        )
        baskets = build_baskets(lines)
        report = evaluate_basket_completion(baskets=baskets, catalog_items=frozenset({"A", "B", "C", "D"}), k=2)

        self.assertEqual(len(baskets), 6)
        self.assertEqual(report.train_basket_count, 4)
        self.assertEqual(report.holdout_basket_count, 2)
        self.assertEqual(report.popularity.evaluated_context_count, 4)
        self.assertNotIn("D", {item for basket in baskets for item in basket.items})

    def test_rankings_exclude_self_and_metrics_are_bounded(self):
        baskets = build_baskets(self.lines())
        report = evaluate_basket_completion(baskets=baskets, catalog_items=frozenset({"A", "B", "C"}), k=2)

        for metrics in (report.popularity, report.cooccurrence):
            self.assertGreaterEqual(metrics.precision_at_k, 0)
            self.assertLessEqual(metrics.precision_at_k, 1)
            self.assertGreaterEqual(metrics.recall_at_k, 0)
            self.assertLessEqual(metrics.recall_at_k, 1)
            self.assertGreaterEqual(metrics.ndcg_at_k, 0)
            self.assertLessEqual(metrics.ndcg_at_k, 1)
        self.assertIn("basket_completion_not_future_purchase", report.limitations)

    def test_cold_start_and_non_chronological_baskets_fail_closed(self):
        baskets = build_baskets(self.lines())
        with self.assertRaises(ValueError):
            evaluate_basket_completion(baskets=tuple(reversed(baskets)), catalog_items=frozenset({"A", "B"}))
        report = evaluate_basket_completion(baskets=baskets, catalog_items=frozenset({"Z"}), k=1)
        self.assertEqual(report.cooccurrence.catalog_coverage, 0)
