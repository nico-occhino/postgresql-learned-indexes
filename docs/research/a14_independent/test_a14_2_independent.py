import unittest
from a14_2_independent import percentile


class Percentile(unittest.TestCase):
    def test_floor_convention(self):
        v = list(range(1000, 0, -1))  # 1..1000, unsorted
        self.assertEqual(percentile(v, 0.5), 501)  # s[500]
        self.assertEqual(percentile(v, 0.95), 951)  # s[950]
        self.assertEqual(percentile([7], 0.95), 7)


if __name__ == "__main__":
    unittest.main()
