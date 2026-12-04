"""Opt-in update replay on two fresh disposable PostgreSQL instances."""
import os
import unittest
import numpy as np

from native.dli.experiments.task43_batch_apply import BatchApply
from native.dli.experiments.task43_plan_replay import PlanReplay
from tests.test_task43_plan_replay import FakePlan

DSNS = (os.environ.get("TASK43_TEST_DSN_1"), os.environ.get("TASK43_TEST_DSN_2"))


@unittest.skipUnless(all(DSNS), "two fresh disposable PostgreSQL instances required")
class BatchApplyIntegrationTests(unittest.TestCase):
    def test_updates_and_quiescent_membership(self):
        import psycopg
        connections = [psycopg.connect(dsn, autocommit=True) for dsn in DSNS]
        self.addCleanup(lambda: [db.close() for db in connections])
        for db in connections:
            db.execute("CREATE EXTENSION vector")
            db.execute("""CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(3) NOT NULL,
                          payload_r int NOT NULL, payload_rc int NOT NULL)""")
            db.execute("CREATE INDEX h ON live USING hnsw(embedding halfvec_cosine_ops)")
        vectors = np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9]], dtype="<f2")
        r, rc = np.array([4, 9, 12], dtype="<u2"), np.array([6, 8, 11], dtype="<u2")
        run = BatchApply(PlanReplay(FakePlan(), 2), connections, vectors, r, rc, "hnsw")
        self.assertEqual(run.advance()["live_count"], 2)
        self.assertEqual(run.advance()["live_count"], 2)
        combined = []
        for db in connections:
            combined.extend(db.execute("SELECT id,payload_r,payload_rc FROM live").fetchall())
        self.assertEqual(sorted(combined), [(2, 9, 8), (3, 12, 11)])


if __name__ == "__main__":
    unittest.main()
