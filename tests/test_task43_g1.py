import unittest
from native.dli.experiments.task43_g1 import recall_g1


class FilteredG1Tests(unittest.TestCase):
    def test_boundary_ties_and_underfill(self):
        ties = list(range(1, 35))
        self.assertEqual(recall_g1(list(range(5, 35)), ties, 30)["recall"], 1.0)
        self.assertEqual(recall_g1([1, 2, 100], ties, 30)["hits"], 2)

    def test_small_and_empty_populations(self):
        self.assertEqual(recall_g1([1, 2], [1, 2, 3], 3)["recall"], 2 / 3)
        self.assertIsNone(recall_g1([], [], 0)["recall"])

    def test_reject_invalid_ids_and_k(self):
        for returned, ties, k in [([1, 1], [1, 2], 2), ([0], [1], 1),
                                  ([1], [1, 1], 1), ([1], [], 0),
                                  ([1], [1], True), ([1, 2], [1, 2], 1),
                                  ([1], [1], 2)]:
            with self.assertRaises(ValueError):
                recall_g1(returned, ties, k)


if __name__ == "__main__":
    unittest.main()
