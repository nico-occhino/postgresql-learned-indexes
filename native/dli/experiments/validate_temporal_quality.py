"""Independently validate the quality-phase artifacts of a temporal DLI run.

Checks, failing closed on any violation:
* every (cohort query, budget) has exactly one work trace and one timed scan;
* each result has 30 distinct IDs inside the table range;
* timed and traced scans of the same query and budget return identical ordered IDs;
* scored work is at least the requested budget and never decreases with budget
  (whole-bucket greedy selection over a fixed priority order);
* the exact reference used a sequential scan and every budget used the named index
  with zero fallbacks; the default planner choice is reported, not required;
* with official gold, PostgreSQL exact SQL agrees with it on >= 0.99 mean top-30 overlap.
Writes a compact summary (recall, work, latency per budget) to stdout.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np


def read_jsonl(path):
    with Path(path).open() as f:
        return [json.loads(line) for line in f if line.strip()]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nodes(plan):
    yield plan
    for child in plan.get("Plans", []):
        yield from nodes(child)


def scans(plan):
    return {(n["Node Type"], n.get("Index Name")) for n in nodes(plan[0]["Plan"]) if n["Node Type"].endswith("Scan")}


def validate(run, inputs, rows):
    manifest = json.loads((inputs / "quality_manifest.json").read_text())
    budgets = manifest["budgets"]
    sizes = {c["set"]: c["rows"][1] - c["rows"][0] for c in manifest["cohorts"]}
    keys = {(s, i) for s, n in sizes.items() for i in range(n)}
    exact = {(r["set"], r["query"]): r for r in read_jsonl(run / "quality-exact.jsonl")}
    work = read_jsonl(run / "quality-work.jsonl")
    timed = read_jsonl(run / "quality-timed.jsonl")
    plans = read_jsonl(run / "quality-plans.jsonl")
    require(set(exact) == keys and len(exact) == len(keys), "exact reference is incomplete")

    def check_ids(ids, where):
        require(len(ids) == 30 and len(set(ids)) == 30 and min(ids) >= 1 and max(ids) <= rows, f"invalid IDs at {where}")

    for key, r in exact.items():
        check_ids(r["ids"], f"exact {key}")
    by_work, by_timed = {}, {}
    for r in work:
        k = (r["set"], r["query"], r["budget"])
        require(k not in by_work, f"duplicate work trace {k}")
        check_ids(r["ids"], f"work {k}")
        require(r["scored_total"] >= min(r["budget"], rows), f"budget not met at {k}")
        require(0 <= r["plain_scored_upper_bound"] <= r["scored_total"], f"invalid plain bound at {k}")
        by_work[k] = r
    for r in timed:
        k = (r["set"], r["query"], r["budget"])
        require(k not in by_timed, f"duplicate timed scan {k}")
        require(r["ms"] > 0, f"invalid latency at {k}")
        by_timed[k] = r
    expected = {(s, i, b) for (s, i) in keys for b in budgets}
    require(set(by_work) == expected and set(by_timed) == expected, "missing query/budget observations")
    for k in expected:
        require(by_work[k]["ids"] == by_timed[k]["ids"], f"timed and traced scans differ at {k}")
    for s, i in keys:
        scored = [by_work[s, i, b]["scored_total"] for b in sorted(budgets)]
        require(all(a <= b for a, b in zip(scored, scored[1:])), f"work decreases with budget for {s}/{i}")

    kinds = defaultdict(list)
    for p in plans:
        kinds[p["kind"]].append(p)
    require(len(kinds["exact"]) == 1 and scans(kinds["exact"][0]["plan"]) == {("Seq Scan", None)},
            "exact reference plan is not a sequential scan")
    temporal = {p["budget"]: p for p in kinds["temporal"]}
    require(set(temporal) == set(budgets), "missing temporal plan checks")
    for b, p in temporal.items():
        require(scans(p["plan"]) == {("Index Scan", "temporal_idx")} and p["trace"][2] == 0,
                f"temporal plan or fallback check failed at {b}")
    require(len(kinds["default_planner"]) == 1, "missing default planner record")

    report = {"status": "passed", "rows": rows, "budgets": budgets, "queries": len(keys),
              "default_planner_scans": kinds["default_planner"][0]["scans"], "sets": {}}
    for cohort in manifest["cohorts"]:
        s, n = cohort["set"], sizes[cohort["set"]]
        gold = None
        if cohort.get("gold"):
            gold = np.fromfile(inputs / cohort["gold"], "<u8").reshape(n, -1)
            overlap = float(np.mean([len(set(exact[s, i]["ids"]) & set(int(x) for x in gold[i][:30])) / 30
                                     for i in range(n)]))
            require(overlap >= 0.99, f"PostgreSQL exact SQL disagrees with official gold ({overlap:.4f})")
        refs = {"exact_sql": {i: exact[s, i]["ids"] for i in range(n)}}
        if gold is not None:
            refs["official"] = {i: [int(x) for x in gold[i][:30]] for i in range(n)}
        entry = {"exact_ms_p50_p95": np.percentile([exact[s, i]["ms"] for i in range(n)], [50, 95]).tolist(),
                 "budgets": {}}
        if gold is not None:
            entry["pg_exact_vs_official_top30_overlap"] = overlap
        for b in budgets:
            row = {"mean_work": float(np.mean([by_work[s, i, b]["scored_total"] for i in range(n)])),
                   "ms_p50_p95_p99": np.percentile([by_timed[s, i, b]["ms"] for i in range(n)],
                                                   [50, 95, 99]).round(3).tolist()}
            for name, ref in refs.items():
                for k in (10, 30):
                    row[f"recall{k}_{name}"] = float(np.mean(
                        [len(set(by_work[s, i, b]["ids"][:k]) & set(ref[i][:k])) / k for i in range(n)]))
            entry["budgets"][str(b)] = row
        report["sets"][s] = entry
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("run", type=Path)
    p.add_argument("inputs", type=Path)
    p.add_argument("--expected-rows", type=int, required=True)
    a = p.parse_args()
    print(json.dumps(validate(a.run, a.inputs, a.expected_rows), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
