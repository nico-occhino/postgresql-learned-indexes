"""Quiescent F-PG batch application for E1 and DLI-best.

This controller only makes a snapshot queryable after the PostgreSQL heap,
the plan's live-ID ledger, and the index posting census agree. Publication is
performed by the existing `compact` path, which locks the training export and
the Generic-WAL-backed selector switch in one transaction. This Python module
does not implement either native operation and is not their crash-safety test.
"""

from io import StringIO

from native.dli.experiments.r3_validation import id_digest
from native.dli.experiments.run_native300k import compact
from native.dli.experiments.task43_copy import copy_to_live
from native.dli.experiments.task43_cleanup import reconcile_dli


def posting_count(census):
    """Count visible-index postings at a quiescent snapshot, including buffer."""
    return census["buffer_live"] + sum(
        bucket["live"] for level in census["levels"] for bucket in level["buckets"]
    )


class TemporalBatch:
    def __init__(self, replay, db, vectors, payload_r, payload_rc, arm,
                 *, threads=4, compact_fn=compact, metric="cosine"):
        if replay.shards != 1 or arm not in ("e1", "dli_best"):
            raise ValueError("temporal F-PG uses one shard and a declared arm")
        if not db.autocommit or db.info.transaction_status.name != "IDLE":
            raise ValueError("dedicated idle autocommit connection required")
        self.replay, self.db, self.arm = replay, db, arm
        self.vectors, self.payload_r, self.payload_rc = vectors, payload_r, payload_rc
        self.threads, self.compact_fn, self.metric = threads, compact_fn, metric
        self.iteration = 0
        self.poisoned = False
        self.trained_publications = 0

    def advance(self):
        """Apply one verified plan batch; poison the controller on partial work.

        A failed update can commit some earlier COPY groups. The caller must
        discard the whole disposable database; continuing would hide a partial
        replay. A completed training event is required before this controller
        claims the trained-router gate has been exercised.
        """
        if self.poisoned:
            raise RuntimeError("partial temporal batch: rebuild the disposable database")
        batch = self.replay.advance()
        publications = []
        vacuum_events = []
        cleanup = None
        try:
            inserts = batch["insert_ids"]
            start = 0
            while start < len(inserts):
                status = self.db.execute(
                    "SELECT dli_research.temporal_status('temporal_idx')"
                ).fetchone()[0]
                space = status["buffer_capacity"] - status["buffer_entries"]
                if space <= 0:
                    raise ValueError("temporal buffer ready without publication")
                group = inserts[start:start + space]
                with self.db.transaction():
                    copy_to_live(self.db, group, self.vectors, self.payload_r, self.payload_rc)
                start += len(group)
                if len(group) == space:
                    self.iteration += 1
                    event = self.compact_fn(
                        self.db, StringIO(), self.iteration, False, self.threads,
                        export_mode="sample",
                        **({} if self.metric == "cosine" else {"metric": self.metric})
                    )
                    if not event.get("published"):
                        raise ValueError("full temporal buffer did not publish")
                    if not event.get("model_reused"):
                        if not event.get("training") or not event.get("model_sha256"):
                            raise ValueError("trained publication lacks model evidence")
                        self.trained_publications += 1
                    publications.append(event)

            deletes = batch["delete_ids"]
            if deletes:
                count = self.db.execute(
                    "DELETE FROM live WHERE id = ANY(%s)", (deletes,)
                ).rowcount
                if count != len(deletes):
                    raise ValueError("delete count differs from the frozen plan")
                self.db.execute("VACUUM (INDEX_CLEANUP ON) live")
                # Execution-only amendment of 8 December 2026 (R3 post-fix port): one bounded, logged VACUUM retry if
                # the first VACUUM left postings of deleted rows (a pinned heap page); the gate below is unchanged.
                cleanup = reconcile_dli(self.db, batch["live_count"])
                if self.arm == "dli_best":
                    # The native threshold is fixed by the DLI-best switch.
                    # Iterate only while a new generation was actually
                    # published; an unbounded loop would conceal a defect.
                    for _ in range(128):
                        event = self.db.execute(
                            "SELECT dli_research.vacuum_temporal('temporal_idx')"
                        ).fetchone()[0]
                        if not event["published"]:
                            break
                        vacuum_events.append(event)
                    else:
                        raise ValueError("temporal vacuum publication did not quiesce")

            rows = [r[0] for r in self.db.execute("SELECT id FROM live ORDER BY id")]
            if len(rows) != batch["live_count"] or id_digest(rows) != batch["live_sha256_u32le"]:
                raise ValueError("committed heap membership differs from the frozen plan")
            census = self.db.execute(
                "SELECT dli_research.temporal_bucket_census('temporal_idx')"
            ).fetchone()[0]
            if posting_count(census) != len(rows):
                raise ValueError("quiescent index postings differ from live heap IDs")
        except Exception:
            self.poisoned = True
            raise
        return {"batch": batch["batch"], "live_count": len(rows),
                "live_sha256_u32le": batch["live_sha256_u32le"],
                "publications": publications, "vacuum": vacuum_events, "cleanup": cleanup,
                "trained_publications_total": self.trained_publications,
                "census": census}
