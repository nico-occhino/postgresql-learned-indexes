import unittest
from a14_1_independent import at_50k, c1


def pts(*pairs):
    return [{"work": w, "g1": g} for w, g in pairs]


class A12Rules(unittest.TestCase):
    def test_50k_cases(self):
        self.assertEqual(at_50k(pts((60000, .9), (90000, .95)))["kind"], "not reachable")
        r = at_50k(pts((10000, .5), (40000, .8), (60000, .9)))
        self.assertEqual(r["kind"], "interpolated")
        self.assertAlmostEqual(r["recall"], .85)
        self.assertEqual(at_50k(pts((10000, .5), (50000, .8)))["recall"], .8)
        r = at_50k(pts((10000, .5), (30000, .7)))
        self.assertEqual((r["kind"], r["recall"], r["max_work"]), ("<= 50K", .7, 30000))
        r = at_50k(pts((60000, .5), (40000, .6), (70000, .9)))  # first upward bracket in knob order: 40K -> 70K
        self.assertEqual(r["kind"], "interpolated")
        self.assertAlmostEqual(r["recall"], .6 + (10000 / 30000) * .3)
        with self.assertRaises(ValueError):  # mixed, no upward bracket
            at_50k(pts((60000, .5), (40000, .6)))

    def test_c1_exact_boundary(self):
        self.assertTrue(c1(27000, 1000))
        self.assertFalse(c1(26999, 1000))


if __name__ == "__main__":
    unittest.main()
