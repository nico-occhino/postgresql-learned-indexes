"""Experimental single-backend shard requests with explicit work accounting.

The caller supplies a dedicated, autocommit connection and must not share it
between concurrent requests. This module is a disposable-fixture prototype,
not an approved benchmark or a distributed snapshot implementation.
"""
from dataclasses import dataclass
import re
from time import perf_counter_ns

from native.dli.experiments.distributed_coordinator import ShardReply
from native.dli.experiments.task43_plan_gate import require_plan

INDEX_TRACE = {
    "hnsw": re.compile(r"^HNSW query distance calls=(\d+)$"),
    "ivfflat": re.compile(r"^IVFFlat candidate distance calls=(\d+)$"),
    "dli": re.compile(r"posting_slots=(\d+) scored=(\d+) fallbacks=(\d+)"),
}
SETTINGS = {
    "hnsw": ("hnsw.ef_search", "hnsw.trace_scored"),
    "ivfflat": ("ivfflat.probes", "ivfflat.trace_scored"),
    "dli": ("dli.temporal_budget", "dli.trace"),
}
# The scan's ORDER BY stays the native operator, while the result projection
# explicitly uses the backend-local accounting wrapper.
QUERY = """SELECT id, pg_temp.task43_distance(embedding, %s::halfvec,
           'cosine_distance(halfvec,halfvec)'::regprocedure) AS distance
           FROM live ORDER BY embedding <=> %s::halfvec LIMIT 30"""

PREDICATES = {"r": "payload_r", "rc": "payload_rc"}


def _query_sql(predicate):
    if predicate is None:
        return QUERY
    key, threshold = predicate
    if key not in PREDICATES or type(threshold) is not int or not 0 <= threshold <= 10000:
        raise ValueError("invalid filter predicate")
    return QUERY.replace("FROM live ORDER BY", "FROM live WHERE " + PREDICATES[key] + " < %s ORDER BY")


FUNCTIONS = (
    """CREATE OR REPLACE FUNCTION pg_temp.task43_reset() RETURNS void
       AS '$libdir/task43_counter','task43_counter_reset' LANGUAGE C VOLATILE PARALLEL UNSAFE""",
    """CREATE OR REPLACE FUNCTION pg_temp.task43_read() RETURNS bigint
       AS '$libdir/task43_counter','task43_counter_read' LANGUAGE C VOLATILE PARALLEL UNSAFE""",
    """CREATE OR REPLACE FUNCTION pg_temp.task43_distance(halfvec,halfvec,regprocedure) RETURNS float8
       AS '$libdir/task43_counter','task43_counted_distance' LANGUAGE C VOLATILE STRICT PARALLEL UNSAFE""",
    """CREATE OR REPLACE FUNCTION pg_temp.task43_search(q halfvec)
       RETURNS TABLE(ids int[], distances float8[], server_ns bigint)
       LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE AS $$
       DECLARE started timestamptz;
       BEGIN
         started := clock_timestamp();
         SELECT array_agg(id ORDER BY distance,id), array_agg(distance ORDER BY distance,id)
         INTO ids, distances
         FROM (SELECT id, pg_temp.task43_distance(embedding,q,
                'cosine_distance(halfvec,halfvec)'::regprocedure) AS distance
               FROM live ORDER BY embedding <=> q LIMIT 30) AS candidates;
         server_ns := (extract(epoch FROM clock_timestamp()-started) * 1000000000)::bigint;
         RETURN NEXT;
       END $$""",
    """CREATE OR REPLACE FUNCTION pg_temp.task43_search_filter(q halfvec, field text, threshold int)
       RETURNS TABLE(ids int[], distances float8[], server_ns bigint)
       LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE AS $$
       DECLARE started timestamptz;
       BEGIN
         started := clock_timestamp();
         IF field = 'r' THEN
           SELECT array_agg(id ORDER BY distance,id), array_agg(distance ORDER BY distance,id)
           INTO ids, distances
           FROM (SELECT id, pg_temp.task43_distance(embedding,q,
                  'cosine_distance(halfvec,halfvec)'::regprocedure) AS distance
                 FROM live WHERE payload_r < threshold
                 ORDER BY embedding <=> q LIMIT 30) AS candidates;
         ELSIF field = 'rc' THEN
           SELECT array_agg(id ORDER BY distance,id), array_agg(distance ORDER BY distance,id)
           INTO ids, distances
           FROM (SELECT id, pg_temp.task43_distance(embedding,q,
                  'cosine_distance(halfvec,halfvec)'::regprocedure) AS distance
                 FROM live WHERE payload_rc < threshold
                 ORDER BY embedding <=> q LIMIT 30) AS candidates;
         ELSE
           RAISE EXCEPTION 'unsupported payload field';
         END IF;
         server_ns := (extract(epoch FROM clock_timestamp()-started) * 1000000000)::bigint;
         RETURN NEXT;
       END $$""",
)


def _require_idle_autocommit(db):
    # Each call must own the outer transaction so SET LOCAL always expires.
    if not db.autocommit or db.info.transaction_status.name != "IDLE":
        raise ValueError("a dedicated idle autocommit connection is required")


def prepare(db):
    _require_idle_autocommit(db)
    for statement in FUNCTIONS:
        db.execute(statement)


def _settings(db, method, budget):
    if method not in SETTINGS or type(budget) is not int or budget <= 0:
        raise ValueError("invalid method or search budget")
    knob, _ = SETTINGS[method]
    for name, value in (("enable_seqscan", "off"), ("enable_indexscan", "on"),
                        ("enable_indexonlyscan", "off"), ("enable_bitmapscan", "off"),
                        (knob, str(budget))):
        db.execute("SELECT set_config(%s,%s,true)", (name, value))


def audit_plan(db, method, budget, index_name, query, predicate=None):
    """Run a separate measured plan audit; its work is not a request result."""
    _require_idle_autocommit(db)
    if not isinstance(query, str) or not query:
        raise ValueError("query vector is required")
    with db.transaction():
        _settings(db, method, budget)
        statement = _query_sql(predicate)
        params = (query, query) if predicate is None else (query, predicate[1], query)
        plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + statement,
                          params).fetchone()[0]
        return require_plan(plan, index_name=index_name)


@dataclass(frozen=True)
class AccountedReply:
    reply: ShardReply
    index_scored: int
    executor_scored: int
    client_elapsed_ns: int


def request(db, shard, method, budget, query, predicate=None):
    _require_idle_autocommit(db)
    if not isinstance(query, str) or not query:
        raise ValueError("query vector is required")
    if method not in SETTINGS:
        raise ValueError("unknown scan method")
    _query_sql(predicate)  # validate the finite set of supported predicates
    notices = []
    pattern = INDEX_TRACE[method]

    def capture(diag):
        match = pattern.search(diag.message_primary or "")
        if match:
            numbers = tuple(map(int, match.groups()))
            notices.append(numbers)

    start = perf_counter_ns()
    db.add_notice_handler(capture)
    try:
        with db.transaction():
            _settings(db, method, budget)
            db.execute("SELECT set_config(%s,'on',true)", (SETTINGS[method][1],))
            db.execute("SELECT pg_temp.task43_reset()")
            if predicate is None:
                statement, params = "SELECT * FROM pg_temp.task43_search(%s::halfvec)", (query,)
            else:
                statement = "SELECT * FROM pg_temp.task43_search_filter(%s::halfvec,%s,%s)"
                params = (query, predicate[0], predicate[1])
            ids, distances, server_ns = db.execute(statement, params).fetchone()
            executor_scored = db.execute("SELECT pg_temp.task43_read()").fetchone()[0]
    finally:
        db.remove_notice_handler(capture)
    elapsed = perf_counter_ns() - start
    if len(notices) != 1:
        raise ValueError("request must produce exactly one named scan trace")
    trace = notices[0]
    if method == "dli":
        _, index_scored, fallbacks = trace
        if fallbacks != 0:
            raise ValueError("DLI fallback invalidates this indexed request")
    else:
        index_scored = trace[0]
    if not ids or distances is None or len(ids) != len(distances):
        raise ValueError("empty or inconsistent result")
    if index_scored <= 0 or executor_scored != len(ids) or server_ns <= 0:
        raise ValueError("incomplete or unexpected request accounting")
    total = index_scored + executor_scored
    reply = ShardReply(shard, tuple(zip(ids, distances)), total, server_ns)
    return AccountedReply(reply, index_scored, executor_scored, elapsed)
