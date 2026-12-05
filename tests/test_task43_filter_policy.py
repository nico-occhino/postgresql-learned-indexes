import unittest

from native.dli.experiments.task43_filter_policy import candidate_cap, checked_work, candidate_coverage


class FrozenFilterPolicy(unittest.TestCase):
    def test_exact_caps_for_every_independent_selectivity(self):
        expected = {"1": 1000, "0.3": 1000, "0.1": 1200,
                    "0.03": 4000, "0.01": 12000, "0.003": 40000}
        self.assertEqual({s: candidate_cap(100000, s) for s in expected}, expected)

    def test_live_census_bounds_cap(self):
        self.assertEqual(candidate_cap(10000, "0.003"), 10000)
        self.assertEqual(candidate_cap(500, "1"), 500)
        self.assertEqual(candidate_cap(0, "1"), 0)

    def test_rejects_unregistered_selectivity(self):
        for value in ("0.005", "0.10", 0.1, "nan"):
            with self.assertRaises(ValueError):
                candidate_cap(100000, value)

    def test_reconciles_every_distance_evaluation(self):
        self.assertEqual(checked_work(240, 33, 273), 273)
        for counts in ((240, 33, 240), (0, 33, 33), (240, -1, 239),
                       (240.0, 33, 273)):
            with self.assertRaises(ValueError):
                checked_work(*counts)

    def test_candidate_coverage_is_a_fail_closed_gate(self):
        self.assertEqual(candidate_coverage([1, 2, 4], [2, 4], 3)["pass"], True)
        self.assertEqual(candidate_coverage([1, 2, 4], [2, 3], 3)["missing_gold_ids"], [3])
        with self.assertRaises(ValueError):
            candidate_coverage([1, 1], [1], 3)
        with self.assertRaises(ValueError):
            candidate_coverage([1, 2, 3], [1], 2)


if __name__ == "__main__":
    unittest.main()
