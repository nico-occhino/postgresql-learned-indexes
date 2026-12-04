"""Opt-in accounted query tests against a fresh research PostgreSQL instance."""
import os
import unittest

from native.dli.experiments.task43_shard_query import audit_plan, prepare, request

DSN = os.environ.get("TASK43_TEST_DSN")


@unittest.skipUnless(DSN, "TASK43_TEST_DSN must target a fresh disposable research database")
class ShardQueryTest(unittest.TestCase):
    def test_scoped_accounting_and_plan(self):
        import psycopg
        with psycopg.connect(DSN, autocommit=True) as db:
            method = os.environ.get("TASK43_TEST_METHOD", "hnsw")
            self.assertIn(method, ("hnsw", "ivfflat", "dli"))
            db.execute("CREATE EXTENSION vector")
            if method == "dli":
                db.execute("CREATE EXTENSION lmi")
                db.execute("CREATE EXTENSION dli")
            db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(3) NOT NULL)")
            db.execute("""INSERT INTO live SELECT i,
                        ARRAY[1.0, i::float8/2000.0, (i%37)::float8/37.0]::halfvec
                        FROM generate_series(1,1000) i""")
            create = {
                "hnsw": "CREATE INDEX t_idx ON live USING hnsw(embedding halfvec_cosine_ops)",
                "ivfflat": "CREATE INDEX t_idx ON live USING ivfflat(embedding halfvec_cosine_ops) WITH (lists=1)",
                "dli": """CREATE INDEX t_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                          WITH (temporal=true)""",
            }
            db.execute(create[method])
            db.execute("ANALYZE live")
            prepare(db)
            q = "[1,0.2,0.1]"
            budget = {"hnsw": 80, "ivfflat": 1, "dli": 1000}[method]
            self.assertEqual(audit_plan(db, method, budget, "t_idx", q)["mode"], "ann")
            first = request(db, 0, method, budget, q)
            second = request(db, 0, method, budget, q)
            self.assertEqual(first.reply.rows, second.reply.rows)
            self.assertEqual(first.executor_scored, 30)
            self.assertEqual(first.reply.scored, first.index_scored + 30)
            self.assertEqual(db.execute("SHOW " + {"hnsw": "hnsw.trace_scored", "ivfflat": "ivfflat.trace_scored", "dli": "dli.trace"}[method]).fetchone()[0], "off")
            self.assertGreater(first.reply.server_ns, 0)
            self.assertGreater(first.client_elapsed_ns, 0)
        with psycopg.connect(DSN) as not_autocommit:
            with self.assertRaises(ValueError):
                prepare(not_autocommit)


if __name__ == "__main__":
    unittest.main()
