import unittest
from native.dli.experiments.task43_shard_query import _query_sql, _rerank_sql


class FilteredQueryTests(unittest.TestCase):
    def test_allowed_predicates_are_parameterized(self):
        for key, name in (("r", "payload_r"), ("rc", "payload_rc")):
            sql = _query_sql((key, 100))
            self.assertIn("WHERE " + name + " < %s", sql)
            self.assertEqual(sql.count("%s"), 3)

    def test_rerank_is_explicit_materialized_and_parameterized(self):
        sql = _rerank_sql(("r", 100))
        self.assertIn("WHERE payload_r < %s", sql)
        self.assertEqual(sql.count("%s"), 4)
        self.assertEqual(sql.count("AS MATERIALIZED"), 2)
        self.assertIn("ORDER BY distance,id LIMIT 30", sql)

    def test_reject_unsafe_predicates(self):
        for value in (("r;drop", 10), ("r", -1), ("r", 10001), ("rc", True)):
            with self.assertRaises(ValueError):
                _query_sql(value)


if __name__ == "__main__":
    unittest.main()
