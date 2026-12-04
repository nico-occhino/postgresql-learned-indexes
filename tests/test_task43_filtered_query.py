import unittest
from native.dli.experiments.task43_shard_query import _query_sql


class FilteredQueryTests(unittest.TestCase):
    def test_allowed_predicates_are_parameterized(self):
        for key, name in (("r", "payload_r"), ("rc", "payload_rc")):
            sql = _query_sql((key, 100))
            self.assertIn("WHERE " + name + " < %s", sql)
            self.assertEqual(sql.count("%s"), 3)

    def test_reject_unsafe_predicates(self):
        for value in (("r;drop", 10), ("r", -1), ("r", 10001), ("rc", True)):
            with self.assertRaises(ValueError):
                _query_sql(value)


if __name__ == "__main__":
    unittest.main()
