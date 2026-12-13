import unittest
from pg_matched_cost import pair, performance, released


class Cost(unittest.TestCase):
    def point(self, hits, k=10):
        grid = {kn: {0: dict(k_eff=k, recall30_g1=h, scored_total=kn, elapsed_ns=kn)}
                for kn, h in zip(sorted(released.SENS_GRIDS['ivfflat']), hits)}
        return performance(grid, 'ivfflat', 1)

    def test_bounds(self):
        x = self.point([9]*10)
        y = self.point([8]+[10]*9)
        self.assertNotIn('W', pair(x, y)['delta'])
        self.assertAlmostEqual(pair(x, y)['delta']['recall'], .1)
        self.assertEqual(y['W'], 1.5)
        self.assertNotIn('delta', pair(y, self.point([8]*10)))
        self.assertTrue(self.point([0]*10, 0)['excluded'])

    def test_invalid(self):
        for hits in ([9]*9, [11]*10):
            with self.assertRaises(ValueError):
                self.point(hits)
