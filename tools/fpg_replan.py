"""Re-plan the F-PG primary from wave 1's measured per-batch times (execution only; 8 December 2026).

    python3 -I fpg_replan.py A10_DIR STATUS.json OUTPUT.json [--now-hours H]

STATUS.json: one record per wave-1 job (job, wl, arm, set, first, last, q, state, exit, walltime, eval=[[batch,
seconds]...]). Per cell, the measured evaluated-batch seconds e(b) (maintenance + all requests of batch b, as the
runner logs them) are fitted as e(b) = a + c*b by least squares (c >= 0; one point: constant). A running window is
projected batch by batch and is cut at 24 h of wall time (its completed batches are admitted; the batch in progress is
not). Batches a cell still needs: those after its last completed or projected-completed batch (failed W2 cells: from
the failed batch). Replay before a resumed window costs the per-batch maintenance m(b) of the arm's 1M timing run
(non-request wall at that batch; the CLI arms include training). Remaining batches are packed greedily into windows
with 1.5 x (replay of the prefix + evaluated batches) <= 24 h; a batch that cannot fit alone is split into the fewest
equal query parts that fit. W2 cells use their own W2 measurements. Output: every planned job with its projection,
node-hours (x1 and x1.5) and a per-arm summary.
"""
import argparse
import collections
import glob
import json
import math

CAP, SAFE = 24 * 3600, 1.5


def fit(points):
    if not points:
        return None
    if len(points) == 1:
        return points[0][1], 0.0
    n = len(points)
    mx = sum(b for b, _ in points) / n
    my = sum(s for _, s in points) / n
    sxx = sum((b - mx) ** 2 for b, _ in points)
    c = max(0.0, sum((b - mx) * (s - my) for b, s in points) / sxx) if sxx else 0.0
    return my - c * mx, c


def maintenance(a10, arm):
    """m(b): non-request wall seconds per batch in the arm's 1M timing run (W1)."""
    (d,) = glob.glob(f"{a10}/fpg-primary-W1-{arm}-val-b0-20-*")
    wall, req = {}, collections.Counter()
    for line in open(f"{d}/run/W1/runtime.jsonl"):
        r = json.loads(line)
        wall[r["batch"]] = r["wall_seconds"]
    for line in open(f"{d}/run/W1/rows.jsonl"):
        r = json.loads(line)
        req[r["batch"]] += r["elapsed_ns"] / 1e9
    return {b: max(wall[b] - req[b], 0.0) for b in wall}


def hms(text):
    h, m, s = (int(x) for x in text.split(":"))
    return h * 3600 + m * 60 + s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a10")
    ap.add_argument("status")
    ap.add_argument("output")
    a = ap.parse_args()
    status = json.load(open(a.status))
    maint = {arm: maintenance(a.a10, arm) for arm in {r["arm"] for r in status}}
    cells, plan = [], []
    for r in status:
        done = [(b, s) for b, s in r.get("eval", [])]
        model = fit(done)
        e = (lambda b, m=model: m[0] + m[1] * b) if model else None
        completed = [b for b, _ in done]
        state = r["state"]
        cut = None
        if state == "R":  # project the running window and cut it at 24 h
            elapsed = hms(r["walltime"]) if r["walltime"] else 0
            spent = sum(s for _, s in done)
            t, b = spent, (max(completed) + 1 if completed else r["first"])
            while b <= r["last"] and t + e(b) <= CAP:
                t += e(b)
                completed.append(b)
                b += 1
            cut = b if b <= r["last"] else None
        elif r["exit"] not in ("0", None):  # failed (W2 gate): resume from the failed batch
            cut = (max(completed) + 1) if completed else r["first"]
        last_done = max(completed) if completed else r["first"] - 1
        cells.append({**{k: r[k] for k in ("job", "wl", "arm", "set", "first", "last", "state", "exit")},
                      "measured_batches": len(done), "fit": model, "completed_or_projected": completed,
                      "cut_or_failed_at": cut})
        need_from = last_done + 1
        if need_from > 20:
            continue
        m = maint[r["arm"]]
        batches = list(range(need_from, 21))
        i = 0
        while i < len(batches):
            first = batches[i]
            replay = sum(m.get(x, 0.0) for x in range(first))
            t, j = replay, i
            while j < len(batches) and SAFE * (t + e(batches[j])) <= CAP:
                t += e(batches[j])
                j += 1
            if j > i:
                plan.append({"wl": r["wl"], "arm": r["arm"], "set": r["set"], "first": first,
                             "last": batches[j - 1], "parts": 1, "projected_h": t / 3600})
                i = j
                continue
            eb = e(first)
            room = CAP / SAFE - replay
            if room <= 0:
                plan.append({"wl": r["wl"], "arm": r["arm"], "set": r["set"], "first": first, "last": first,
                             "parts": None, "projected_h": None, "infeasible": "replay alone exceeds 24 h"})
                i += 1
                continue
            parts = math.ceil(eb / room)
            plan.append({"wl": r["wl"], "arm": r["arm"], "set": r["set"], "first": first, "last": first,
                         "parts": parts, "projected_h": (replay + eb / parts) / 3600})
            i += 1
    jobs = sum(p["parts"] or 0 for p in plan)
    hours = sum((p["projected_h"] or 0) * (p["parts"] or 0) for p in plan)
    per_arm = collections.Counter()
    for p in plan:
        per_arm[p["arm"]] += (p["projected_h"] or 0) * (p["parts"] or 0)
    out = {"cells": cells, "plan": plan, "jobs": jobs, "node_hours_x1": round(hours),
           "node_hours_x1_5": round(hours * SAFE), "per_arm_node_hours": {k: round(v) for k, v in per_arm.items()},
           "infeasible": [p for p in plan if p.get("infeasible")]}
    json.dump(out, open(a.output, "x"), indent=1)
    print(json.dumps({k: out[k] for k in ("jobs", "node_hours_x1", "node_hours_x1_5", "per_arm_node_hours")}))
    print("infeasible:", len(out["infeasible"]))


if __name__ == "__main__":
    main()
