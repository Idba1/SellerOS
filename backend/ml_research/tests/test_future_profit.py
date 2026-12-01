from decimal import Decimal
from unittest import TestCase
from ml_research.future_profit import *
class FutureProfitTests(TestCase):
 def test_composes_complete_known_components_without_double_discount(self):
  r=compose_projected_profit(ProjectedProfitInput(Decimal('1000'),Decimal('400'),Decimal('50'),Decimal('100')))
  self.assertEqual((r.state,r.estimated_operational_profit_bdt),('estimated',Decimal('450.00')))
 def test_missing_or_negative_components_fail_safe(self):
  self.assertEqual(compose_projected_profit(ProjectedProfitInput(Decimal('1'),None,Decimal('0'),Decimal('0'))).state,'incomplete')
  with self.assertRaises(ValueError): compose_projected_profit(ProjectedProfitInput(Decimal('-1'),Decimal('0'),Decimal('0'),Decimal('0')))
