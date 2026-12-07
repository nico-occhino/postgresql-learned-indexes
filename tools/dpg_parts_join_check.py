"""Parts (0-3, 3-6) must join into the uninterrupted run (0-6): rows and oracle, timing fields excluded."""
import json, sys
L, tag = sys.argv[1], sys.argv[2]
def load(arm, part, name):
    return [json.loads(l) for l in open(f"{L}/out-{tag}-{arm}-{part}/{name}.jsonl")]
def shape(plan):
    """Plan structure without run-dependent figures (times, buffers, row estimates)."""
    if isinstance(plan, list):
        return [shape(x) for x in plan]
    if isinstance(plan, dict):
        return {k: shape(v) for k, v in plan.items() if k in ("Plan", "Plans", "Node Type", "Index Name",
                                                                "Relation Name", "Sort Key", "Actual Rows")}
    return plan
def strip(r):
    r = {k: v for k, v in r.items() if not k.endswith("_ns")}
    if "shards" in r and isinstance(r["shards"], list) and r["shards"] and isinstance(r["shards"][0], dict):
        r["shards"] = [{**x, "plan": shape(x.get("plan"))} for x in r["shards"]]
    return r
key = lambda r: (r["batch"], r["query"], r.get("budget", -1))
ok = True
for arm in ("dli_best", "hnsw"):
    for name in ("rows", "oracle"):
        full = sorted(map(strip, load(arm, "0-6", name)), key=key)
        joined = sorted(map(strip, load(arm, "0-3", name) + load(arm, "3-6", name)), key=key)
        diff = [(a, b) for a, b in zip(full, joined) if a != b]
        same = len(full) == len(joined) and not diff
        ok &= same
        print(arm, name, len(full), len(joined), "EQUAL" if same else f"DIFFER ({len(diff)})")
        for a, b in diff[:2]:
            print("  full ", {k: a[k] for k in a if a[k] != b.get(k)})
            print("  parts", {k: b[k] for k in b if b[k] != a.get(k)})
    for part in ("0-6", "0-3", "3-6"):
        g = json.load(open(f"{L}/out-{tag}-{arm}-{part}/gates.json"))
        q = sorted({r["query"] for r in load(arm, part, "rows")})
        audited = sorted({r["query"] for r in load(arm, part, "plans")})
        print(f"  {part}: pass={g['pass']} queries={q} plan-audit queries={audited} counts={g['counts']}")
print("ALL EQUAL" if ok else "MISMATCH")
