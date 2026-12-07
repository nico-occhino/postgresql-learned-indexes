import unittest
import numpy as np
from native.dli.experiments.task43_filter_cohort import load_cohort, verify_exact


class CheckedFixture:
    def __init__(self):
        self.meta = {"filter": {"key": "r", "lt": 10000}, "live_matches": 2,
                     "k_eff": 2, "n": 1, "queries": "q", "selectivity": 1.0}
        self.plan = {"batches": [{"sets": {"val_ind_1": self.meta}}]}

    def payload(self, field):
        return [1, 2, 3]

    def read(self, name):
        return np.ones((1, 768), dtype="<f4").tobytes()

    def gold(self, batch, name):
        return {"k_eff": 2, "gold": [[1, 2] + [0] * 28], "ties": [[1, 2]]}


class FilterCohortTests(unittest.TestCase):
    def test_padding_and_exact_agreement(self):
        cohort = load_cohort(CheckedFixture(), 0, "val_ind_1", {1, 2})
        self.assertEqual(cohort["cap"], 2)
        self.assertEqual(verify_exact([2, 1], cohort, 0)["hits"], 2)

    def test_test_panel_rejected_before_io(self):
        with self.assertRaisesRegex(ValueError, "validation"):
            load_cohort(None, 0, "test_ind_1", set())

    def test_primary_rejects_validation_panel_before_io(self):
        with self.assertRaisesRegex(ValueError, "test panels"):
            load_cohort(None, 0, "val_ind_1", set(), primary=True)

    def test_timing_reads_only_the_unfiltered_val_set(self):
        for name, primary in (("val_ind_1", False), ("test_ind_1", False), ("val", True)):
            with self.assertRaisesRegex(ValueError, "unfiltered validation"):
                load_cohort(None, 0, name, set(), primary=primary, unfiltered_val=True)

    def test_population_mismatch(self):
        with self.assertRaisesRegex(ValueError, "population"):
            load_cohort(CheckedFixture(), 0, "val_ind_1", {1})

    def test_exact_disagreement_and_underfill(self):
        cohort = load_cohort(CheckedFixture(), 0, "val_ind_1", {1, 2})
        for ids in ([1], [1, 3]):
            with self.assertRaises(ValueError):
                verify_exact(ids, cohort, 0)


if __name__ == "__main__":
    unittest.main()
