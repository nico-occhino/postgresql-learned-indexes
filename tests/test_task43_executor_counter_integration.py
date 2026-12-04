"""Opt-in test for research-only executor distance accounting."""
import os
import math
import re
import unittest

from native.dli.experiments.task43_plan_gate import require_plan

DSN = os.environ.get("TASK43_TEST_DSN")
HNSW = re.compile(r"^HNSW query distance calls=(\d+)$")


@unittest.skipUnless(DSN, "TASK43_TEST_DSN must target a fresh disposable research database")
class ExecutorCounterTest(unittest.TestCase):
    def test_exact_and_hnsw_projection_counts(self):
        import psycopg
        with psycopg.connect(DSN, autocommit=True) as db:
            db.execute("CREATE EXTENSION vector")
            for sql in (
                """CREATE FUNCTION task43_reset() RETURNS void
                   AS '$libdir/task43_counter','task43_counter_reset' LANGUAGE C VOLATILE PARALLEL UNSAFE""",
                """CREATE FUNCTION task43_read() RETURNS bigint
                   AS '$libdir/task43_counter','task43_counter_read' LANGUAGE C VOLATILE PARALLEL UNSAFE""",
                """CREATE FUNCTION task43_distance(halfvec,halfvec,regprocedure) RETURNS float8
                   AS '$libdir/task43_counter','task43_counted_distance' LANGUAGE C VOLATILE STRICT PARALLEL UNSAFE""",
            ):
                db.execute(sql)
            db.execute("CREATE TABLE t(id int PRIMARY KEY, v halfvec(3) NOT NULL)")
            db.execute("""INSERT INTO t SELECT i,
                        ARRAY[1.0, i::float8/2000.0, (i%37)::float8/37.0]::halfvec
                        FROM generate_series(1,1000) i""")
            db.execute("CREATE INDEX t_hnsw ON t USING hnsw(v halfvec_cosine_ops)")
            db.execute("ANALYZE t")
            func = "'cosine_distance(halfvec,halfvec)'::regprocedure"
            q = "'[1,0.2,0.1]'::halfvec"
            notices = []

            def capture(diag):
                m = HNSW.fullmatch(diag.message_primary or "")
                if m:
                    notices.append(int(m.group(1)))
            db.add_notice_handler(capture)
            with db.transaction():
                db.execute("SET LOCAL enable_seqscan=off")
                db.execute("SET LOCAL hnsw.trace_scored=on")
                plan = db.execute(f"""EXPLAIN (ANALYZE, FORMAT JSON)
                                   SELECT id, task43_distance(v,{q},{func})
                                   FROM t ORDER BY v <=> {q} LIMIT 30""").fetchone()[0]
                require_plan(plan, index_name="t_hnsw")
                db.execute("SELECT task43_reset()")
                notices.clear()
                rows = db.execute(f"""SELECT id, task43_distance(v,{q},{func})
                                   FROM t ORDER BY v <=> {q} LIMIT 30""").fetchall()
                projected = db.execute("SELECT task43_read()").fetchone()[0]
                self.assertEqual(len(rows), 30)
                self.assertEqual(projected, 30)
                self.assertEqual(len(notices), 1)
                self.assertGreater(notices[0], 0)
                for point_id, distance in rows:
                    direct = db.execute(f"SELECT cosine_distance(v,{q}) FROM t WHERE id=%s", (point_id,)).fetchone()[0]
                    self.assertTrue(math.isclose(distance, direct, rel_tol=0, abs_tol=0))
            with db.transaction():
                db.execute("SET LOCAL enable_indexscan=off")
                db.execute("SET LOCAL enable_bitmapscan=off")
                db.execute("SET LOCAL enable_seqscan=on")
                plan = db.execute(f"""EXPLAIN (ANALYZE, FORMAT JSON)
                                   SELECT id, task43_distance(v,{q},{func}) AS distance
                                   FROM t ORDER BY distance, id LIMIT 30""").fetchone()[0]
                require_plan(plan, relation="t")
                db.execute("SELECT task43_reset()")
                rows = db.execute(f"""SELECT id, task43_distance(v,{q},{func}) AS distance
                                   FROM t ORDER BY distance, id LIMIT 30""").fetchall()
                exact_count = db.execute("SELECT task43_read()").fetchone()[0]
                self.assertEqual(len(rows), 30)
                self.assertEqual(exact_count, 1000)
            # Counter state belongs to this backend, not to the database.
            with psycopg.connect(DSN, autocommit=True) as peer:
                self.assertEqual(peer.execute("SELECT task43_read()").fetchone()[0], 0)
            # Reject an incompatible procedure rather than dispatching it
            # with an unsafe binary calling convention.
            with self.assertRaises(psycopg.errors.InvalidParameterValue):
                db.execute(f"SELECT task43_distance({q},{q},'l2_norm(halfvec)'::regprocedure)")
            db.execute("CREATE ROLE task43_guest")
            db.execute("REVOKE EXECUTE ON FUNCTION cosine_distance(halfvec,halfvec) FROM PUBLIC")
            db.execute("SET ROLE task43_guest")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                db.execute(f"SELECT task43_distance({q},{q},{func})")
            db.execute("RESET ROLE")
            db.remove_notice_handler(capture)


if __name__ == "__main__":
    unittest.main()
