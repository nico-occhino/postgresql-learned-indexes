"""Opt-in accounted fan-out smoke on two fresh local PostgreSQL instances."""
import os
import unittest

from native.dli.experiments.distributed_coordinator import shard_for
from native.dli.experiments.task43_coordinator import coordinate
from native.dli.experiments.task43_plan_gate import require_plan
from native.dli.experiments.task43_shard_query import audit_plan, prepare, request

DSNS = (os.environ.get("TASK43_TEST_DSN_1"), os.environ.get("TASK43_TEST_DSN_2"))
Q = "[1,0.2,0.1]"
EXACT = """SELECT id, embedding <=> %s::halfvec AS distance
           FROM live ORDER BY embedding <=> %s::halfvec LIMIT 30"""


@unittest.skipUnless(all(DSNS), "two fresh disposable research PostgreSQL instances required")
class TwoAccountedTest(unittest.TestCase):
    def test_accounted_fanout(self):
        import psycopg
        connections = [psycopg.connect(dsn, autocommit=True) for dsn in DSNS]
        self.addCleanup(lambda: [db.close() for db in connections])
        exact = []
        for shard, db in enumerate(connections):
            db.execute("CREATE EXTENSION vector")
            db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(3) NOT NULL, payload_r int NOT NULL)")
            for i in range(1, 401):
                if shard_for(i, 2) == shard:
                    db.execute("INSERT INTO live VALUES (%s, %s::halfvec, %s)",
                               (i, f"[1,{i / 1000.0},{(i % 31) / 31.0}]", (i * 37) % 10000))
            db.execute("CREATE INDEX shard_hnsw ON live USING hnsw(embedding halfvec_cosine_ops)")
            db.execute("ANALYZE live")
            prepare(db)
            self.assertEqual(audit_plan(db, "hnsw", 1000, "shard_hnsw", Q)["mode"], "ann")
            with db.transaction():
                db.execute("SET LOCAL enable_indexscan=off")
                db.execute("SET LOCAL enable_bitmapscan=off")
                plan = db.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + EXACT, (Q, Q)).fetchone()[0]
                require_plan(plan, relation="live")
                exact.extend(db.execute(EXACT, (Q, Q)).fetchall())
        expected = sorted(exact, key=lambda x: (x[1], x[0]))[:30]
        result = coordinate(connections, "hnsw", 1000, Q)
        self.assertEqual(result["rows"], expected)
        self.assertEqual(result["scored_total"], sum(result["shard_scored"]))
        self.assertTrue(all(x > 30 for x in result["shard_scored"]))
        self.assertTrue(all(x > 0 for x in result["shard_server_ns"]))
        self.assertEqual(result["executor_scored"], [30, 30])
        self.assertEqual(result["scored_total"], sum(result["index_scored"]) + 60)
        filtered_gold = []
        for db in connections:
            with db.transaction():
                db.execute("SET LOCAL enable_indexscan=off")
                db.execute("SET LOCAL enable_bitmapscan=off")
                filtered_gold.extend(db.execute(
                    "SELECT id, embedding <=> %s::halfvec AS distance FROM live "
                    "WHERE payload_r < %s ORDER BY distance, id LIMIT 30", (Q, 5000)).fetchall())
            self.assertEqual(audit_plan(db, "hnsw", 1000, "shard_hnsw", Q,
                                        ("r", 5000), rerank_limit=1000)["mode"], "ann")
        expected_filtered = sorted(filtered_gold, key=lambda x: (x[1], x[0]))[:30]
        reranked = coordinate(connections, "hnsw", 1000, Q, ("r", 5000), rerank_limit=1000)
        self.assertEqual(reranked["rows"], expected_filtered)
        self.assertEqual(reranked["scored_total"], sum(reranked["index_scored"]) + sum(reranked["executor_scored"]))
        self.assertTrue(all(x >= 30 for x in reranked["executor_scored"]))
        for db in connections:
            self.assertEqual(db.execute("SHOW hnsw.trace_scored").fetchone()[0], "off")
            self.assertEqual(db.execute("SHOW enable_seqscan").fetchone()[0], "on")


if __name__ == "__main__":
    unittest.main()
