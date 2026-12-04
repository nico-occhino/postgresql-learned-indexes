"""Opt-in disposable PostgreSQL test; uses a deliberately counted support function."""
import os
import re
import unittest

from native.dli.experiments.task43_plan_gate import require_plan

DSN = os.environ.get("TASK43_TEST_DSN")
NOTICE = re.compile(r"^HNSW query distance calls=(\d+)$")


@unittest.skipUnless(DSN, "TASK43_TEST_DSN must target the isolated research build")
class HnswCounterTest(unittest.TestCase):
    def test_scoped_counter_matches_counted_support_function(self):
        import psycopg
        with psycopg.connect(DSN, autocommit=True) as db:
            db.execute("CREATE EXTENSION vector")
            db.execute("CREATE SEQUENCE call_counter")
            # Deliberately VOLATILE behaviour inside a function declared IMMUTABLE
            # is for this disposable known-answer test only, never benchmark code.
            db.execute("""CREATE FUNCTION counted_distance(halfvec, halfvec) RETURNS float8
                        LANGUAGE plpgsql IMMUTABLE STRICT AS $$
                        BEGIN PERFORM nextval('public.call_counter');
                        RETURN public.halfvec_negative_inner_product($1,$2); END $$""")
            db.execute("""CREATE OPERATOR CLASS counted_cosine FOR TYPE halfvec USING hnsw AS
                        OPERATOR 1 <=> (halfvec,halfvec) FOR ORDER BY float_ops,
                        FUNCTION 1 counted_distance(halfvec,halfvec),
                        FUNCTION 2 l2_norm(halfvec),
                        FUNCTION 3 hnsw_halfvec_support(internal)""")
            db.execute("CREATE TABLE counter_rows(id int PRIMARY KEY, v halfvec(3) NOT NULL)")
            db.execute("""INSERT INTO counter_rows SELECT i,
                        ARRAY[1.0, i::float8/2000.0, (i%37)::float8/37.0]::halfvec
                        FROM generate_series(1,1000) i""")
            db.execute("CREATE INDEX counter_idx ON counter_rows USING hnsw(v counted_cosine)")
            db.execute("ANALYZE counter_rows")
            notices = []

            def capture(diag):
                match = NOTICE.fullmatch(diag.message_primary or "")
                if match:
                    notices.append(int(match.group(1)))

            db.add_notice_handler(capture)
            results = []
            for enabled in (False, True, True):
                with db.transaction():
                    db.execute("SET LOCAL enable_seqscan=off")
                    db.execute("SET LOCAL hnsw.ef_search=80")
                    db.execute("SET LOCAL hnsw.trace_scored=" + ("on" if enabled else "off"))
                    db.execute("SELECT setval('call_counter',1,false)")
                    plan = db.execute("""EXPLAIN (ANALYZE, FORMAT JSON)
                                      SELECT id FROM counter_rows
                                      ORDER BY v <=> '[1,0.2,0.1]'::halfvec LIMIT 30""").fetchone()[0]
                    self.assertEqual(require_plan(plan, index_name="counter_idx")["mode"], "ann")
                    db.execute("SELECT setval('call_counter',1,false)")
                    notices.clear()
                    rows = db.execute("""SELECT id FROM counter_rows
                                       ORDER BY v <=> '[1,0.2,0.1]'::halfvec LIMIT 30""").fetchall()
                    counted = db.execute("SELECT last_value FROM call_counter").fetchone()[0]
                    self.assertEqual(len(rows), 30)
                    if enabled:
                        self.assertEqual(len(notices), 1)
                        self.assertGreater(notices[0], 0)
                        self.assertEqual(notices[0], counted)
                    else:
                        self.assertEqual(notices, [])
                    results.append(rows)
            # Exercise iterative resumes under a selective SQL predicate.
            with db.transaction():
                db.execute("SET LOCAL enable_seqscan=off")
                db.execute("SET LOCAL hnsw.ef_search=20")
                db.execute("SET LOCAL hnsw.iterative_scan=strict_order")
                db.execute("SET LOCAL hnsw.trace_scored=on")
                db.execute("SELECT setval('call_counter',1,false)")
                notices.clear()
                rows = db.execute("""SELECT id FROM counter_rows WHERE id % 10 = 0
                                   ORDER BY v <=> '[1,0.2,0.1]'::halfvec LIMIT 30""").fetchall()
                counted = db.execute("SELECT last_value FROM call_counter").fetchone()[0]
                self.assertEqual(len(rows), 30)
                self.assertEqual(len(notices), 1)
                self.assertEqual(notices[0], counted)
                self.assertGreater(counted, 20)
            # A second backend does not inherit the first session's local switch.
            with psycopg.connect(DSN, autocommit=True) as peer:
                peer.execute("SELECT '[1,0,0]'::halfvec")
                self.assertIn(peer.execute("SHOW hnsw.trace_scored").fetchone()[0], ("off", b"off"))
            self.assertEqual(results[0], results[1])
            self.assertEqual(results[1], results[2])
            db.remove_notice_handler(capture)


if __name__ == "__main__":
    unittest.main()
