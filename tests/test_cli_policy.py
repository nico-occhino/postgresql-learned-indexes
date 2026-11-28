import math
import unittest

from native.cli.policy import (
    dedrift_selection,
    entropy_bits,
    entropy_trigger,
    grow_output,
    growth_trigger,
    imbalance_trigger,
    initial_shape,
    recluster_shape,
    replay_quotas,
    routing_accuracy_loss,
    shrink_output,
    split_shape,
)


class CliPolicyTest(unittest.TestCase):
    def test_build_equations_floor_after_division_and_cap_the_sample(self):
        self.assertEqual(initial_shape(100_000, 1_024), (195, 19_968))
        self.assertEqual(initial_shape(30_000, 10_240), (5, 5_120))
        self.assertEqual(initial_shape(100, 10_240), (2, 100))
        self.assertEqual(initial_shape(750, 1_000), (2, 200))
        with self.assertRaises(ValueError):
            initial_shape(0, 10)

    def test_split_equations_round_up_and_cap_the_sample(self):
        self.assertEqual(split_shape(2_300, 1_024), (3, 300))
        self.assertEqual(split_shape(1_025, 1_024), (2, 200))
        self.assertEqual(split_shape(150, 100), (2, 150))
        with self.assertRaises(ValueError):
            split_shape(1_024, 1_024)

    def test_recluster_equations_scale_the_pool_sample_with_capacity(self):
        self.assertEqual(recluster_shape(10_000, 1_000), (20, 2_000))
        self.assertEqual(recluster_shape(10_000, 2_000), (10, 2_000))
        self.assertEqual(recluster_shape(1, 1_000), (1, 1))
        with self.assertRaises(ValueError):
            recluster_shape(0, 1_000)

    def test_output_grows_by_copy_and_shrinks_by_map(self):
        original = ((0.0, 1.0), (2.0, 3.0), (4.0, 5.0))
        bias = (-0.0, 10.0, 20.0)
        grown, grown_bias, new_ids = grow_output(original, bias, parent=1, copies=2)
        self.assertEqual(new_ids, (3, 4))
        self.assertEqual(grown, original + (original[1], original[1]))
        self.assertEqual(grown_bias, bias + (10.0, 10.0))
        self.assertEqual(math.copysign(1, grown_bias[0]), -1)

        shrunk, shrunk_bias, old_to_new = shrink_output(grown, grown_bias, (0, 3))
        self.assertEqual(old_to_new, (None, 0, 1, None, 2))
        self.assertEqual(shrunk, (grown[1], grown[2], grown[4]))
        self.assertEqual(shrunk_bias, (grown_bias[1], grown_bias[2], grown_bias[4]))
        with self.assertRaises(ValueError):
            grow_output(original, bias, parent=9, copies=1)
        with self.assertRaises(ValueError):
            shrink_output(shrunk, shrunk_bias, (0, 1, 2))

    def test_routing_loss_counts_only_untouched_assignments(self):
        self.assertAlmostEqual(routing_accuracy_loss((1, 2, 3, 4), (1, 2, 0, 4)), 0.25)
        self.assertEqual(routing_accuracy_loss((), ()), 0.0)
        with self.assertRaises(ValueError):
            routing_accuracy_loss((1,), ())

    def test_dedrift_matches_six_pinned_known_answers(self):
        cases = (
            ((80, 10, 90, 5, 70, 20), 100, (0, 1, 2, 3, 4, 5)),
            ((50, 60, 70, 80, 300), 1_000, (0, 1, 2, 3, 4)),
            ((100, 100, 1, 1), 50, (0, 1, 2, 3)),
            # This tied result is the v2 stable-ID rule and differs from ablation.
            ((10,) * 9 + (11,), 1_000, (0, 1, 2, 3, 4, 9)),
            ((0, 0, 0, 5), 1, ()),
            ((70, 60, 50, 40, 30, 20, 10), 1_000, (0, 1, 2, 3, 5, 6)),
        )
        for sizes, capacity, expected in cases:
            with self.subTest(sizes=sizes, capacity=capacity):
                self.assertEqual(dedrift_selection(dict(enumerate(sizes)), capacity), expected)

    def test_dedrift_lower_median_empty_and_sparse_stable_ids(self):
        # The lower median 10 gives ceil(31/10) = 4 rather than ceil(31/11) = 3.
        self.assertEqual(dedrift_selection({0: 5, 1: 10, 2: 12, 3: 19}, 15), (0, 1, 2, 3))
        self.assertEqual(dedrift_selection({}, 10), ())
        self.assertEqual(dedrift_selection({5: 0, 4: 0}, 10), ())
        self.assertEqual(dedrift_selection({4: 10, 2: 10, 1: 10, 9: 0}, 20), (1, 2))

    def test_entropy_is_stable_and_in_bits(self):
        self.assertAlmostEqual(entropy_bits((0.0,) * 8), 3.0)
        self.assertLess(entropy_bits((100.0, 0.0, 0.0)), 1e-30)
        self.assertAlmostEqual(entropy_bits((1.0, 1.0, -math.inf)), 1.0)
        expected = -(0.75 * math.log2(0.75) + 0.25 * math.log2(0.25))
        self.assertAlmostEqual(entropy_bits((math.log(3) + 800, 800)), expected)
        self.assertEqual(entropy_bits((1e308, -1e308)), 0.0)
        for logits in ((0, math.nan), (0, math.inf), (-math.inf,), ()):
            with self.subTest(logits=logits), self.assertRaises(ValueError):
                entropy_bits(logits)

    def test_entropy_and_growth_use_strict_boundaries(self):
        self.assertFalse(entropy_trigger(None, 2.0))
        self.assertFalse(entropy_trigger(2.3, 2.0))
        self.assertTrue(entropy_trigger(2.31, 2.0))
        self.assertTrue(entropy_trigger(math.nextafter(2.3, math.inf), 2.0))
        self.assertFalse(growth_trigger(100, 10))
        self.assertTrue(growth_trigger(101, 10))

    def test_imbalance_includes_empty_buckets_and_uses_exact_products(self):
        self.assertTrue(imbalance_trigger((10,) + (0,) * 7))
        self.assertFalse(imbalance_trigger((8,) + (1,) * 79))
        self.assertFalse(imbalance_trigger((0,) * 4))
        self.assertFalse(imbalance_trigger((2**62,) + (0,) * 6))
        self.assertTrue(imbalance_trigger((2**62,) + (0,) * 7))
        self.assertFalse(imbalance_trigger((2**62, 1) + (0,) * 6))
        with self.assertRaises(ValueError):
            imbalance_trigger((1.5, 0))

    def test_v3_replay_uses_the_live_census_and_redistributes_by_id(self):
        self.assertEqual(replay_quotas({3: 299, 2: 100, 1: 100, 0: 1}, [3]), {0: 1, 1: 5, 2: 4})
        self.assertEqual(replay_quotas({8: 98, 7: 0, 4: 1}, [8]), {4: 1})
        self.assertEqual(replay_quotas({0: 50, 1: 0}, [0]), {})
        self.assertEqual(replay_quotas({4: 9}, [], 1, 3), {4: 3})
        with self.assertRaises(ValueError):
            replay_quotas({4: 9}, [], 1, 0)
