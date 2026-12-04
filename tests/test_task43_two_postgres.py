"""Opt-in two-instance HNSW merge smoke; never a distributed benchmark."""
import os
import re
import unittest
from concurrent.futures import ThreadPoolExecutor

from native.dli.experiments.distributed_coordinator import ShardReply, fanout, shard_for
from native.dli.experiments.task43_plan_gate import require_plan

DSNS = (os.environ.get("TASK43_TEST_DSN_1"), os.environ.get("TASK43_TEST_DSN_2"))
TRACE = re.compile(r"^HNSW query distance calls=(\d+)$")
QUERY = """SELECT id, v <=> '[1,0.2,0.1]'::halfvec AS distance
           FROM shard_rows ORDER BY v <=> '[1,0.2,0.1]'::halfvec LIMIT 30"""


@unittest.skipUnless(all(DSNS), "two fresh disposable research PostgreSQL instances required")
class TwoPostgresTest(unittest.TestCase):
    def test_hnsw_fanout_matches_exact_fixture(self):
        import psycopg
        connections = [psycopg.connect(dsn, autocommit=True) for dsn in DSNS]
        self.addCleanup(lambda: [db.close() for db in connections])
        all_exact = []
        for shard, db in enumerate(connections):
            db.execute("CREATE EXTENSION vector")
            db.execute("CREATE TABLE shard_rows(id int PRIMARY KEY, v halfvec(3) NOT NULL)")
            # Distinct halfvec values and a shared query; the fixture avoids
            # relying on an ID ordering at an approximate index's cutoff.
            for i in range(1, 401):
                if shard_for(i, 2) == shard:
                    db.execute("INSERT INTO shard_rows VALUES (%s, %s::halfvec)",
                               (i, f"[1,{i / 1000.0},{(i % 31) / 31.0}]"))
            db.execute("CREATE INDEX shard_hnsw ON shard_rows USING hnsw(v halfvec_cosine_ops)")
            db.execute("ANALYZE shard_rows")
            with db.transaction():
                db.execute("SET LOCAL enable_indexscan=off")
                db.execute("SET LOCAL enable_bitmapscan=off")
                plan = db.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + QUERY).fetchone()[0]
                require_plan(plan, relation="shard_rows")
                all_exact.extend(db.execute(QUERY).fetchall())
        expected = sorted(all_exact, key=lambda x: (x[1], x[0]))[:30]

        def request(shard):
            db = connections[shard]
            notices = []
            def capture(diag):
                m = TRACE.fullmatch(diag.message_primary or "")
                if m:
                    notices.append(int(m.group(1)))
            db.add_notice_handler(capture)
            try:
                with db.transaction():
                    db.execute("SET LOCAL enable_seqscan=off")
                    db.execute("SET LOCAL hnsw.ef_search=1000")
                    # Plan inspection is a separate, uncounted request.
                    plan = db.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + QUERY).fetchone()[0]
                    require_plan(plan, index_name="shard_hnsw")
                    db.execute("SET LOCAL hnsw.trace_scored=on")
                    rows = db.execute(QUERY).fetchall()
                if len(notices) != 1 or notices[0] <= 0:
                    raise ValueError("missing scan-local HNSW count")
                # server_ns=0 is a fixture placeholder; this test does not
                # establish server timing or complete executor-side work.
                return ShardReply(shard, tuple(rows), notices[0], 0)
            finally:
                db.remove_notice_handler(capture)

        result = fanout([lambda: request(0), lambda: request(1)])
        self.assertEqual(result["rows"], expected)
        self.assertEqual(result["scored_total"], sum(result["shard_scored"]))
        self.assertTrue(all(x > 0 for x in result["shard_scored"]))


if __name__ == "__main__":
    unittest.main()
