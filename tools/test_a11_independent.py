"""Known answers for A11's exact-audit exclusion and work interpolation."""
import unittest

from a11_independent import select_and_interpolate


class SelectionTests(unittest.TestCase):
    def test_exact_audit_is_not_a_search_knob(self):
        knob, work = select_and_interpolate([
            (0, 30000, 30000.0),
            (30, 27000, 0.0),
            (45, 28500, 0.0),
        ])
        self.assertEqual((knob, work), (30, 0.0))

    def test_first_crossing_interpolates_batch_mean_work(self):
        knob, work = select_and_interpolate([
            (10, 24000, 1000.0),
            (20, 28000, 3000.0),
        ])
        self.assertEqual(knob, 20)
        self.assertEqual(work, 2500.0)

    def test_integer_boundary_is_attained(self):
        knob, work = select_and_interpolate([
            (10, 26999, 1000.0),
            (20, 27000, 2000.0),
        ])
        self.assertEqual((knob, work), (20, 2000.0))


if __name__ == '__main__':
    unittest.main()
