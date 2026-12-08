"""Bounded, logged delete cleanup for the Task 4.3 runners (port of R3's post-fix, `75b2318`).

PostgreSQL's VACUUM skips pruning a heap page whose cleanup lock it cannot take (a buffer pin held elsewhere), so
the rows it removed from other pages are pruned while rows on that page keep their index postings until a later
VACUUM. The index access methods correctly prune only TIDs PostgreSQL declares removable. After the ordinary
VACUUM of a batch's deletes, these helpers count index postings that no longer match a live heap row and, if any
survive, run exactly one more `VACUUM (INDEX_CLEANUP ON, VERBOSE)` and record what happened. They never raise: the
runners' existing membership gates (postings = live heap IDs) stay strict and decide.
"""

RETRIES = 1  # as R3's post-fix: one standard retry, recorded


def _verbose_vacuum(db, statement):
    reports = []

    def notice(diag):
        if diag.severity_nonlocalized in ("INFO", "WARNING"):
            reports.append({"message": diag.message_primary, "detail": diag.message_detail})

    db.add_notice_handler(notice)
    try:
        db.execute(statement)
    finally:
        db.remove_notice_handler(notice)
    return reports


def dli_posting_count(db, index="temporal_idx"):
    census = db.execute("SELECT dli_research.temporal_bucket_census(%s)", (index,)).fetchone()[0]
    return census["buffer_live"] + sum(b["live"] for level in census["levels"] for b in level["buckets"])


def reconcile_dli(db, expected, index="temporal_idx", table="live"):
    """DLI (E1, DLI-best): non-tombstoned postings against the planned live count, before any index maintenance."""
    first = dli_posting_count(db, index)
    observed, reports, retries = first, [], 0
    while observed > expected and retries < RETRIES:
        reports += _verbose_vacuum(db, f"VACUUM (INDEX_CLEANUP ON, VERBOSE) {table}")
        retries += 1
        observed = dli_posting_count(db, index)
    return {"heap_live": expected, "postings_after_first_vacuum": first, "postings_after_cleanup": observed,
            "vacuum_retries": retries, "vacuum_reports": reports}


def cli_surplus(db, index="cli_idx", table="live"):
    """CLI / C-CLI: members whose TID is not a live heap row, plus invisible members (the clean-census condition)."""
    data = db.execute("SELECT cli_research.maintenance_export(%s::regclass)", (index,)).fetchone()[0]
    tids = {row[0] for row in db.execute(f"SELECT ctid::text FROM {table}")}
    invisible = data.get("invisible") or 0
    invisible = len(invisible) if isinstance(invisible, (list, dict)) else int(invisible)
    return sum(1 for tid in data["members"] if tid not in tids) + invisible


def reconcile_cli(db, index="cli_idx", table="live"):
    first = cli_surplus(db, index, table)
    observed, reports, retries = first, [], 0
    while observed > 0 and retries < RETRIES:
        reports += _verbose_vacuum(db, f"VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF, VERBOSE) {table}")
        retries += 1
        observed = cli_surplus(db, index, table)
    return {"surplus_after_first_vacuum": first, "surplus_after_cleanup": observed, "vacuum_retries": retries,
            "vacuum_reports": reports}
