from decimal import Decimal
from unittest import TestCase

from ml_research.scenario import simulate


class ScenarioTests(TestCase):
    def test_precision_and_single_discount_deduction(self):
        result = simulate(
            Decimal("100"),
            Decimal("40"),
            Decimal("2"),
            Decimal("10"),
            Decimal("5"),
            Decimal("5"),
        )
        self.assertEqual(result["revenue_bdt"], Decimal("190.00"))
        self.assertEqual(result["cost_bdt"], Decimal("90.00"))
        self.assertEqual(result["estimated_profit_bdt"], Decimal("100.00"))

    def test_zero_volume_and_negative_profit_are_valid_hypotheticals(self):
        self.assertEqual(
            simulate(Decimal("100"), Decimal("40"), Decimal("0")),
            {
                "revenue_bdt": Decimal("0.00"),
                "cost_bdt": Decimal("0.00"),
                "estimated_profit_bdt": Decimal("0.00"),
            },
        )
        self.assertEqual(
            simulate(Decimal("10"), Decimal("40"), Decimal("1"))["estimated_profit_bdt"],
            Decimal("-30.00"),
        )

    def test_invalid_values_fail_closed(self):
        for values in (("1", "1", "1", "2"), ("NaN", "1", "1", "0"), ("-1", "1", "1", "0")):
            with self.subTest(values=values), self.assertRaises(ValueError):
                simulate(*(Decimal(value) for value in values))
