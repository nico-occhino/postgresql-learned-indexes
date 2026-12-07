import unittest
import numpy as np
from a14_4_independent import w090, compare, gate, BATCHES


def obs(hits_rows, work_rows, k=30, upper_shift=0):
    hits = np.array(hits_rows, dtype=np.int64)
    work = np.array(work_rows, dtype=np.float64)
    n = hits.shape[1]
    W, idx, up = w090(hits.sum(axis=1), work.mean(axis=1), n, k)
    return {"ids": list(range(n)), "k": k, "hits": hits, "work": work, "W": W, "idx": idx, "upper": up}


class W090(unittest.TestCase):
    def test_exact_boundary_and_interpolation(self):
        # 1,000 queries, exactly 27,000 of 30,000 hits at the second knob: reached (C1), fraction clamps to 1.
        W, i, up = w090(np.array([26000, 27000]), np.array([100.0, 200.0]), 1000, 30)
        self.assertEqual((W, i, up), (200.0, 1, False))
        W, i, up = w090(np.array([24000, 28000]), np.array([100.0, 200.0]), 1000, 30)
        self.assertAlmostEqual(W, 175.0)
        self.assertEqual(w090(np.array([27000]), np.array([50.0]), 1000, 30), (50.0, 0, True))
        self.assertEqual(w090(np.array([1000]), np.array([50.0]), 1000, 30), (None, None, False))


class Compare(unittest.TestCase):
    def test_identical_arms(self):
        rng = np.random.default_rng(1)
        h = rng.integers(20, 31, (3, 50)); h.sort(axis=0)
        w = np.array([[100] * 50, [200] * 50, [400] * 50])
        x = {b: obs(h, w) for b in BATCHES}
        r = compare(x, x, 64)
        self.assertAlmostEqual(r["R"], 1.0)
        self.assertEqual(r["ci95"], [1.0, 1.0])
        self.assertEqual(r["decision"], "equivalent")

    def test_upper_bound_rule(self):
        hi = np.full((2, 40), 30); w = np.array([[100] * 40, [300] * 40])
        lo = np.array([[20] * 40, [30] * 40])
        x = {b: obs(hi, w) for b in BATCHES}  # first-point crossing: upper bound on X
        y = {b: obs(lo, w) for b in BATCHES}
        r = compare(x, y, 32)
        self.assertTrue(r["upper_bound_x"])
        self.assertIn(r["decision"], ("better", "not decidable (upper bound)"))


class Gate(unittest.TestCase):
    def test_drop_rules(self):
        row = lambda w, e=0, wd=0: {"hits": 30, "k": 30, "work": w, "route": {"exact_members": e, "widenings": wd}}  # noqa: E731
        data = {("test_ind_1", 1): {1000: {0: row(500)}, 2000: {0: row(400)}},
                ("test_ind_0.1", 1): {1000: {0: row(500, 0, 1)}, 2000: {0: row(400)}}}
        g = gate(data, {"test_ind_1"})
        self.assertFalse(g["pass"])
        self.assertEqual(g["failure_count"], 1)  # s = 1 drop fails; the filtered drop is explained by a widening


if __name__ == "__main__":
    unittest.main()
