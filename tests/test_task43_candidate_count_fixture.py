import contextlib
import unittest

from native.dli.experiments.task43_candidate_count_fixture import count_fixture


class Cursor:
    def __init__(self, value=None, rows=None):
        self.value = value
        self.rows = rows

    def fetchone(self):
        return (self.value,)

    def fetchall(self):
        return self.rows


class FixtureDB:
    def __init__(self, index=True, live=1000, raw=80):
        self.index, self.live, self.raw = index, live, raw

    def transaction(self):
        return contextlib.nullcontext()

    def execute(self, query, params=None):
        if query == "SELECT count(*) FROM live":
            return Cursor(self.live)
        if query.startswith("EXPLAIN"):
            node = ({"Node Type": "Index Scan", "Index Name": "t_idx", "Actual Rows": self.raw}
                    if self.index else
                    {"Node Type": "Seq Scan", "Relation Name": "live", "Actual Rows": self.raw})
            return Cursor([{"Plan": {"Node Type": "Limit", "Actual Rows": self.raw,
                                      "Plans": [node]}}])
        if query.startswith("SELECT id FROM live"):
            return Cursor(rows=[(i,) for i in range(1, self.raw + 1)])
        return Cursor()


class CandidateCountFixtureTests(unittest.TestCase):
    def test_records_actual_short_scan_not_nominal_limit(self):
        result = count_fixture(FixtureDB(), "hnsw", "t_idx", 80,
                               "[1,0.2,0.1]", "off")
        self.assertEqual([x["raw_candidates"] for x in result["observations"]],
                         [80, 80, 80])
        self.assertEqual([x["cap"] for x in result["observations"]],
                         [1000, 1000, 1000])
        self.assertTrue(all(x["short_of_cap"] for x in result["observations"]))

    def test_rejects_non_index_plan_and_non_fixture_size(self):
        with self.assertRaises(ValueError):
            count_fixture(FixtureDB(index=False), "hnsw", "t_idx", 80,
                          "[1,0.2,0.1]", "off")
        with self.assertRaises(ValueError):
            count_fixture(FixtureDB(live=100000), "hnsw", "t_idx", 80,
                          "[1,0.2,0.1]", "off")


if __name__ == "__main__":
    unittest.main()
