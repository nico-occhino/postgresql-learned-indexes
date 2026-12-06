import unittest
from native.dli.experiments.analyze_hnsw_order_diagnostic import strict_projection


class StrictEmitterTests(unittest.TestCase):
    def test_discards_later_closer_candidate(self):
        rows=[[1,.2],[2,.1],[3,.3]]
        self.assertEqual(strict_projection(rows),[[1,.2],[3,.3]])
        self.assertEqual(rows,[[1,.2],[2,.1],[3,.3]])

    def test_equal_distance_is_retained(self):
        self.assertEqual(strict_projection([[2,.2],[1,.2]]),[[2,.2],[1,.2]])

    def test_empty_and_sorted_streams(self):
        self.assertEqual(strict_projection([]),[])
        self.assertEqual(strict_projection([[1,.1],[2,.2]]),[[1,.1],[2,.2]])
