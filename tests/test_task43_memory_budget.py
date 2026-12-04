import unittest
from native.dli.experiments.task43_memory_budget import MIB, budget_table, require_cgroup_limits


class BudgetTests(unittest.TestCase):
    def test_fraction_rounding(self):
        rows = budget_table(314380288, 1706389156, shared_buffers_bytes=256*MIB)
        self.assertEqual([x["budget_mib"] for x in rows], [1928, 1114, 707])
        self.assertEqual([x["fraction_denominator"] for x in rows], [1, 2, 4])

    def test_integer_boundary(self):
        rows = budget_table(256*MIB, 4*MIB+1, shared_buffers_bytes=256*MIB)
        self.assertEqual([x["budget_mib"] for x in rows], [261, 259, 258])

    def test_reject_unmeasured_or_understated_base(self):
        for base, footprint, buffers in ((0, 100, 1), (10, 0, 1), (10, 100, 11),
                                         (True, 100, 1), (10.0, 100, 1)):
            with self.assertRaises(ValueError):
                budget_table(base, footprint, shared_buffers_bytes=buffers)

    def test_v1_enforcement(self):
        self.assertTrue(require_cgroup_limits(100, 100, 100))
        for values in ((100, 101, 100), (100, 100, 101), (100, None, 100)):
            with self.assertRaises(ValueError):
                require_cgroup_limits(*values)


if __name__ == "__main__":
    unittest.main()
