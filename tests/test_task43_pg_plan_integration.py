"""Opt-in plan-gate integration against an explicitly supplied disposable database."""
import os
import unittest

from native.dli.experiments.task43_plan_gate import require_plan

DSN = os.environ.get("TASK43_TEST_DSN")


@unittest.skipUnless(DSN, "TASK43_TEST_DSN must point to a disposable database")
class RealPlanTest(unittest.TestCase):
    def test_exact_and_index_plans(self):
        import psycopg
        with psycopg.connect(DSN) as db:
            # Transaction rollback drops the temporary fixture even after failure.
            with db.transaction(force_rollback=True):
                db.execute("CREATE TEMP TABLE task43_fixture(id integer NOT NULL)")
                db.execute("INSERT INTO task43_fixture SELECT generate_series(1,1000)")
                db.execute("CREATE INDEX task43_fixture_idx ON task43_fixture(id)")
                db.execute("ANALYZE task43_fixture")
                db.execute("SET LOCAL enable_seqscan=on")
                db.execute("SET LOCAL enable_indexscan=off")
                db.execute("SET LOCAL enable_bitmapscan=off")
                exact = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) SELECT * FROM task43_fixture WHERE id=2").fetchone()[0]
                self.assertEqual(require_plan(exact, relation="task43_fixture")["mode"], "exact")
                db.execute("SET LOCAL enable_seqscan=off")
                db.execute("SET LOCAL enable_indexscan=on")
                ann = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) SELECT * FROM task43_fixture WHERE id=2").fetchone()[0]
                self.assertEqual(require_plan(ann, index_name="task43_fixture_idx")["mode"], "ann")


if __name__ == "__main__":
    unittest.main()
