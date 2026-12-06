import unittest

from native.dli.experiments.task43_pg_gold import EPS, pg_g1, shared_g1_agrees


class PgGoldTests(unittest.TestCase):
    def test_epsilon_is_the_plan_tolerance(self):
        self.assertEqual(EPS, 768 * 2.0 ** -24)
        self.assertEqual(EPS, 4.57763671875e-05)

    def test_shared_agreement_is_membership_of_the_whole_gold(self):
        self.assertTrue(shared_g1_agrees([1, 2, 3], [1, 2, 3, 9], 3))
        self.assertFalse(shared_g1_agrees([1, 2, 7], [1, 2, 3, 9], 3))
        self.assertTrue(shared_g1_agrees([], [], 0))

    def test_invalid_arguments_rejected_before_any_query(self):
        for field, threshold, k in (("x", 10, 30), ("r", 10.0, 30), ("r", 10, 31), ("r", 10, -1)):
            with self.assertRaises(ValueError):
                pg_g1(None, field, threshold, "[1]", k)


if __name__ == "__main__":
    unittest.main()
