"""Compare A13_independent.json with the Qdrant side's A13.json and A13_descriptive.json (1e-9 relative, identical decisions).

    compare_a13.py MINE PEER PEER_DESCRIPTIVE OUT
"""
import json
import sys

mine, peer, desc = (json.load(open(p)) for p in sys.argv[1:4])
n, worst, bad = 0, 0.0, []


def num(label, a, b):
    global n, worst
    n += 1
    if a is None or b is None:
        if a is not b:
            bad.append([label, a, b])
        return
    d = abs(a - b) / max(abs(a), abs(b), 1e-300)
    worst = max(worst, d)
    if d > 1e-9:
        bad.append([label, a, b])


def same(label, a, b):
    global n
    n += 1
    if a != b:
        bad.append([label, a, b])


key = lambda r: (r["X"], r["Y"], r["metric"])
theirs = {key(r): r for r in peer["comparisons"]}
same("rows", sorted(theirs), sorted(key(r) for r in mine["comparisons"]))
for r in mine["comparisons"]:
    p, k = theirs[key(r)], "/".join(key(r))
    num(k + " R", r["R"], p["R"])
    for c in ("ci95", "ci_bonferroni"):
        for i in (0, 1):
            num(f"{k} {c}[{i}]", r[c][i], p[c][i])
    same(k + " batches", r["batches"], p["batches"])
    same(k + " attained", r["attained"], p["attained_both"])
    same(k + " rejected", r["resamples_rejected"], p["resamples_not_reached"])
    if not r["decision"].startswith("exploratory"):
        same(k + " decision", r["decision"], p["decision"])
    for b, v in r["per_batch"].items():
        q = p["per_batch"][b]
        for mine_side, side in (("X", "A"), ("Y", "B")):
            num(f"{k} {b} {mine_side}", v[mine_side], q[side] if side in q else q[mine_side])
            if r["metric"] == "work" and "kind" in str(q):
                kind = q.get(f"kind_{side}", q.get(f"kind_{mine_side}", q.get("kinds")))
                if isinstance(kind, str):
                    same(f"{k} {b} {mine_side} kind", int(b) in r["upper_bound_" + mine_side.lower()], "upper" in kind)
for arm, batches in mine["per_arm"].items():
    for b, v in batches.items():
        q = desc[arm]["per_batch"][b]
        num(f"{arm} {b} W", v["W"], q["W"])
        num(f"{arm} {b} latency", v["L_ns"] / 1e6, q["latency_ms"])
        same(f"{arm} {b} knob", v["grid_point"], q["knob"])
        same(f"{arm} {b} upper", v["upper"], "upper" in q["kind"])
    num(arm + " maintenance", mine["gates"][arm]["mean_maintenance_seconds_1_20"], desc[arm]["maintenance_seconds_per_batch"])
    for m, d, scale in (("W", "mean_W", 1), ("L_ns", "mean_latency_ms", 1e6)):
        num(f"{arm} mean {m}", sum(batches[str(b)][m] for b in (5, 10, 15, 20)) / 4 / scale, desc[arm][d])
out = {"status": "AGREE" if not bad else "DISAGREE", "checks": n, "max_relative": worst, "mismatches": bad}
json.dump(out, open(sys.argv[4], "x"), indent=1)
print(json.dumps({**out, "mismatches": bad[:15]}))
