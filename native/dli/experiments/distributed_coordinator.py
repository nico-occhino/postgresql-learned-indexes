"""Pure coordination primitives for the proposed PostgreSQL research sharding gate.

Shard transports must provide distances and work measured for this request. A
missing counter is an error: a configured ANN knob is not a work measurement.
This module is not a distributed MVCC implementation or a benchmark driver.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from struct import pack
from time import perf_counter_ns

from native.dli.experiments.scale_shards import splitmix64


def shard_for(point_id, count):
    if count not in (1, 2, 4, 8):
        raise ValueError("unsupported shard count")
    return splitmix64(point_id) % count


def membership_digest(ids):
    ordered = sorted(ids)
    if len(set(ordered)) != len(ordered):
        raise ValueError("duplicate IDs")
    h = sha256()
    for point_id in ordered:
        if not 0 < point_id < 1 << 64:
            raise ValueError("ID must be a positive u64")
        h.update(pack("<Q", point_id))
    return len(ordered), h.hexdigest()


@dataclass(frozen=True)
class ShardReply:
    shard: int
    # Distance ordering is cosine distance, with stable ID tie breaking.
    rows: tuple
    scored: int
    server_ns: int


def merge_replies(replies, count, limit=30, *, verified_empty_ivf=False):
    if limit <= 0 or count not in (1, 2, 4, 8):
        raise ValueError("invalid merge configuration")
    if len(replies) != count or {r.shard for r in replies} != set(range(count)):
        raise ValueError("missing, duplicate or unexpected shard")
    seen, rows, work = set(), [], 0
    for reply in replies:
        zero_ok = verified_empty_ivf and count == 1 and reply.rows == () and reply.scored == 0
        if type(reply.scored) is not int or (reply.scored <= 0 and not zero_ok):
            raise ValueError("missing or zero per-request scored work")
        if type(reply.server_ns) is not int or reply.server_ns < 0:
            raise ValueError("invalid shard time")
        if len(reply.rows) > limit:
            raise ValueError("shard returned more than its local top-k")
        for point_id, distance in reply.rows:
            if type(point_id) is not int or point_id <= 0 or not isfinite(distance):
                raise ValueError("invalid result")
            if shard_for(point_id, count) != reply.shard or point_id in seen:
                raise ValueError("wrong shard or duplicate ID")
            seen.add(point_id)
            rows.append((point_id, float(distance)))
        work += reply.scored
    rows.sort(key=lambda row: (row[1], row[0]))
    return {"rows": rows[:limit], "scored_total": work,
            "shard_scored": [r.scored for r in sorted(replies, key=lambda x: x.shard)],
            "shard_server_ns": [r.server_ns for r in sorted(replies, key=lambda x: x.shard)]}


def fanout(callables, limit=30):
    """Run one synchronous request per shard concurrently; include merge latency."""
    if len(callables) not in (1, 2, 4, 8):
        raise ValueError("unsupported shard count")
    start = perf_counter_ns()
    with ThreadPoolExecutor(max_workers=len(callables)) as pool:
        replies = list(pool.map(lambda fn: fn(), callables))
    result = merge_replies(replies, len(callables), limit)
    result["client_elapsed_ns"] = perf_counter_ns() - start
    return result
