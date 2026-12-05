"""Synthetic known answers for independent Family D; no A10.3 result opened."""
import unittest

import numpy as np

from analyze import FAMILY_SIZE, compare, first_crossing, schedule, classify


def arm(first_hits=18, second_hits=30, scale=1.0):
    hits = np.asarray([[first_hits] * 1000, [second_hits] * 1000], dtype=np.int16)
    work = np.asarray([[100.0 * scale] * 1000, [200.0 * scale] * 1000])
    timed = np.asarray([[1000.0 * scale] * 1000, [2000.0 * scale] * 1000])
    return {b: {"hits": hits, "work": work, "timed": timed, "knobs": [30, 45]}
            for b in range(1, 21)}


class FamilyDKnownAnswers(unittest.TestCase):
    def test_schedule_has_frozen_18_rows(self):
        rows = schedule()
        self.assertEqual(len(rows), FAMILY_SIZE)
        self.assertEqual(rows[0], (("DLI-best", 2), ("DLI-best", 1), "work"))
        self.assertEqual(rows[-1], (("DLI-best", 8), ("HNSW", 8), "latency"))
        self.assertNotIn((("DLI-best", 1), ("HNSW", 1), "work"), rows)

    def test_c1_integer_exact_boundary(self):
        hits = np.asarray([[27] * 1000, [30] * 1000], dtype=np.int16)
        work = np.asarray([[100.0] * 1000, [200.0] * 1000])
        self.assertEqual(first_crossing(hits, work), (100.0, "upper_bound", 0))

    def test_interpolated_crossing(self):
        hits = np.asarray([[18] * 1000, [30] * 1000], dtype=np.int16)
        work = np.asarray([[100.0] * 1000, [200.0] * 1000])
        value, kind, index = first_crossing(hits, work)
        self.assertEqual((value, kind, index), (175.0, "interpolated", 1))

    def test_identical_arms_work_and_latency(self):
        rows = arm()
        for metric in ("work", "latency"):
            result = compare(rows, rows, metric, resamples=21)
            self.assertEqual(result["R"], 1.0)
            self.assertEqual(result["ci95"], [1.0, 1.0])
            self.assertEqual(result["ci_bonferroni"], [1.0, 1.0])
            self.assertEqual(result["decision"], "equivalent")
            self.assertEqual(result["attained_both"], 20)

    def test_nonattainment(self):
        result = compare(arm(first_hits=1, second_hits=20), arm(), "work", resamples=3)
        self.assertIsNone(result["R"])
        self.assertEqual(result["decision"], "not attained")

    def test_a2_upper_bound_direction(self):
        self.assertEqual(classify(.8, [.7, .8], 1., True, False)[0], "better")
        self.assertEqual(classify(1., [.98, 1.02], 1., True, False)[0],
                         "not decidable (upper bound)")
        self.assertEqual(classify(1.2, [1.1, 1.3], 1., False, True)[0], "worse")
        self.assertEqual(classify(.8, [.7, .8], .75, True, False)[0], "descriptive")
        self.assertEqual(classify(.8, [.7, .8], .75, True, True)[0], "descriptive")


if __name__ == "__main__":
    unittest.main()
