import unittest
from a12_independent import at_50k, reaches_c1


class FixedWorkTests(unittest.TestCase):
    def test_c1_exact_boundary(self):
        self.assertTrue(reaches_c1(27000, 30, 1000))
        self.assertFalse(reaches_c1(26999, 30, 1000))

    def test_interpolation(self):
        x = at_50k([{'work': 40000, 'g1': .7}, {'work': 60000, 'g1': .9}])
        self.assertEqual(x['kind'], 'interpolated')
        self.assertAlmostEqual(x['recall'], .8)

    def test_exact(self):
        self.assertEqual(at_50k([{'work': 50000, 'g1': .9}])['kind'], 'exact')

    def test_below(self):
        x = at_50k([{'work': 100, 'g1': .7}, {'work': 200, 'g1': .8}])
        self.assertEqual((x['kind'], x['recall']), ('<= 50K', .8))

    def test_not_reachable(self):
        x = at_50k([{'work': 50001, 'g1': .9}])
        self.assertEqual((x['kind'], x['recall']), ('not reachable', None))


if __name__ == '__main__':
    unittest.main()
