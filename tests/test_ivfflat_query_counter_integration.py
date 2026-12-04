"""Opt-in IVFFlat counter test against counted distance support calls."""
import os
import re
import unittest

from native.dli.experiments.task43_plan_gate import require_plan

DSN = os.environ.get("TASK43_TEST_DSN")
TRACE = re.compile(r"^IVFFlat candidate distance calls=(\d+)$")


@unittest.skipUnless(DSN, "TASK43_TEST_DSN must target a fresh disposable research build")
class IvfCounterTest(unittest.TestCase):
    def test_candidate_count_excludes_centroid_routing(self):
        import psycopg
        with psycopg.connect(DSN, autocommit=True) as db:
            db.execute("CREATE EXTENSION vector")
            db.execute("CREATE SEQUENCE call_counter")
            # Deliberately counted support function only for this disposable fixture.
            db.execute("""CREATE FUNCTION counted_distance(halfvec, halfvec) RETURNS float8
                        LANGUAGE plpgsql IMMUTABLE STRICT AS $$
                        BEGIN PERFORM nextval('public.call_counter');
                        RETURN public.halfvec_negative_inner_product($1,$2); END $$""")
            db.execute("""CREATE OPERATOR CLASS counted_cosine FOR TYPE halfvec USING ivfflat AS
                        OPERATOR 1 <=> (halfvec,halfvec) FOR ORDER BY float_ops,
                        FUNCTION 1 counted_distance(halfvec,halfvec),
                        FUNCTION 2 l2_norm(halfvec),
                        FUNCTION 3 halfvec_spherical_distance(halfvec,halfvec),
                        FUNCTION 4 l2_norm(halfvec),
                        FUNCTION 5 ivfflat_halfvec_support(internal)""")
            db.execute("CREATE TABLE counter_rows(id int PRIMARY KEY, v halfvec(3) NOT NULL)")
            db.execute("""INSERT INTO counter_rows SELECT i,
                        ARRAY[1.0, i::float8/2000.0, (i%37)::float8/37.0]::halfvec
                        FROM generate_series(1,1000) i""")
            db.execute("CREATE INDEX counter_idx ON counter_rows USING ivfflat(v counted_cosine) WITH (lists=1)")
            db.execute("ANALYZE counter_rows")
            notices = []
            def capture(diag):
                match = TRACE.fullmatch(diag.message_primary or "")
                if match:
                    notices.append(int(match.group(1)))
            db.add_notice_handler(capture)
            results = []
            for enabled in (False, True, True):
                with db.transaction():
                    db.execute("SET LOCAL enable_seqscan=off")
                    db.execute("SET LOCAL ivfflat.probes=1")
                    db.execute("SET LOCAL ivfflat.trace_scored=" + ("on" if enabled else "off"))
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
                        self.assertEqual(notices, [1000])
                        # One centroid plus one call for each posting.
                        self.assertEqual(counted, notices[0] + 1)
                    else:
                        self.assertEqual(notices, [])
                    results.append(rows)
            self.assertEqual(results[0], results[1])
            self.assertEqual(results[1], results[2])
            # Ten list-centroid distance calls are routing, not posting scores.
            # The selective query forces iterative list expansion.
            db.execute("DROP INDEX counter_idx")
            db.execute("CREATE INDEX counter_idx ON counter_rows USING ivfflat(v counted_cosine) WITH (lists=10)")
            with db.transaction():
                db.execute("SET LOCAL enable_seqscan=off")
                db.execute("SET LOCAL ivfflat.probes=1")
                db.execute("SET LOCAL ivfflat.max_probes=10")
                db.execute("SET LOCAL ivfflat.iterative_scan=relaxed_order")
                db.execute("SET LOCAL ivfflat.trace_scored=on")
                db.execute("SELECT setval('call_counter',1,false)")
                notices.clear()
                rows = db.execute("""SELECT id FROM counter_rows WHERE id % 3 = 0
                                   ORDER BY v <=> '[1,0.2,0.1]'::halfvec LIMIT 30""").fetchall()
                counted = db.execute("SELECT last_value FROM call_counter").fetchone()[0]
                self.assertEqual(len(rows), 30)
                self.assertEqual(len(notices), 1)
                self.assertGreater(notices[0], 0)
                self.assertEqual(counted, notices[0] + 10)
            db.remove_notice_handler(capture)


if __name__ == "__main__":
    unittest.main()
