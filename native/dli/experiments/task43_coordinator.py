"""Experimental fan-out over dedicated PostgreSQL shard connections."""
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter_ns

from native.dli.experiments.distributed_coordinator import merge_replies
from native.dli.experiments.task43_shard_query import request


def coordinate(connections, method, budget, query, predicate=None, *, rerank_limit=None, request_fn=request, empty_audit=None):
    """Issue one request per connection and retain each work component.

    This measures client wall time including fan-out and merge. It does not
    establish cross-node snapshot consistency or validate the oracle.
    """
    if len(connections) not in (1, 2, 4, 8) or len({id(x) for x in connections}) != len(connections):
        raise ValueError("one distinct connection per shard is required")
    start = perf_counter_ns()

    def invoke(item):
        shard, connection = item
        if empty_audit is not None:
            if len(connections) != 1 or request_fn is not request:
                raise ValueError("empty audit requires a single native scan")
            return request(connection, shard, method, budget, query, predicate, rerank_limit, empty_audit=empty_audit)
        if rerank_limit is None:
            return request_fn(connection, shard, method, budget, query, predicate)
        return request_fn(connection, shard, method, budget, query, predicate, rerank_limit)

    with ThreadPoolExecutor(max_workers=len(connections)) as pool:
        responses = list(pool.map(invoke, enumerate(connections)))
    verified = empty_audit is not None and method == "ivfflat" and responses[0].verified_empty_ivf
    merged = merge_replies([r.reply for r in responses], len(connections), verified_empty_ivf=verified)
    merged["index_scored"] = [r.index_scored for r in responses]
    merged["executor_scored"] = [r.executor_scored for r in responses]
    merged["shard_client_ns"] = [r.client_elapsed_ns for r in responses]
    merged["shard_rows"] = [r.reply.rows for r in responses]
    if any(r.reply.scored != r.index_scored + r.executor_scored for r in responses):
        raise ValueError("inconsistent shard accounting")
    if merged["scored_total"] != sum(merged["index_scored"]) + sum(merged["executor_scored"]):
        raise ValueError("inconsistent aggregate accounting")
    merged["client_elapsed_ns"] = perf_counter_ns() - start
    return merged
