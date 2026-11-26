import unittest

import numpy as np

from native.dli.experiments.analyze_r3_insert_only import collect, crossings, summarize_curves


class InsertOnlyAnalysisTests(unittest.TestCase):
    def test_crossing_and_censored_endpoints(self):
        r = np.array([[.8, 1], [.90, 1], [.96, 1], [.7, .85]])
        c = np.array([[2., 6.]] * len(r))
        v, s = crossings(r, c)
        np.testing.assert_allclose(v, [4, 2, np.nan, np.nan])
        self.assertEqual(s.tolist(), ["bracketed", "bracketed", "below_range", "not_attained"])
        v,s = crossings(r, c, first_point=True)
        self.assertEqual(v[2], 2)
        self.assertEqual(s[2], "first_point_upper_bound")

    def test_paired_cost_at_target(self):
        base = collect([(b,q,r,m,w) for b,r,m,w in [(1,.8,2,7),(2,1.,6,15)] for q in range(4)],(1,2),4)
        faster = base.copy()
        faster[:,:,1] /= 2
        result = summarize_curves({"base":(base,1,False),"faster":(faster,1,False)},"base",samples=37)
        self.assertAlmostEqual(result["faster"]["ratio_to_reference"],.5)
        np.testing.assert_allclose(result["faster"]["paired_ratio_ci95"],[.5,.5])
        self.assertEqual(result["faster"]["paired_resamples_without_cost"],0)

    def test_duplicate_keys_rejected(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            collect([(1,0,.8,1,None)] * 2,(1,),2)
