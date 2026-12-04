"""Experimental quiescent shared-plan replay to independent PostgreSQL shards.

This is not distributed MVCC or a distributed transaction. A failure after a
shard commits poisons this controller; discard/reinitialize the fixture rather
than continuing from a partial batch. Temporal DLI is deliberately rejected
until buffer-drain and publication maintenance are integrated and verified.
"""
from native.dli.experiments.distributed_coordinator import membership_digest, shard_for
from native.dli.experiments.task43_copy import copy_to_live


class BatchApply:
    def __init__(self, replay, connections, vectors, payload_r, payload_rc, method):
        if method not in ("hnsw", "ivfflat"):
            raise ValueError("only HNSW/IVFFlat replay is supported; DLI maintenance is not integrated")
        if len(connections) != replay.shards or len({id(x) for x in connections}) != len(connections):
            raise ValueError("one distinct connection per shard is required")
        if any(not c.autocommit or c.info.transaction_status.name != "IDLE" for c in connections):
            raise ValueError("dedicated idle autocommit connections are required")
        self.replay, self.connections = replay, connections
        self.vectors, self.payload_r, self.payload_rc = vectors, payload_r, payload_rc
        self.poisoned = False

    def advance(self):
        if self.poisoned:
            raise RuntimeError("partial batch: rebuild or explicitly reinitialize all shards")
        batch = self.replay.advance()
        try:
            for shard, db in enumerate(self.connections):
                inserts = [i for i in batch["insert_ids"] if shard_for(i, self.replay.shards) == shard]
                deletes = [i for i in batch["delete_ids"] if shard_for(i, self.replay.shards) == shard]
                with db.transaction():
                    if inserts:
                        copy_to_live(db, inserts, self.vectors, self.payload_r, self.payload_rc)
                    if deletes:
                        rows = db.execute("DELETE FROM live WHERE id = ANY(%s) RETURNING id", (deletes,)).fetchall()
                        if {r[0] for r in rows} != set(deletes):
                            raise ValueError("shard deletion does not match planned IDs")
            # No query phase is permitted until all independently committed
            # shards match their complete planned membership hashes.
            for shard, db in enumerate(self.connections):
                observed = [r[0] for r in db.execute("SELECT id FROM live ORDER BY id").fetchall()]
                count, digest = membership_digest(observed)
                expected = batch["shards"][shard]
                if count != expected["count"] or digest != expected["sha256_u64le"]:
                    raise ValueError(f"shard {shard} live-set mismatch")
        except Exception:
            self.poisoned = True
            raise
        return {key: value for key, value in batch.items() if key not in ("insert_ids", "delete_ids")}
