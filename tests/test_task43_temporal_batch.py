"""Controller known answers; native publication still needs a disposable SQL gate."""

from contextlib import nullcontext
import unittest
from unittest.mock import patch

from native.dli.experiments.r3_validation import id_digest
from native.dli.experiments.task43_temporal_batch import TemporalBatch


class OneBatch:
    shards = 1

    def __init__(self, inserts, deletes=(), live=None):
        self.inserts = list(inserts)
        self.deletes = list(deletes)
        self.live = sorted(live if live is not None else set(inserts) - set(deletes))

    def advance(self):
        return {"batch": 0, "insert_ids": self.inserts,
                "delete_ids": self.deletes, "live_count": len(self.live),
                "live_sha256_u32le": id_digest(self.live)}


class Result:
    def __init__(self, row=None, rows=(), rowcount=0):
        self.row, self.rows, self.rowcount = row, rows, rowcount

    def fetchone(self):
        return (self.row,)

    def __iter__(self):
        return iter((r,) for r in self.rows)


class FakeDB:
    autocommit = True

    def __init__(self, *, capacity=1, extra_posting=False):
        self.info = type("Info", (), {"transaction_status": type("State", (), {"name": "IDLE"})()})()
        self.capacity = capacity
        self.entries = 0
        self.rows = set()
        self.extra_posting = extra_posting
        self.vacuum_calls = 0

    def transaction(self):
        return nullcontext()

    def execute(self, sql, params=()):
        if "temporal_status" in sql:
            return Result({"buffer_capacity": self.capacity, "buffer_entries": self.entries})
        if sql.startswith("DELETE"):
            deleted = set(params[0]) & self.rows
            self.rows.difference_update(deleted)
            return Result(rowcount=len(deleted))
        if sql.startswith("VACUUM "):
            self.vacuum_calls += 1
            self.entries = min(self.entries, len(self.rows))
            return Result()
        if "vacuum_temporal" in sql:
            return Result({"published": False})
        if sql.startswith("SELECT id FROM live"):
            return Result(rows=sorted(self.rows))
        if "temporal_bucket_census" in sql:
            return Result({"buffer_live": self.entries,
                           "levels": [{"buckets": [{"live": len(self.rows) - self.entries + int(self.extra_posting)}]}]})
        raise AssertionError(sql)


class TemporalBatchKnownAnswers(unittest.TestCase):
    def copier(self, db, ids, *_):
        db.rows.update(ids)
        db.entries += len(ids)

    def event(self, db, *_args, **_kwargs):
        db.entries = 0
        return {"published": True, "model_reused": False,
                "training": {"model_sha256": "known"}, "model_sha256": "known"}

    def test_trained_publication_and_quiescent_census(self):
        db = FakeDB()
        with patch("native.dli.experiments.task43_temporal_batch.copy_to_live", self.copier):
            result = TemporalBatch(OneBatch([1, 2]), db, None, None, None, "dli_best",
                                   compact_fn=self.event).advance()
        self.assertEqual(result["trained_publications_total"], 2)
        self.assertEqual(len(result["publications"]), 2)
        self.assertEqual(result["live_count"], 2)

    def test_missing_trained_model_poisoned(self):
        db = FakeDB()
        def broken(db, *_args, **_kwargs):
            db.entries = 0
            return {"published": True, "model_reused": False, "training": None}
        runner = TemporalBatch(OneBatch([1]), db, None, None, None, "e1",
                               compact_fn=broken)
        with patch("native.dli.experiments.task43_temporal_batch.copy_to_live", self.copier):
            with self.assertRaisesRegex(ValueError, "lacks model evidence"):
                runner.advance()
        with self.assertRaisesRegex(RuntimeError, "partial temporal batch"):
            runner.advance()

    def test_posting_surplus_rejected(self):
        db = FakeDB(extra_posting=True)
        with patch("native.dli.experiments.task43_temporal_batch.copy_to_live", self.copier):
            with self.assertRaisesRegex(ValueError, "postings differ"):
                TemporalBatch(OneBatch([1]), db, None, None, None, "e1",
                              compact_fn=self.event).advance()

    def test_delete_uses_native_best_vacuum(self):
        db = FakeDB(capacity=3)
        with patch("native.dli.experiments.task43_temporal_batch.copy_to_live", self.copier):
            result = TemporalBatch(OneBatch([1, 2], [1]), db, None, None, None,
                                   "dli_best", compact_fn=self.event).advance()
        self.assertEqual(result["live_count"], 1)
        self.assertEqual(db.vacuum_calls, 1)


if __name__ == "__main__":
    unittest.main()
