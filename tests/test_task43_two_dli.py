"""Opt-in buffer-only temporal DLI coordinator smoke on two fresh instances."""
import os
import re
import unittest

from native.dli.experiments.distributed_coordinator import ShardReply, fanout, shard_for
from native.dli.experiments.task43_plan_gate import require_plan

DSNS = (os.environ.get("TASK43_TEST_DSN_1"), os.environ.get("TASK43_TEST_DSN_2"))
TRACE = re.compile(r"posting_slots=(\d+) scored=(\d+) fallbacks=(\d+)")
QUERY = """SELECT id, v <=> '[1,0.2,0.1]'::halfvec AS distance
           FROM shard_rows ORDER BY v <=> '[1,0.2,0.1]'::halfvec LIMIT 30"""


@unittest.skipUnless(all(DSNS), "two fresh disposable research PostgreSQL instances required")
class TwoDliTest(unittest.TestCase):
    def test_buffer_only_fanout_matches_exact(self):
        import psycopg
        connections = [psycopg.connect(dsn, autocommit=True) for dsn in DSNS]
        self.addCleanup(lambda: [db.close() for db in connections])
        exact = []
        for shard, db in enumerate(connections):
            for name in ("vector", "lmi", "dli"):
                db.execute("CREATE EXTENSION " + name)
            db.execute("CREATE TABLE shard_rows(id int PRIMARY KEY, v halfvec(3) NOT NULL)")
            db.execute("""CREATE INDEX shard_dli ON shard_rows
                          USING dli(v dli_research.dli_halfvec_cosine_ops)
                          WITH (temporal=true)""")
            for i in range(1, 401):
                if shard_for(i, 2) == shard:
                    db.execute("INSERT INTO shard_rows VALUES (%s, %s::halfvec)",
                               (i, f"[1,{i / 1000.0},{(i % 31) / 31.0}]"))
            db.execute("ANALYZE shard_rows")
            with db.transaction():
                db.execute("SET LOCAL enable_indexscan=off")
                db.execute("SET LOCAL enable_bitmapscan=off")
                plan = db.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + QUERY).fetchone()[0]
                require_plan(plan, relation="shard_rows")
                exact.extend(db.execute(QUERY).fetchall())
        expected = sorted(exact, key=lambda x: (x[1], x[0]))[:30]

        def request(shard):
            db = connections[shard]
            notices = []
            def capture(diag):
                match = TRACE.search(diag.message_primary or "")
                if match:
                    notices.append(tuple(map(int, match.groups())))
            db.add_notice_handler(capture)
            try:
                with db.transaction():
                    db.execute("SET LOCAL enable_seqscan=off")
                    db.execute("SET LOCAL dli.temporal_budget=1000")
                    plan = db.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + QUERY).fetchone()[0]
                    require_plan(plan, index_name="shard_dli")
                    db.execute("SET LOCAL dli.trace=on")
                    rows = db.execute(QUERY).fetchall()
                if len(notices) != 1 or notices[0][1] <= 0 or notices[0][2] != 0:
                    raise ValueError(f"invalid DLI scan accounting: {notices}")
                # No server timing or executor work claim in this smoke.
                return ShardReply(shard, tuple(rows), notices[0][1], 0)
            finally:
                db.remove_notice_handler(capture)

        result = fanout([lambda: request(0), lambda: request(1)])
        self.assertEqual(result["rows"], expected)
        self.assertEqual(result["scored_total"], sum(result["shard_scored"]))
        self.assertTrue(all(x > 0 for x in result["shard_scored"]))


if __name__ == "__main__":
    unittest.main()
