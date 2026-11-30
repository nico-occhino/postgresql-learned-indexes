import unittest

from native.dli.experiments.imbalance_trigger import publication_decision


def census(buffer, **levels):
    return {"generation": 7, "buffer_live": buffer, "levels": [
        {"level": int(level[1:]), "buckets": [{"live": count} for count in counts]}
        for level, counts in levels.items()
    ]}


class ImbalanceTriggerTests(unittest.TestCase):
    def test_level_one_reuses_even_an_imbalanced_model(self):
        decision = publication_decision(census(5_000, l1=[45_000, *([0] * 9)]))
        self.assertEqual(decision["target_level"], 1)
        self.assertEqual(decision["max_over_mean"], 10)
        self.assertFalse(decision["retrain"])

    def test_threshold_includes_empty_buckets_and_matches_exact_equality(self):
        decision = publication_decision(census(5_000, l1=[50_000], l2=[80_000, 20_000, *([0] * 8)]))
        self.assertEqual(decision["target_level"], 2)
        self.assertEqual(decision["max_over_mean"], 8)
        self.assertTrue(decision["retrain"])

    def test_balanced_target_reuses_and_an_empty_target_fits_normally(self):
        decision = publication_decision(census(5_000, l1=[50_000], l2=[25_000] * 10))
        self.assertTrue(decision["occupied"])
        self.assertFalse(decision["retrain"])
        decision = publication_decision(census(5_000, l1=[50_000], l2=[50_000] * 10))
        self.assertEqual(decision["target_level"], 3)
        self.assertFalse(decision["occupied"])
        # Passing false leaves empty-level first training to the native path.
        self.assertFalse(decision["retrain"])

    def test_requires_a_ready_buffer(self):
        with self.assertRaisesRegex(ValueError, "below its publication threshold"):
            publication_decision(census(4_999))
