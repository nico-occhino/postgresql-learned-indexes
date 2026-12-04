"""Opt-in HNSW counter maintenance isolation on a disposable research database."""
import os
import re
import unittest

from native.dli.experiments.task43_plan_gate import require_plan

DSN = os.environ.get("TASK43_TEST_DSN")
TRACE = re.compile(r"^HNSW query distance calls=(\d+)$")


@unittest.skipUnless(DSN, "TASK43_TEST_DSN must target a fresh disposable research database")
class HnswCounterLifecycleTest(unittest.TestCase):
    def test_write_vacuum_reindex_and_rollback_do_not_emit_scan_counts(self):
        import psycopg
        with psycopg.connect(DSN, autocommit=True) as db:
            db.execute("CREATE EXTENSION vector")
            db.execute("CREATE TABLE t(id int PRIMARY KEY, v halfvec(3) NOT NULL)")
            db.execute("""INSERT INTO t SELECT i,
                       ARRAY[1.0, i::float8/2000.0, (i%37)::float8/37.0]::halfvec
                       FROM generate_series(1,500) i""")
            db.execute("SET hnsw.trace_scored=on")
            notices = []

            def capture(diag):
                m = TRACE.fullmatch(diag.message_primary or "")
                if m:
                    notices.append(int(m.group(1)))
            db.add_notice_handler(capture)
            db.execute("CREATE INDEX h ON t USING hnsw(v halfvec_cosine_ops)")
            self.assertEqual(notices, [])
            db.execute("INSERT INTO t VALUES (501, '[1,0.2,0.3]'::halfvec)")
            db.execute("DELETE FROM t WHERE id=2")
            db.execute("VACUUM t")
            db.execute("REINDEX INDEX h")
            self.assertEqual(notices, [])
            with db.transaction(force_rollback=True):
                db.execute("INSERT INTO t VALUES (999, '[1,0.2,0.4]'::halfvec)")
            self.assertEqual(db.execute("SELECT count(*) FROM t WHERE id=999").fetchone()[0], 0)
            self.assertEqual(notices, [])
            db.execute("SET enable_seqscan=off")
            db.execute("SET hnsw.ef_search=100")
            query = "SELECT id FROM t ORDER BY v <=> '[1,0.2,0.1]'::halfvec LIMIT 30"
            plan = db.execute("EXPLAIN (ANALYZE,FORMAT JSON) " + query).fetchone()[0]
            self.assertEqual(require_plan(plan, index_name="h")["mode"], "ann")
            notices.clear()
            first = db.execute(query).fetchall()
            self.assertEqual(len(notices), 1)
            self.assertGreater(notices[0], 0)
            db.execute("SET hnsw.trace_scored=off")
            notices.clear()
            second = db.execute(query).fetchall()
            self.assertEqual(notices, [])
            self.assertEqual(first, second)
            db.remove_notice_handler(capture)


if __name__ == "__main__":
    unittest.main()
