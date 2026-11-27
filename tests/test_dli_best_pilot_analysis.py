import unittest

import numpy as np

from native.dli.experiments.validate_dli_best_pilot import bootstrap_cost, index_by


class PilotAnalysisTest(unittest.TestCase):
    def test_crossing_and_unattained_draws(self):
        low = np.tile((.8, 100.), (32, 1))
        high = np.tile((1., 300.), (32, 1))
        weights = np.full((3, 32), 1 / 32)
        np.testing.assert_allclose(bootstrap_cost(np.stack((low, high)), weights), [200., 200., 200.])
        self.assertTrue(np.isnan(bootstrap_cost(np.stack((low, low)), weights)).all())

    def test_reject_duplicate_paired_query(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            index_by([{"query": 5}, {"query": 5}], "query")
