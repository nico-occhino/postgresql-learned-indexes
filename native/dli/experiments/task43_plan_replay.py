"""Validate shared plan updates and derive deterministic per-shard membership.

This is a plan-side rehearsal component. It does not write to PostgreSQL.
"""
from hashlib import sha256
from struct import iter_unpack, pack

from native.dli.experiments.distributed_coordinator import membership_digest, shard_for


def _u32(data):
    if len(data) % 4:
        raise ValueError("truncated u32 plan payload")
    return [v[0] for v in iter_unpack("<I", data)]


def _live_digest(ids):
    digest = sha256()
    for point_id in sorted(ids):
        digest.update(pack("<I", point_id))
    return digest.hexdigest()


class PlanReplay:
    def __init__(self, checked_plan, shards):
        if shards not in (1, 2, 4, 8):
            raise ValueError("unsupported shard count")
        self.checked = checked_plan
        self.shards = shards
        self.live = set()
        self.next_batch = 0

    def advance(self):
        plan = self.checked.plan
        if self.next_batch >= len(plan["batches"]):
            raise ValueError("plan exhausted")
        batch = plan["batches"][self.next_batch]
        if batch["index"] != self.next_batch:
            raise ValueError("out-of-order batch")
        directory = f"batch_{self.next_batch:02d}"
        inserts = _u32(self.checked.read(directory + "/insert.u32"))
        deletes = _u32(self.checked.read(directory + "/delete.u32"))
        if len(inserts) != batch["inserts"] or len(deletes) != batch["deletes"]:
            raise ValueError("update count differs from plan")
        if len(set(inserts)) != len(inserts) or len(set(deletes)) != len(deletes):
            raise ValueError("duplicate update ID")
        if any(not 1 <= i <= plan["rows"] for i in inserts + deletes):
            raise ValueError("update ID outside corpus")

        # The frozen planner applies insertions first, then deletions. Validate
        # on a copy so a rejected batch never changes the accepted prefix.
        live = self.live.copy()
        if live.intersection(inserts):
            raise ValueError("insert of live ID")
        live.update(inserts)
        if not set(deletes).issubset(live):
            raise ValueError("delete of non-live ID")
        live.difference_update(deletes)
        if len(live) != batch["live_count"] or _live_digest(live) != batch["live_sha256"]:
            raise ValueError("live ledger mismatch")
        assignments = [[] for _ in range(self.shards)]
        for point_id in live:
            assignments[shard_for(point_id, self.shards)].append(point_id)
        summaries = [dict(shard=shard, count=count, sha256_u64le=digest)
                     for shard, ids in enumerate(assignments)
                     for count, digest in [membership_digest(ids)]]
        self.live = live
        self.next_batch += 1
        return {"batch": batch["index"], "insert_ids": inserts, "delete_ids": deletes,
                "live_count": len(live), "live_sha256_u32le": batch["live_sha256"],
                "shards": summaries}
