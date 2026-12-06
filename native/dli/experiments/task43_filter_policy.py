"""Author-approved fixed candidate cap for PostgreSQL Task 4.3 filtering.

This module computes the *output* cap of the raw named ANN scan. The arm's own
search knob is independent, and the runner must count both index scoring and
PostgreSQL `<=>` reranking. No exact fallback or per-query cap change is made.
"""
from fractions import Fraction

SELECTIVITIES = frozenset(("1", "0.3", "0.1", "0.03", "0.01", "0.003"))

# Frozen 6 December 2026 amendment. These settings are transaction-local and
# apply to every F-PG query, including the unfiltered s=1 panel. IVFFlat's
# relaxed emission order is followed by the mandatory exact SQL rerank.
FPG_SCAN_SETTINGS = {
    # relaxed_order: amendment of 6 December 2026 (was strict_order); every candidate is reranked exactly.
    "hnsw": (("work_mem", "4MB"), ("hnsw.iterative_scan", "relaxed_order"),
             ("hnsw.max_scan_tuples", "100000"),
             ("hnsw.scan_mem_multiplier", "64")),
    "ivfflat": (("ivfflat.iterative_scan", "relaxed_order"),
                ("ivfflat.max_probes", "32768")),
    "dli": (),
    # CLI and C-CLI (author decision of 6 December 2026: own F-PG comparisons): no continuation settings exist.
    # cli.search_budget is the arm's knob; the ordered scan stops at its budget (bucket granularity), so the raw
    # candidates can be fewer than the cap (seen locally: 1,100 and 1,012 of 1,200 at budget 1,000). That underfill
    # is measured, as for the DLI arms, and never repaired by a fallback.
    "cli": (),
    "ccli": (),
}


def apply_fpg_scan_settings(db, method):
    """Set fixed session-local ANN continuation limits; reject unknown arms."""
    if method not in FPG_SCAN_SETTINGS:
        raise ValueError("unsupported F-PG arm")
    for name, value in FPG_SCAN_SETTINGS[method]:
        db.execute("SELECT set_config(%s,%s,true)", (name, value))


def candidate_cap(live_count, selectivity):
    """min(live, max(1000, ceil(4*30/s))) using exact rational arithmetic."""
    if type(live_count) is not int or live_count < 0:
        raise ValueError("live count must be a nonnegative integer")
    if selectivity not in SELECTIVITIES:
        raise ValueError("selectivity is outside the frozen grid")
    if live_count == 0:
        return 0
    s = Fraction(selectivity)
    overfetch = (120 * s.denominator + s.numerator - 1) // s.numerator
    return min(live_count, max(1000, overfetch))


def checked_work(index_scored, reranked, reported_total):
    """Fail if any scored-vector component is absent or not reconciled."""
    if any(type(x) is not int or x < 0 for x in (index_scored, reranked, reported_total)):
        raise ValueError("scored-vector counts must be nonnegative integers")
    if index_scored <= 0 or index_scored + reranked != reported_total:
        raise ValueError("per-request scored-vector accounting mismatch")
    return reported_total


def candidate_coverage(raw_ids, gold_ids, cap):
    """Report validation-only raw candidate membership before exact reranking.

    A missing gold ID at the registered high-work check is a stop-rule result,
    not permission to increase the cap or invoke an exact fallback.
    """
    raw, gold = list(raw_ids), list(gold_ids)
    if type(cap) is not int or cap < 0 or len(raw) > cap:
        raise ValueError("raw candidate count exceeds fixed cap")
    for label, ids in (("raw", raw), ("gold", gold)):
        if any(type(point_id) is not int or point_id <= 0 for point_id in ids):
            raise ValueError(f"{label} IDs must be positive integers")
        if len(set(ids)) != len(ids):
            raise ValueError(f"duplicate {label} ID")
    missing = sorted(set(gold) - set(raw))
    return {"raw_count": len(raw), "gold_count": len(gold),
            "missing_gold_ids": missing, "pass": not missing}
