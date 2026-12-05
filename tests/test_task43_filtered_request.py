"""Pre-runtime contract checks; the SQL integration case needs a fresh server."""
import os
import unittest

from native.dli.experiments.task43_filtered_request import (
    CAP_CTE, FUNCTION, _predicate, audit_cap_plan, audit_raw_coverage,
    prepare_cap, request_cap,
)


class CandidateContract(unittest.TestCase):
    def test_raw_candidate_cte_has_no_payload_filter(self):
        candidate = CAP_CTE.split("eligible AS MATERIALIZED", 1)[0]
        self.assertIn("ORDER BY embedding <=>", candidate)
        self.assertIn("LIMIT %s", candidate)
        self.assertNotIn(" WHERE ", candidate.upper())
        self.assertIn("FROM candidates WHERE", CAP_CTE)
        self.assertIn("ORDER BY distance, id LIMIT 30", CAP_CTE)
        pg_candidate = FUNCTION.split("eligible AS MATERIALIZED", 1)[0]
        self.assertNotIn(" WHERE ", pg_candidate.upper())

    def test_rejects_invalid_filter_request_before_sql(self):
        for field, threshold, cap in (("unsafe", 10, 1000), ("r", -1, 1000),
                                      ("rc", 10001, 1000), ("r", 10, 0),
                                      ("r", 10, 1.5)):
            with self.assertRaises(ValueError):
                _predicate(field, threshold, cap)
        _predicate("r", 1000, 1200)
        _predicate("rc", 2, 12000)


@unittest.skipUnless(os.environ.get("TASK43_TEST_DSN"),
                     "requires a fresh disposable PostgreSQL research runtime")
class NativeCandidatePath(unittest.TestCase):
    def test_hnsw_cap_is_exact_on_small_fixture(self):
        import psycopg
        with psycopg.connect(os.environ["TASK43_TEST_DSN"], autocommit=True) as db:
            db.execute("CREATE EXTENSION vector")
            db.execute("CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(3) NOT NULL,payload_r int NOT NULL,payload_rc int NOT NULL)")
            db.execute("""INSERT INTO live SELECT i,
                ARRAY[1.0, i::float8/2000.0, (i%37)::float8/37.0]::halfvec,
                (i*37)%10000,(i*13)%100 FROM generate_series(1,1000) i""")
            db.execute("CREATE INDEX t_idx ON live USING hnsw(embedding halfvec_cosine_ops)")
            db.execute("ANALYZE live")
            prepare_cap(db)
            q = "[1,0.2,0.1]"
            with db.transaction():
                db.execute("SET LOCAL enable_indexscan=off")
                db.execute("SET LOCAL enable_bitmapscan=off")
                gold = db.execute("""SELECT id,embedding <=> %s::halfvec AS distance FROM live
                    WHERE payload_r < 5000 ORDER BY distance,id LIMIT 30""", (q,)).fetchall()
            self.assertEqual(audit_cap_plan(db, "hnsw", 1000, "t_idx", q, "r", 5000, 1000)["mode"], "ann")
            observed = request_cap(db, 0, "hnsw", 1000, q, "r", 5000, 1000)
            self.assertEqual(observed.reply.rows, tuple(gold))
            self.assertEqual(observed.raw_candidates, 1000)
            self.assertEqual(observed.rerank_scored, observed.qualifying_candidates)
            self.assertEqual(observed.reply.scored, observed.index_scored + observed.rerank_scored)
            coverage = audit_raw_coverage(db, "hnsw", 1000, "t_idx", q, "r", 5000,
                                          1000, [point_id for point_id, _ in gold])
            self.assertTrue(coverage["pass"])
            self.assertEqual(coverage["raw_count"], 1000)


if __name__ == "__main__":
    unittest.main()
