"""PostgreSQL G1 for F-PG (amendment of 6 December 2026: PostgreSQL's own stored-representation gold).

The shared plan's G1 is defined on Qdrant's stored representation (rows normalised in float32, then stored as
float16). PostgreSQL stores the raw halfvec and `<=>` normalises at query time, so near rank k the two orders can differ
(47 of 2,496 validation queries in snapshots 0-2; HNSW_DIAGNOSTIC_REHEARSAL_2026-12-06.md). F-PG therefore defines G1
the same way in PostgreSQL's own representation:

* gold = the first k_eff live matching rows by (`embedding <=> q`, id), from a verified sequential plan;
* tie set = every live matching row with `embedding <=> q <= d_k + EPS`, d_k the k_eff-th gold distance and EPS the
  plan's epsilon (768 * 2**-24, the shared rule's tolerance, applied to PostgreSQL's distance).

Agreement with the shared G1 is reported per query, never enforced.
"""
from native.dli.experiments.task43_plan_gate import require_plan

EPS = 768 * 2.0 ** -24
COLUMNS = {"r": "payload_r", "rc": "payload_rc"}


def pg_g1(db, field, threshold, query, k_eff, table="live", record_plan=False):
    """(gold ids, sorted tie ids, plan or None) for one query; the caller checks k_eff against the shared plan."""
    if field not in COLUMNS or type(threshold) is not int or type(k_eff) is not int or not 0 <= k_eff <= 30:
        raise ValueError("invalid predicate or effective k")
    column = COLUMNS[field]
    top = (f"SELECT id, embedding <=> %s::halfvec AS distance FROM {table} WHERE {column} < %s "
           "ORDER BY distance, id LIMIT %s")
    plan = None
    with db.transaction():
        db.execute("SET LOCAL enable_indexscan=off")
        db.execute("SET LOCAL enable_bitmapscan=off")
        if record_plan:
            plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + top, (query, threshold, k_eff)).fetchone()[0]
            require_plan(plan, relation=table)
        rows = db.execute(top, (query, threshold, k_eff)).fetchall() if k_eff else []
        if len(rows) != k_eff:
            raise ValueError("PostgreSQL exact filtered oracle underfilled")
        gold = [r[0] for r in rows]
        if not k_eff:
            return gold, [], plan
        bound = rows[-1][1] + EPS
        ties = sorted(r[0] for r in db.execute(
            f"SELECT id FROM {table} WHERE {column} < %s AND (embedding <=> %s::halfvec) <= %s",
            (threshold, query, bound)).fetchall())
    if not set(gold) <= set(ties):
        raise ValueError("PostgreSQL gold outside its own tie set")
    return gold, ties, plan


def shared_g1_agrees(gold, shared_ties, k_eff):
    """Descriptive: whether PostgreSQL's gold lies inside the shared (Qdrant-representation) tie set."""
    return len(set(gold) & set(shared_ties)) == k_eff
