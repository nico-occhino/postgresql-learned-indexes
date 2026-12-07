import unittest
import a14_3_independent as M


class Schedule(unittest.TestCase):
    def test_family(self):
        rows = M.schedule()
        self.assertEqual(len(rows), 16)
        self.assertEqual(len(set(rows)), 16)
        self.assertEqual(sum(1 for x, y, m in rows if y[0] == "HNSW" and m == "latency"), 4)
        self.assertTrue(all(x[1] in (2, 4) for x, _, _ in rows))
        self.assertTrue(hasattr(M.D, "compare") and hasattr(M.D, "load_arm"))


if __name__ == "__main__":
    unittest.main()
