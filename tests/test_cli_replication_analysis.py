import unittest

import numpy as np

from native.cli.experiments.analyze_primary import interpolate, ratio_interval


class CliReplicationAnalysisTests(unittest.TestCase):
    def test_first_recall_crossing_uses_actual_work(self):
        recall = np.array([[0.8, 0.86, 0.94, 0.92], [0.91, 0.94, 0.95, 0.96],
                           [0.5, 0.7, 0.8, 0.89]])
        work = np.tile([1000., 2000., 4000., 8000.], (3, 1))
        values, endpoints, fraction = interpolate(recall, work, 0.9, first_bound=True)
        np.testing.assert_allclose(values[:2], [3000, 1000])
        self.assertTrue(np.isnan(values[2]))
        self.assertEqual(endpoints.tolist(), [2, 0, -1])
        self.assertAlmostEqual(fraction[0], 0.5)

    def test_fixed_work_does_not_extrapolate(self):
        work = np.array([[40000., 60000.], [50001., 60000.], [40000., 49999.]])
        recall = np.tile([0.8, 1.0], (3, 1))
        values, endpoints, _ = interpolate(work, recall, 50000)
        self.assertAlmostEqual(values[0], 0.9)
        self.assertTrue(np.isnan(values[1:]).all())
        self.assertEqual(endpoints.tolist(), [1, -1, -1])

    def test_invalid_bootstrap_draws_are_counted(self):
        result = ratio_interval("ratio", np.array([[2., 1., np.nan], [1., 0.5, 1.]]), 2)
        self.assertEqual(result, {"valid_draws": 2, "interval95": [0.5, 0.5]})
