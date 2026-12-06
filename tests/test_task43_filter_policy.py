import unittest

from native.dli.experiments.task43_filter_policy import (
    FPG_SCAN_SETTINGS, apply_fpg_scan_settings, candidate_cap,
    checked_work, candidate_coverage,
)


class FrozenFilterPolicy(unittest.TestCase):
    def test_frozen_scan_settings_are_applied_each_request(self):
        class DB:
            def __init__(self):
                self.calls = []

            def execute(self, query, values):
                self.calls.append((query, values))

        db = DB()
        apply_fpg_scan_settings(db, "hnsw")
        self.assertEqual([values for _, values in db.calls],
                         list(FPG_SCAN_SETTINGS["hnsw"]))
        self.assertIn(("hnsw.iterative_scan", "relaxed_order"),
                      FPG_SCAN_SETTINGS["hnsw"])
        self.assertIn(("hnsw.max_scan_tuples", "100000"),
                      FPG_SCAN_SETTINGS["hnsw"])
        self.assertIn(("ivfflat.iterative_scan", "relaxed_order"),
                      FPG_SCAN_SETTINGS["ivfflat"])
        self.assertIn(("ivfflat.max_probes", "32768"),
                      FPG_SCAN_SETTINGS["ivfflat"])
        with self.assertRaises(ValueError):
            apply_fpg_scan_settings(db, "unknown")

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
