"""Approved Task 4.3 raw-candidate cap, payload filter and exact rerank.

Each call uses a dedicated autocommit connection and SET LOCAL; the search
knob cannot leak to the next query. This is a query primitive for the 100K
rehearsal, not itself proof of a complete benchmark or exhaustive coverage.
"""
from dataclasses import dataclass
from time import perf_counter_ns

from native.dli.experiments.distributed_coordinator import ShardReply
from native.dli.experiments.task43_plan_gate import require_plan
from native.dli.experiments.task43_shard_query import (
    INDEX_TRACE, SETTINGS, _require_idle_autocommit, _settings, prepare,
)
from native.dli.experiments.task43_filter_policy import (
    apply_fpg_scan_settings, checked_work, candidate_coverage,
)

# The first CTE contains no payload predicate. A post-candidate predicate is
# identical for DLI, HNSW and IVFFlat. The final ordering uses the heap's
# stored halfvec and PostgreSQL's native cosine function with ID tie-break.
CAP_CTE = """WITH candidates AS MATERIALIZED (
    SELECT id, embedding, payload_r, payload_rc FROM live
    ORDER BY embedding <=> %s::halfvec LIMIT %s
), eligible AS MATERIALIZED (
    SELECT id, embedding FROM candidates WHERE
      CASE WHEN %s = 'r' THEN payload_r < %s
           WHEN %s = 'rc' THEN payload_rc < %s ELSE FALSE END
), ranked AS MATERIALIZED (
    SELECT id, pg_temp.task43_distance(embedding, %s::halfvec,
      'cosine_distance(halfvec,halfvec)'::regprocedure) AS distance
    FROM eligible
)
SELECT id, distance FROM ranked ORDER BY distance, id LIMIT 30"""

FUNCTION = """CREATE OR REPLACE FUNCTION pg_temp.task43_search_cap(
    q halfvec, field text, threshold int, cap int)
RETURNS TABLE(ids int[], distances float8[], server_ns bigint,
              raw_candidates bigint, qualifying_candidates bigint)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE AS $$
DECLARE started timestamptz;
BEGIN
  IF field NOT IN ('r','rc') OR threshold < 0 OR threshold > 10000 OR cap < 1 THEN
    RAISE EXCEPTION 'invalid fixed-cap filter request';
  END IF;
  started := clock_timestamp();
  WITH candidates AS MATERIALIZED (
    SELECT live.id, live.embedding, live.payload_r, live.payload_rc FROM live
    ORDER BY embedding <=> q LIMIT cap
  ), eligible AS MATERIALIZED (
    SELECT candidates.id, candidates.embedding FROM candidates WHERE
      CASE WHEN field = 'r' THEN payload_r < threshold
           ELSE payload_rc < threshold END
  ), ranked AS MATERIALIZED (
    SELECT eligible.id,
      pg_temp.task43_distance(eligible.embedding,q,
        'cosine_distance(halfvec,halfvec)'::regprocedure) AS distance
    FROM eligible
  )
  SELECT array_agg(best.id ORDER BY best.distance,best.id),
         array_agg(best.distance ORDER BY best.distance,best.id),
         (SELECT count(*) FROM candidates),
         (SELECT count(*) FROM eligible)
    INTO ids, distances, raw_candidates, qualifying_candidates
    FROM (SELECT * FROM ranked ORDER BY distance,id LIMIT 30) best;
  server_ns := (extract(epoch FROM clock_timestamp()-started) * 1000000000)::bigint;
  RETURN NEXT;
END $$"""


def _predicate(field, threshold, cap):
    if field not in ("r", "rc") or type(threshold) is not int or not 0 <= threshold <= 10000:
        raise ValueError("invalid frozen payload predicate")
    if type(cap) is not int or cap < 1:
        raise ValueError("invalid fixed candidate cap")


def prepare_cap(db):
    _require_idle_autocommit(db)
    prepare(db)
    db.execute(FUNCTION)


def audit_cap_plan(db, method, budget, index_name, query, field, threshold, cap):
    """Verify the actual named scan; its work is separate from timed requests."""
    _require_idle_autocommit(db)
    _predicate(field, threshold, cap)
    if not isinstance(query, str) or not query:
        raise ValueError("missing query vector")
    with db.transaction():
        _settings(db, method, budget)
        apply_fpg_scan_settings(db, method)
        plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + CAP_CTE,
                          (query, cap, field, threshold, field, threshold, query)).fetchone()[0]
        return require_plan(plan, index_name=index_name)


def audit_raw_coverage(db, method, budget, index_name, query, field, threshold,
                       cap, gold_ids):
    """Validation-only membership check at the registered high-work knob.

    This performs an extra scan and must never enter a timed or work row. It
    checks the same unfiltered raw candidate cap used by the search function.
    """
    plan = audit_cap_plan(db, method, budget, index_name, query, field, threshold, cap)
    with db.transaction():
        _settings(db, method, budget)
        apply_fpg_scan_settings(db, method)
        raw_ids = [r[0] for r in db.execute(
            "SELECT id FROM live ORDER BY embedding <=> %s::halfvec LIMIT %s",
            (query, cap)).fetchall()]
    result = candidate_coverage(raw_ids, gold_ids, cap)
    return {**result, "plan": plan}


@dataclass(frozen=True)
class FilteredReply:
    reply: ShardReply
    index_scored: int
    rerank_scored: int
    raw_candidates: int
    qualifying_candidates: int
    client_elapsed_ns: int


def request_cap(db, shard, method, budget, query, field, threshold, cap):
    """Fail if one named index trace or an exact rerank count is missing."""
    _require_idle_autocommit(db)
    _predicate(field, threshold, cap)
    if method not in SETTINGS or not isinstance(query, str) or not query:
        raise ValueError("invalid method or query")
    notices = []
    pattern = INDEX_TRACE[method]

    def capture(diag):
        match = pattern.search(diag.message_primary or "")
        if match:
            notices.append(tuple(map(int, match.groups())))

    started = perf_counter_ns()
    db.add_notice_handler(capture)
    try:
        with db.transaction():
            _settings(db, method, budget)
            apply_fpg_scan_settings(db, method)
            db.execute("SELECT set_config(%s,'on',true)", (SETTINGS[method][1],))
            db.execute("SELECT pg_temp.task43_reset()")
            ids, distances, server_ns, raw, eligible = db.execute(
                "SELECT * FROM pg_temp.task43_search_cap(%s::halfvec,%s,%s,%s)",
                (query, field, threshold, cap)).fetchone()
            rerank_scored = db.execute("SELECT pg_temp.task43_read()").fetchone()[0]
    finally:
        db.remove_notice_handler(capture)
    if len(notices) != 1:
        raise ValueError("expected exactly one named ANN scan trace")
    if method == "dli":
        _, index_scored, fallbacks = notices[0]
        if fallbacks:
            raise ValueError("DLI fallback invalidates indexed request")
    else:
        index_scored = notices[0][0]
    ids, distances = ids or [], distances or []
    if len(ids) != len(distances) or raw < eligible or raw > cap or eligible < len(ids):
        raise ValueError("candidate or returned-row mismatch")
    if rerank_scored != eligible or server_ns <= 0:
        raise ValueError("exact rerank did not score every eligible candidate once")
    total = checked_work(index_scored, rerank_scored, index_scored + rerank_scored)
    return FilteredReply(ShardReply(shard, tuple(zip(ids, distances)), total, server_ns),
                         index_scored, rerank_scored, raw, eligible,
                         perf_counter_ns() - started)
