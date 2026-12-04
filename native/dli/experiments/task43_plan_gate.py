"""Plan evidence checks for Task 4.3; row counts are not vector-work counts."""


def nodes(plan):
    if not isinstance(plan, dict) or "Node Type" not in plan:
        raise ValueError("invalid EXPLAIN JSON plan")
    yield plan
    for child in plan.get("Plans", []):
        yield from nodes(child)


def require_plan(explain, *, index_name=None, relation=None):
    """Enforce an actual named scan; callers must separately obtain scored work."""
    if not isinstance(explain, list) or len(explain) != 1 or "Plan" not in explain[0]:
        raise ValueError("expected EXPLAIN (ANALYZE, FORMAT JSON)")
    records = list(nodes(explain[0]["Plan"]))
    if any("Actual Rows" not in p for p in records):
        raise ValueError("plan lacks execution evidence")
    if index_name is not None:
        matches = [p for p in records if p["Node Type"] in ("Index Scan", "Index Only Scan")
                   and p.get("Index Name") == index_name]
        if len(matches) != 1:
            raise ValueError("named ANN index scan not used exactly once")
        return {"mode": "ann", "index": index_name, "node_type": matches[0]["Node Type"]}
    if relation is None:
        raise ValueError("exact relation must be named")
    matches = [p for p in records if p["Node Type"] == "Seq Scan"
               and p.get("Relation Name") == relation]
    if len(matches) != 1:
        raise ValueError("named sequential exact scan not used exactly once")
    # Bitmap, index and custom scans can conceal ANN work in an alleged exact path.
    if any(p["Node Type"] in ("Index Scan", "Index Only Scan", "Bitmap Index Scan", "Custom Scan")
           for p in records):
        raise ValueError("exact plan contains an index or custom scan")
    return {"mode": "exact", "relation": relation, "node_type": "Seq Scan"}
