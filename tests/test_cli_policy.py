import math
import unittest

from native.cli.policy import (
    copy_output_rows,
    dedrift_selection,
    entropy_bits,
    entropy_trigger,
    growth_trigger,
    imbalance_trigger,
    initial_shape,
    split_shape,
)


class CliPolicyTest(unittest.TestCase):
    def test_build_floors_after_division_and_caps_the_sample(self):
        self.assertEqual(initial_shape(30_000, 10_240), (5, 5_120))
        self.assertEqual(initial_shape(750, 1_000), (2, 200))
        self.assertEqual(initial_shape(20, 1_000), (2, 20))
        self.assertEqual(initial_shape(100_000, 1_000), (200, 20_000))
        with self.assertRaises(ValueError):
            initial_shape(0, 10)

    def test_split_rounds_up_and_caps_the_sample(self):
        self.assertEqual(split_shape(1_001, 500), (3, 300))
        self.assertEqual(split_shape(21, 10), (3, 21))
        with self.assertRaises(ValueError):
            split_shape(500, 500)

    def test_classifier_remap_copies_bias_and_preserves_survivors(self):
        original = ((1.0, 2.0), (3.0, 4.0), (5.0, 6.0))
        bias = (0.1, 0.2, -0.0)
        weights, mapped_bias = copy_output_rows(original, bias, (2, 0, 0))
        self.assertEqual(weights, (original[2], original[0], original[0]))
        self.assertEqual(mapped_bias, (bias[2], bias[0], bias[0]))
        self.assertEqual(math.copysign(1, mapped_bias[0]), -1)
        self.assertEqual(copy_output_rows(original, bias, (1,)), ((original[1],), (bias[1],)))
        with self.assertRaises(ValueError):
            copy_output_rows(original, bias, (3,))

    def test_dedrift_uses_vector_cardinality_ties_and_nonempty_median(self):
        self.assertEqual(dedrift_selection({5: 0, 4: 0}, 10), ())
        # k=2, median=10, selected mass=20. No smallest bucket is added.
        self.assertEqual(dedrift_selection({4: 10, 2: 10, 1: 10, 9: 0}, 20), (1, 2))
        # k=3, median=8, largest mass=34, target=5. Add IDs 2 and 7,
        # which tie at size 6, without selecting the empty bucket.
        self.assertEqual(dedrift_selection({5: 18, 4: 8, 1: 8, 7: 6, 2: 6, 9: 0}, 12),
                         (1, 2, 4, 5, 7))
        # Conventional even median = (10+12)/2=11. The lower median
        # used by the reference code would yield target=4 instead of 3.
        self.assertEqual(dedrift_selection({0: 5, 1: 10, 2: 12, 3: 19}, 15), (0, 2, 3))

    def test_entropy_is_stable_and_in_bits(self):
        self.assertAlmostEqual(entropy_bits((0, 0, 0, 0)), 2.0)
        expected = -(0.75 * math.log2(0.75) + 0.25 * math.log2(0.25))
        self.assertAlmostEqual(entropy_bits((math.log(3) + 800, 800)), expected)
        self.assertEqual(entropy_bits((1e308, -1e308)), 0.0)
        with self.assertRaises(ValueError):
            entropy_bits((0, math.nan))

    def test_trigger_boundaries_and_empty_allocated_buckets(self):
        boundary = 1.0 + 0.3
        self.assertFalse(entropy_trigger(None, 1.0))
        self.assertFalse(entropy_trigger(boundary, 1.0))
        self.assertTrue(entropy_trigger(math.nextafter(boundary, math.inf), 1.0))
        self.assertFalse(growth_trigger(120, 12))
        self.assertTrue(growth_trigger(121, 12))
        self.assertFalse(imbalance_trigger((0, 0, 0)))
        self.assertFalse(imbalance_trigger((2**62,) + (0,) * 6))
        self.assertTrue(imbalance_trigger((2**62,) + (0,) * 7))
        self.assertFalse(imbalance_trigger((2**62, 1) + (0,) * 6))
        with self.assertRaises(ValueError):
            imbalance_trigger((1.5, 0))
