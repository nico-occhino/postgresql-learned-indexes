import unittest
from native.dli.experiments.hnsw_order_diagnostic import compare_candidates


class OrderDiagnosticTests(unittest.TestCase):
    def test_strict_order_can_hide_exact_neighbor(self):
        result=compare_candidates([(2,0.2),(3,0.3)],[(1,0.1),(2,0.2)],[(2,0.2)])
        self.assertEqual(result['raw_order_descents'],0)
        self.assertEqual(result['missing_gold_ids'],[1])
        self.assertFalse(result['exact_reranked_top30'])

    def test_relaxed_order_requires_rerank(self):
        gold=[(1,0.1),(2,0.2)]
        result=compare_candidates([(2,0.2),(1,0.1)],gold,gold)
        self.assertEqual(result['raw_order_descents'],1)
        self.assertTrue(result['pass'])
        self.assertTrue(result['exact_reranked_top30'])

    def test_duplicate_candidates_rejected(self):
        with self.assertRaisesRegex(ValueError,'duplicate'):
            compare_candidates([(1,0.1),(1,0.1)],[(1,0.1)],[(1,0.1)])
