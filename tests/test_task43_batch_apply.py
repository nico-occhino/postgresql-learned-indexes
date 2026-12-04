import unittest
from contextlib import nullcontext
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np

from native.dli.experiments.task43_batch_apply import BatchApply
from native.dli.experiments.task43_plan_replay import PlanReplay
from tests.test_task43_plan_replay import FakePlan


class BatchApplyTests(unittest.TestCase):
    def test_partial_shard_failure_poisons_controller(self):
        class FakeConnection:
            autocommit = True
            info = SimpleNamespace(transaction_status=SimpleNamespace(name="IDLE"))
            def transaction(self):
                return nullcontext()
        connections = [FakeConnection(), FakeConnection()]
        v = np.ones((3, 3), dtype="<f2")
        payload = np.zeros(3, dtype="<u2")
        runner = BatchApply(PlanReplay(FakePlan(), 2), connections, v, payload, payload, "hnsw")
        calls = []
        def copy(db, ids, *_args):
            calls.append((db, ids))
            if db is connections[1]:
                raise RuntimeError("simulated second-shard failure")
        with patch("native.dli.experiments.task43_batch_apply.copy_to_live", side_effect=copy):
            with self.assertRaises(RuntimeError):
                runner.advance()
            self.assertEqual(len(calls), 2)
            self.assertTrue(runner.poisoned)
            with self.assertRaises(RuntimeError):
                runner.advance()
            self.assertEqual(len(calls), 2)

    def test_requires_distinct_connections_and_rejects_dli(self):
        conn = SimpleNamespace(autocommit=True, info=SimpleNamespace(transaction_status=SimpleNamespace(name="IDLE")))
        v = np.ones((3, 3), dtype="<f2")
        payload = np.zeros(3, dtype="<u2")
        with self.assertRaises(ValueError):
            BatchApply(PlanReplay(FakePlan(), 2), [conn, conn], v, payload, payload, "hnsw")
        with self.assertRaises(ValueError):
            BatchApply(PlanReplay(FakePlan(), 1), [conn], v, payload, payload, "dli")


if __name__ == "__main__":
    unittest.main()
