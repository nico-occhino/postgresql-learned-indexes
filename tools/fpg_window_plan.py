"""F-PG 1M primary window plan (FPG_1M_WINDOW_PLAN_2026-12-07.md) as an explicit job list.

    python3 -I fpg_window_plan.py A10_DIR OUTPUT.json

Reads the six 1M timing runs (fpg-primary-W1-<arm>-val-b0-20-*) and the completed 100K rehearsal directories
(fpg-rehearsal-W1-*) under A10_DIR. Per batch b of an arm's timing run: p(b) = summed request seconds of its rows plus
DLI-best's non-request wall at b (oracle allowance), m(b) = wall(b) - p(b) floored at 0. W1 cell s: cost(b) = m(b) +
r(s)*1000/64*p(b), r(s) = the arm's 100K cost of s relative to ind_1 (wall ratio for single-set jobs; request-time
share for paired jobs). W2 cell s: cost(b) = 1000/64 x the arm's largest 100K batch wall for s. Windows are packed
greedily at batch boundaries with 1.5 x (prefix replay sum m + evaluated cost) <= 24 h; a single batch that does not
fit is split into the fewest equal test-query parts that fit (author decision, 7 December 2026).
"""
import collections
import glob
import json
import math
import os
import sys

F, SAFE, CAP = 1000 / 64, 1.5, 24 * 3600
ARMS = ["e1", "dli_best", "hnsw", "ivfflat", "cli", "ccli"]
SETS_W1 = ["ind_1", "ind_0.3", "ind_0.1", "ind_0.03", "ind_0.01", "ind_0.003", "cor_0.1", "cor_0.01"]
SETS_W2 = SETS_W1[:5]


def per_batch(run):
    wall, req = {}, collections.Counter()
    for line in open(run + "runtime.jsonl"):
        r = json.loads(line)
        wall[r["batch"]] = r["wall_seconds"]
    for line in open(run + "rows.jsonl"):
        r = json.loads(line)
        req[r["batch"]] += r["elapsed_ns"] / 1e9
    return wall, req


def rehearsal(a10):
    out = collections.defaultdict(dict)
    for d in glob.glob(a10 + "/fpg-rehearsal-W1-*"):
        if not os.path.exists(d + "/run/driver_complete.json"):
            continue
        arm, run = os.path.basename(d).split("-")[3], d + "/run/W1/"
        rt = [json.loads(line)["wall_seconds"] for line in open(run + "runtime.jsonl")]
        req = collections.Counter()
        for line in open(run + "rows.jsonl"):
            r = json.loads(line)
            req[r["set"]] += r["elapsed_ns"]
        total = sum(req.values())
        for s, e in req.items():
            out[arm][s.removeprefix("val_")] = (sum(rt) * e / total, max(rt) * e / total)
    return out


def pack(cost, m):
    jobs, a, n = [], 0, len(cost)
    while a < n:
        replay = sum(m[:a]) * SAFE
        t, b = replay, a
        while b < n and t + SAFE * cost[b] <= CAP:
            t += SAFE * cost[b]
            b += 1
        if b > a:
            jobs.append({"first": a, "last": b - 1, "parts": 1, "projected_h": t / 3600})
            a = b
            continue
        query = cost[a] - m[a]
        parts = math.ceil(SAFE * query / (CAP - SAFE * (replay / SAFE + m[a])))
        if parts > 1000 or CAP - SAFE * (replay / SAFE + m[a]) <= 0:
            raise SystemExit(f"batch {a} cannot fit in 24 h even split by query")
        jobs.append({"first": a, "last": a, "parts": parts,
                     "projected_h": SAFE * (replay / SAFE + m[a] + query / parts) / 3600})
        a += 1
    return jobs


def main():
    a10, output = sys.argv[1], sys.argv[2]
    timing = {}
    for arm in ARMS:
        (d,) = glob.glob(f"{a10}/fpg-primary-W1-{arm}-val-b0-20-*")
        timing[arm] = per_batch(d + "/run/W1/")
    wd, ed = timing["dli_best"]
    oracle = {b: wd[b] - ed[b] for b in wd}
    reh = rehearsal(a10)
    jobs = []
    for arm in ARMS:
        wall, req = timing[arm]
        batches = sorted(wall)
        p = {b: req[b] + oracle[b] for b in batches}
        m = [max(wall[b] - p[b], 0.0) for b in batches]
        for wl, sets in (("W1", SETS_W1), ("W2", SETS_W2)):
            for s in sets:
                if wl == "W1":
                    r = reh[arm][s][0] / reh[arm]["ind_1"][0]
                    cost = [m[i] + r * F * p[b] for i, b in enumerate(batches)]
                else:
                    cost = [F * reh[arm][s][1]] * len(batches)
                for w in pack(cost, m):
                    for k in range(w["parts"]):
                        q = "" if w["parts"] == 1 else f"{k * 1000 // w['parts']}-{(k + 1) * 1000 // w['parts']}"
                        jobs.append({"workload": wl, "arm": arm, "set": "test_" + s, "first": w["first"],
                                     "last": w["last"], "qrange": q, "projected_h": round(w["projected_h"], 2)})
    with open(output, "x") as f:
        json.dump({"jobs": jobs, "count": len(jobs),
                   "projected_node_hours_x1.5": round(sum(j["projected_h"] for j in jobs), 1)}, f, indent=1)
        f.write("\n")
    print(len(jobs), "jobs")


if __name__ == "__main__":
    main()
