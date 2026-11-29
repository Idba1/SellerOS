from unittest import TestCase
from ml_research.revenue_forecasting import *
class RevenueForecastTests(TestCase):
 def test_models_backtest_and_emit_chart_ready_holdout(self):
  r=run_revenue_forecasting_research(generate_synthetic_revenue_series())
  self.assertEqual({c.name for c in r.candidates},{'seasonal_naive','ridge','tree','quantity_known_price'})
  self.assertEqual(len(next(c for c in r.candidates if c.name==r.selected).chart),7)
  self.assertTrue(all(c.holdout.wape_percent is not None for c in r.candidates))
 def test_invalid_or_short_series_fails_closed(self):
  with self.assertRaises(ValueError): generate_synthetic_revenue_series(days=10)
  bad=list(generate_synthetic_revenue_series()); bad[3]=DailyRevenue(bad[3].day,-1,1,1)
  with self.assertRaises(ValueError): run_revenue_forecasting_research(tuple(bad))
