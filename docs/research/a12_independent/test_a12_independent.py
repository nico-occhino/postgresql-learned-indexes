import unittest
from a12_independent import at_50k, reaches_c1, translate


class FixedWorkTests(unittest.TestCase):
    def test_c1_exact_boundary(self):
        self.assertTrue(reaches_c1(27000, 30, 1000))
        self.assertFalse(reaches_c1(26999, 30, 1000))

    def test_translation_units_and_delete_rates(self):
        self.assertEqual(translate(.001, 10, 'W1'),
                         {'QPS_single_thread': 1000, 'IPS': 4500,
                          'DPS': None, 'deletes_per_batch': 0})
        self.assertEqual(translate(.001, 10, 'W2')['DPS'], 4500)
        self.assertEqual(translate(.001, 10, 'W4')['DPS'], 450)
        self.assertEqual(translate(.001, 10, 'W5')['DPS'], 2250)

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
