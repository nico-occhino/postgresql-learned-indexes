"""F-PG rehearsal verdict (validation only): checksums, grid bracketing of mean G1 recall 0.90, job runtimes."""
import glob, json, os, subprocess, sys
from collections import defaultdict
A = sys.argv[1]
out = {"jobs": [], "cells": {}}
for d in sorted(glob.glob(A + "/fpg-rehearsal-W*")):
    run = d + "/run"
    name = os.path.basename(d).replace(".pbs-m1.metacentrum.cz", "")
    if not os.path.exists(run + "/driver_complete.json"):
        continue
    ok = subprocess.run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=d, capture_output=True).returncode == 0
    wall = 0.0
    for wl in glob.glob(run + "/W*"):
        for l in open(wl + "/runtime.jsonl"):
            wall += json.loads(l)["wall_seconds"]
        acc = defaultdict(lambda: [0, 0])
        cov = defaultdict(lambda: [0, 0, 0])
        for l in open(wl + "/rows.jsonl"):
            r = json.loads(l)
            a = acc[(r["workload"], r["arm"], r["set"], r["batch"], r["budget"])]
            a[0] += r["recall30_g1"]; a[1] += r["k_eff"]
        for l in open(wl + "/coverage.jsonl"):
            r = json.loads(l)
            c = cov[(r["workload"], r["arm"], r["set"])]
            c[0] += 1; c[1] += (not r["pass"]); c[2] += len(r["missing_gold_ids"])
        cells = defaultdict(dict)
        for (w, arm, s, b, k), (h, n) in acc.items():
            cells[(w, arm, s)].setdefault(b, {})[k] = h / n if n else None
        for key, batches in cells.items():
            below = above = notreached = 0
            for b, grid in batches.items():
                knobs = sorted(grid)
                rec = [grid[k] for k in knobs]
                if rec[0] >= 0.90: above += 1          # lowest knob already reaches 0.90 (grid starts too high)
                elif rec[-1] < 0.90: notreached += 1   # highest knob does not reach 0.90
                else: below += 1                        # bracketed
            c = cov[key]
            out["cells"]["/".join(key)] = {"batches": len(batches), "bracketed": below,
                "first_knob_already_0.90": above, "not_reached": notreached,
                "coverage_queries": c[0], "coverage_misses": c[1], "missing_ids": c[2]}
    out["jobs"].append({"job": name, "checksums_ok": ok, "wall_hours": round(wall / 3600, 2)})
json.dump(out, sys.stdout, indent=1)
