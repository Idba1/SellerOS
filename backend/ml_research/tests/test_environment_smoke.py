"""Offline smoke checks for the separate ML research environment."""
import unittest


class ResearchEnvironmentSmokeTests(unittest.TestCase):
    def test_approved_research_packages_import_and_support_time_aware_work(self):
        import joblib
        import numpy as np
        import pandas as pd
        from sklearn.model_selection import TimeSeriesSplit

        first = np.random.default_rng(17).integers(0, 10, size=4).tolist()
        second = np.random.default_rng(17).integers(0, 10, size=4).tolist()
        frame = pd.DataFrame({"day": range(4), "units": first})
        folds = list(TimeSeriesSplit(n_splits=2).split(frame))

        self.assertEqual(first, second)
        self.assertEqual(frame["units"].tolist(), first)
        self.assertEqual(len(folds), 2)
        self.assertEqual(
            joblib.hash({"seed": 17, "units": first}),
            joblib.hash({"seed": 17, "units": second}),
        )
