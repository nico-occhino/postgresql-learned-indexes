import hashlib
import struct
import unittest

from native.dli.experiments.task43_plan_replay import PlanReplay


def packed(ids):
    return b"".join(struct.pack("<I", i) for i in ids)


class FakePlan:
    def __init__(self):
        self.payload = {"batch_00/insert.u32": packed([1, 2]),
                        "batch_00/delete.u32": b"",
                        "batch_01/insert.u32": packed([3]),
                        "batch_01/delete.u32": packed([1])}
        self.plan = {"rows": 3, "batches": [
            {"index": 0, "inserts": 2, "deletes": 0, "live_count": 2,
             "live_sha256": hashlib.sha256(packed([1, 2])).hexdigest()},
            {"index": 1, "inserts": 1, "deletes": 1, "live_count": 2,
             "live_sha256": hashlib.sha256(packed([2, 3])).hexdigest()}]}

    def read(self, name):
        return self.payload[name]


class PlanReplayTests(unittest.TestCase):
    def test_insert_delete_and_shard_ledger(self):
        replay = PlanReplay(FakePlan(), 2)
        first = replay.advance()
        self.assertEqual(sum(s["count"] for s in first["shards"]), 2)
        second = replay.advance()
        self.assertEqual(replay.live, {2, 3})
        self.assertEqual(second["delete_ids"], [1])
        self.assertEqual(sum(s["count"] for s in second["shards"]), 2)
        with self.assertRaises(ValueError):
            replay.advance()

    def test_rejected_batch_keeps_previous_state(self):
        source = FakePlan()
        replay = PlanReplay(source, 2)
        replay.advance()
        source.plan["batches"][1]["live_sha256"] = "bad"
        with self.assertRaises(ValueError):
            replay.advance()
        self.assertEqual(replay.live, {1, 2})
        self.assertEqual(replay.next_batch, 1)

    def test_truncated_or_duplicate_update_rejected(self):
        for bad in (b"\x01", packed([1, 1])):
            source = FakePlan()
            source.payload["batch_00/insert.u32"] = bad
            with self.assertRaises(ValueError):
                PlanReplay(source, 2).advance()


if __name__ == "__main__":
    unittest.main()
