"""Cross-check the append/reuse ledger against an independent page census."""


def validate_recycling(events, census):
    """Replay eligible stock for a fresh, serialized workload without aborts."""
    if not events or census is None:
        raise ValueError("missing publication or page census evidence")
    block_bytes = census["block_bytes"]
    available = 0
    reused_total = retired_total = appended_total = pool_wal = 0
    previous_bytes = 0
    for event in events:
        reused = event["posting_pages_reused"]
        retired = event["posting_pages_retired"]
        appended = event["new_pages"]
        if not 0 <= reused <= available or min(retired, appended) < 0:
            raise ValueError(f"invalid recycle ledger at generation {event['generation']}")
        if event["index_bytes"] - previous_bytes < appended * block_bytes:
            raise ValueError(f"index extent and append count disagree at {event['generation']}")
        available += retired - reused
        reused_total += reused
        retired_total += retired
        appended_total += appended
        pool_wal += event["posting_pool_wal_bytes"]
        previous_bytes = event["index_bytes"]
    categorized = sum(count for key, count in census.items() if key.endswith("_pages") and key != "main_pages")
    if (categorized != census["main_pages"] or census["reusable_pages"] != available
            or census["pending_retired_pages"] != 0 or census["generation"] != events[-1]["generation"]
            or census["main_pages"] * block_bytes < previous_bytes):
        raise ValueError("page census does not reconcile with committed ledger")
    return {"reused_posting_pages": reused_total, "retired_posting_pages": retired_total,
            "appended_publication_pages": appended_total, "remaining_reusable_pages": available,
            "posting_pool_wal_lsn_bytes": pool_wal, "final_census": census}
