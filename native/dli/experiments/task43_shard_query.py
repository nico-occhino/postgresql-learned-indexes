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
# Both model kinds use the same native CLI AM and visible-vector counter.
CLI_TRACE = re.compile(r"^CLI generation=(\d+) logits=(\d+) buckets=(\d+) slots=(\d+) "
                       r"tombstones=(\d+) visibility_probes=(\d+) scored=(\d+)$")
INDEX_TRACE.update(cli=CLI_TRACE, ccli=CLI_TRACE)


def index_work(method, trace):
    if method == 'dli':
        if len(trace) != 3 or trace[2] != 0:
            raise ValueError('DLI fallback invalidates this indexed request')
        return trace[1]
    if method in ('cli', 'ccli'):
        if len(trace) != 7 or trace[0] <= 0 or trace[4] > trace[3] or trace[5] != trace[3] - trace[4]:
            raise ValueError('invalid native CLI work trace')
        # generation/logit/bucket counts are metadata, not point scores.
        return trace[6]
    if method not in ('hnsw', 'ivfflat') or len(trace) != 1:
        raise ValueError('unknown scan method or trace shape')
    return trace[0]


SETTINGS = {
    "cli": ("cli.search_budget", "cli.trace_search"),
    "ccli": ("cli.search_budget", "cli.trace_search"),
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


def _rerank_sql(predicate):
    where = "TRUE" if predicate is None else PREDICATES[predicate[0]] + " < %s"
    return """WITH candidates AS MATERIALIZED (
              SELECT id, embedding FROM live WHERE """ + where + """
              ORDER BY embedding <=> %s::halfvec LIMIT %s),
              ranked AS MATERIALIZED (
              SELECT id, pg_temp.task43_distance(embedding, %s::halfvec,
                     'cosine_distance(halfvec,halfvec)'::regprocedure) AS distance FROM candidates)
              SELECT id, distance FROM ranked ORDER BY distance,id LIMIT 30"""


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
    """CREATE OR REPLACE FUNCTION pg_temp.task43_search_rerank(q halfvec, field text, threshold int, cap int)
       RETURNS TABLE(ids int[], distances float8[], server_ns bigint, candidate_count bigint)
       LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE AS $$
       DECLARE started timestamptz; predicate_sql text;
       BEGIN
         started := clock_timestamp();
         IF field = 'none' THEN predicate_sql := 'TRUE';
         ELSIF field = 'r' THEN predicate_sql := 'payload_r < $2';
         ELSIF field = 'rc' THEN predicate_sql := 'payload_rc < $2';
         ELSE RAISE EXCEPTION 'unsupported payload field';
         END IF;
         EXECUTE 'WITH candidates AS MATERIALIZED (
                    SELECT id, embedding FROM live WHERE ' || predicate_sql ||
                 ' ORDER BY embedding <=> $1 LIMIT $3),
                  ranked AS MATERIALIZED (
                    SELECT id, pg_temp.task43_distance(embedding,$1,
                      ''cosine_distance(halfvec,halfvec)''::regprocedure) AS distance
                    FROM candidates)
                  SELECT array_agg(id ORDER BY distance,id), array_agg(distance ORDER BY distance,id),
                         (SELECT count(*) FROM candidates)
                  FROM (SELECT * FROM ranked ORDER BY distance,id LIMIT 30) AS best'
         INTO ids, distances, candidate_count USING q, threshold, cap;
         server_ns := (extract(epoch FROM clock_timestamp()-started) * 1000000000)::bigint;
         RETURN NEXT;
       END $$""",
)


def _require_idle_autocommit(db):
    # Each call must own the outer transaction so SET LOCAL always expires.
    if not db.autocommit or db.info.transaction_status.name != "IDLE":
        raise ValueError("a dedicated idle autocommit connection is required")


def metric_sql(statement, metric):
    op, fn = {"cosine": ("<=>", "cosine_distance"),
              "euclid": ("<->", "l2_distance"),
              "dot": ("<#>", "halfvec_negative_inner_product")}[metric]
    return statement.replace("<=>", op).replace("cosine_distance(", fn + "(")


def prepare(db, metric="cosine"):
    _require_idle_autocommit(db)
    for statement in FUNCTIONS:
        db.execute(metric_sql(statement, metric))


def _settings(db, method, budget):
    if method not in SETTINGS or type(budget) is not int or budget <= 0:
        raise ValueError("invalid method or search budget")
    knob, _ = SETTINGS[method]
    for name, value in (("enable_seqscan", "off"), ("enable_indexscan", "on"),
                        ("enable_indexonlyscan", "off"), ("enable_bitmapscan", "off"),
                        (knob, str(budget))):
        db.execute("SELECT set_config(%s,%s,true)", (name, value))


def audit_plan(db, method, budget, index_name, query, predicate=None, rerank_limit=None, metric="cosine"):
    """Run a separate measured plan audit; its work is not a request result."""
    _require_idle_autocommit(db)
    if not isinstance(query, str) or not query:
        raise ValueError("query vector is required")
    with db.transaction():
        _settings(db, method, budget)
        _query_sql(predicate)
        if rerank_limit is None:
            statement = _query_sql(predicate)
            params = (query, query) if predicate is None else (query, predicate[1], query)
        else:
            if type(rerank_limit) is not int or rerank_limit < 30:
                raise ValueError("invalid explicit rerank limit")
            statement = _rerank_sql(predicate)
            params = ((query, rerank_limit, query) if predicate is None
                      else (predicate[1], query, rerank_limit, query))
        plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + metric_sql(statement, metric),
                          params).fetchone()[0]
        return require_plan(plan, index_name=index_name)


@dataclass(frozen=True)
class AccountedReply:
    reply: ShardReply
    index_scored: int
    executor_scored: int
    client_elapsed_ns: int
    verified_empty_ivf: bool = False


def request(db, shard, method, budget, query, predicate=None, rerank_limit=None, *, empty_audit=None):
    if empty_audit is not None and (method != "ivfflat" or predicate is not None or rerank_limit is not None):
        raise ValueError("empty admission requires unfiltered IVFFlat")
    _require_idle_autocommit(db)
    if not isinstance(query, str) or not query:
        raise ValueError("query vector is required")
    if method not in SETTINGS:
        raise ValueError("unknown scan method")
    _query_sql(predicate)  # validate the finite set of supported predicates
    if rerank_limit is not None and (type(rerank_limit) is not int or rerank_limit < 30):
        raise ValueError("invalid explicit rerank limit")
    notices = []
    messages = []
    pattern = INDEX_TRACE[method]

    def capture(diag):
        match = pattern.search(diag.message_primary or "")
        if match:
            numbers = tuple(map(int, match.groups()))
            notices.append(numbers)
            if empty_audit is not None:
                messages.append(diag.message_primary)

    start = perf_counter_ns()
    db.add_notice_handler(capture)
    try:
        with db.transaction():
            _settings(db, method, budget)
            db.execute("SELECT set_config(%s,'on',true)", (SETTINGS[method][1],))
            db.execute("SELECT pg_temp.task43_reset()")
            if rerank_limit is not None:
                field, threshold = ("none", 0) if predicate is None else predicate
                ids, distances, server_ns, candidate_count = db.execute(
                    "SELECT * FROM pg_temp.task43_search_rerank(%s::halfvec,%s,%s,%s)",
                    (query, field, threshold, rerank_limit)).fetchone()
            else:
                if predicate is None:
                    statement, params = "SELECT * FROM pg_temp.task43_search(%s::halfvec)", (query,)
                else:
                    statement = "SELECT * FROM pg_temp.task43_search_filter(%s::halfvec,%s,%s)"
                    params = (query, predicate[0], predicate[1])
                ids, distances, server_ns = db.execute(statement, params).fetchone()
                candidate_count = len(ids) if ids else 0
            executor_scored = db.execute("SELECT pg_temp.task43_read()").fetchone()[0]
    finally:
        db.remove_notice_handler(capture)
    elapsed = perf_counter_ns() - start
    if empty_audit is not None and (not ids or distances is None or len(ids) != len(distances)):
        empty_audit.append(dict(raw_ids=ids, raw_distances=distances, traces=messages,
                                executor_scored=executor_scored, server_ns=server_ns))
    if len(notices) != 1:
        raise ValueError("request must produce exactly one named scan trace")
    trace = notices[0]
    index_scored = index_work(method, trace)
    if (empty_audit is not None and ((ids is None and distances is None) or (ids == [] and distances == []))
            and trace == (0,) and messages == ["IVFFlat candidate distance calls=0"]
            and type(executor_scored) is int and executor_scored == 0
            and type(server_ns) is int and server_ns > 0):
        return AccountedReply(ShardReply(shard, (), 0, server_ns), index_scored,
                              executor_scored, elapsed, verified_empty_ivf=True)
    if not ids or distances is None or len(ids) != len(distances):
        raise ValueError("empty or inconsistent result")
    if index_scored <= 0 or executor_scored != candidate_count or server_ns <= 0:
        raise ValueError("incomplete or unexpected request accounting")
    total = index_scored + executor_scored
    reply = ShardReply(shard, tuple(zip(ids, distances)), total, server_ns)
    return AccountedReply(reply, index_scored, executor_scored, elapsed)
