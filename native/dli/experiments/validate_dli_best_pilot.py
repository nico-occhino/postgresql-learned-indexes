"""Independently reconcile fixed pilot ledgers, rank boundary and scored work."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from native.dli.experiments.dli_best_allocation import proportional_control
from native.dli.experiments.r3_validation import PANELS, first_crossing, id_digest
from native.dli.experiments.run_dli_best_pilot import ARMS, GRID
from native.dli.experiments.run_native300k import INDEX, scan_names


def records(root, name):
    with (root / f"{name}.jsonl").open() as stream:
        for line in stream:
            yield json.loads(line)


def index_by(rows, *fields):
    result = {}
    for row in rows:
        key = tuple(row[f] for f in fields)
        if key in result:
            raise ValueError(f"duplicate evidence key {key}")
        result[key] = row
    return result


def overlap(got, gold):
    return len(set(got).intersection(gold)) / 30


def bootstrap_cost(samples, weights):
    curve = weights @ samples[:, :, :2].transpose(1, 0, 2).reshape(32, -1)
    curve = curve.reshape(len(weights), -1, 2)
    recall = np.round(curve[:, :, 0], 14)
    work = curve[:, :, 1]
    above = recall >= .90
    attained = above.any(axis=1) & (recall[:, 0] <= .90)
    index = above.argmax(axis=1)
    row = np.arange(len(weights))
    left, right = (row, np.maximum(index - 1, 0)), (row, index)
    cost = np.full(len(weights), np.nan)
    equal = attained & (recall[right] == .90)
    cost[equal] = work[right][equal]
    interpolate = attained & ~equal
    lo, hi = recall[left][interpolate], recall[right][interpolate]
    a, b = work[left][interpolate], work[right][interpolate]
    cost[interpolate] = a + (.90 - lo) * (b - a) / (hi - lo)
    return cost


def paired_ratio_ci(panel, batches, records):
    rng = np.random.default_rng(20261121)
    n = 10_000
    sums = np.zeros((2, n))
    for batch in range(batches):
        indices = rng.integers(0, 32, size=(n, 32))
        weights = np.zeros((n, 32))
        np.add.at(weights, (np.arange(n)[:, None], indices), 1 / 32)
        pair = []
        for arm in ARMS:
            sample = np.array([[r[1:3] for r in sorted(records[arm, batch, panel, k])]
                               for k in GRID[:-1]])
            pair.append(bootstrap_cost(sample, weights))
        shared = np.isfinite(pair[0]) & np.isfinite(pair[1])
        sums[:, shared] += np.asarray(pair)[:, shared]
    valid = sums[0] > 0
    ci = np.percentile(sums[1, valid] / sums[0, valid], [2.5, 97.5]).tolist() if valid.any() else None
    return {"paired_ci95": ci, "bootstrap_draws_without_shared_attainment": int(n - valid.sum())}


def live_sets(plan_dir, plan, count):
    live = set()
    for batch in plan["batches"][:count]:
        root = plan_dir / f"batch_{batch['index']:02d}"
        for name, mutator in (("insert", live.update), ("delete", live.difference_update)):
            ids = np.fromfile(root / f"{name}.u32", "<u4")
            mutator(ids.tolist())
        if len(live) != batch["live_count"] or id_digest(live) != batch["live_sha256"]:
            raise ValueError("independent live-ID replay failed")
        yield frozenset(live)


def matched_work(pairs):
    costs = [(left[0], right[0]) for left, right in pairs
             if left[0] is not None and right[0] is not None]
    return {
        "jointly_bracketed_batches": len(costs),
        "only_best_attains": sum(l[1] == "not_reached" and r[1] != "not_reached" for l, r in pairs),
        "only_e1_attains": sum(r[1] == "not_reached" and l[1] != "not_reached" for l, r in pairs),
        "e1_above_first_point": sum(l[1] == "below_range" for l, _ in pairs),
        "best_above_first_point": sum(r[1] == "below_range" for _, r in pairs),
        "work_ratio": float(sum(r for _, r in costs) / sum(l for l, _ in costs)) if costs else None,
    }


def validate(root, plan, plan_dir):
    if not (root / "COMPLETE").is_file():
        raise ValueError("incomplete replay")
    scope = json.loads((root / "scope.json").read_text())
    scenario = plan["scenario"]
    count = 1 if scope["rehearsal"] else len(plan["batches"])
    if scope["scenario"] != scenario or scope["snapshots"] != count:
        raise ValueError("invalid pilot scope")
    panels = PANELS[scenario]
    snapshots = index_by(records(root, "snapshots"), "arm", "batch")
    gold = index_by(records(root, "gold"), "arm", "batch", "panel", "query")
    inputs = index_by(records(root, "inputs"), "arm", "batch", "panel", "query")
    plans = index_by(records(root, "plans"), "arm", "batch", "panel", "budget")
    snapshots_expected = {(a, b) for a in ARMS for b in range(count)}
    queries_expected = {(a, b, p, q) for a, b in snapshots_expected for p in panels for q in range(32)}
    plans_expected = {(a, b, p, budget) for a, b in snapshots_expected
                      for p in panels for budget in (*GRID, "exact")}
    if set(snapshots) != snapshots_expected or set(gold) != queries_expected or set(plans) != plans_expected:
        raise ValueError("incomplete ledger, plans or validation panels")
    if set(inputs) != {r for r in queries_expected if r[0] == "best"}:
        raise ValueError("incomplete native allocator inputs")
    for key, snapshot in snapshots.items():
        expected = plan["batches"][key[1]]
        for field in ("live_count", "live_sha256"):
            if snapshot[field] != expected[field]:
                raise ValueError("snapshot identity disagrees with plan")
    for key, r in plans.items():
        expected = {("Seq Scan", None)} if key[-1] == "exact" else {("Index Scan", INDEX)}
        if scan_names(r["plan"]) != expected:
            raise ValueError("unexpected executed query path in pilot")

    live_by_batch = list(live_sets(plan_dir, plan, count))
    seen = set()
    for key, row in gold.items():
        if len(set(row["ids"])) != 30 or not set(row["ids"]) <= live_by_batch[key[1]]:
            raise ValueError("non-live or duplicate exact result")
    panels_by_budget = defaultdict(list)
    for row in records(root, "rows"):
        query = tuple(row[f] for f in ("arm", "batch", "panel", "query"))
        budget = row["budget"]
        key = (*query, budget)
        snap = snapshots[query[:2]]
        reference = gold[query]
        if (query not in queries_expected or budget not in GRID or key in seen
                or len(row["ids"]) > 30 or len(row["ids"]) != len(set(row["ids"]))
                or not set(row["ids"]) <= live_by_batch[query[1]]):
            raise ValueError("invalid or duplicate result row")
        seen.add(key)
        if reference["ids"] != gold[("e1", *query[1:])]["ids"]:
            raise ValueError("same-heap exact order differs between arms")
        if query[0] == "best":
            selected, work = proportional_control(budget, inputs[query]["inputs"], snap["census"])
            if work != row["scored"] or selected != row["buckets"] or sum(b[2] for b in selected) != row["slots"]:
                raise ValueError("proportional work differs from offline control")
        if row["scored"] > row["slots"] or (budget == GRID[-1] and row["scored"] != snap["live_count"]):
            raise ValueError("invalid realized work or incomplete full search")
        panels_by_budget[(*query[:3], budget)].append((
            query[3], overlap(row["ids"], reference["ids"]), row["scored"],
            reference["boundary_tie"], overlap(row["ids"], reference["source_ids"]),
        ))
    if len(seen) != len(queries_expected) * len(GRID):
        raise ValueError("incomplete effort grid")

    gate = True
    batch_panels = []
    matched = defaultdict(list)
    for b in range(count):
        for panel in panels:
            for arm in ARMS:
                stats = [panels_by_budget[arm, b, panel, k] for k in GRID]
                full = stats[-1]
                raw = float(np.mean([r[1] for r in full]))
                kept = [r[1] for r in full if not r[3]]
                adjusted = float(np.mean(kept)) if kept else None
                gate &= raw >= .995 and adjusted is not None and adjusted >= .995
                curve = [(float(np.mean([r[1] for r in items])), float(np.mean([r[2] for r in items])))
                         for items in stats]
                cost, state = first_crossing([r[0] for r in curve[:-1]], [r[1] for r in curve[:-1]])
                matched[panel, b].append((cost, state))
                batch_panels.append({"arm": arm, "batch": b, "panel": panel, "full_raw_recall": raw,
                                     "full_tie_excluded": adjusted, "ties": len(full) - len(kept),
                                     "full_source_gold_recall": float(np.mean([r[4] for r in full])),
                                     "recall_50k": curve[GRID.index(50_000)][0], "work_at_90": cost, "target_state": state,
                                     "curve": list(zip(GRID, curve, strict=True))})
    contrasts = {}
    for panel in panels:
        observed = [pair for (p, _), pair in matched.items() if p == panel]
        contrasts[panel] = {**matched_work(observed), **paired_ratio_ci(panel, count, panels_by_budget)}
    cleanup_stats = {}
    if scope.get("delete_cleanup") == "audited_one_retry":
        cleanup_count = 0
        cleanup = index_by(records(root, "cleanup"), "arm", "batch")
        expected = {(arm, b): plan["batches"][b]["live_count"]
                    for arm in ARMS for b in range(count) if plan["batches"][b]["deletes"]}
        if cleanup.keys() != expected.keys():
            raise ValueError("incomplete audited delete cleanup")
        for key, heap in expected.items():
            row = cleanup[key]
            first = row["postings_after_first_vacuum"]
            if (row["heap_live"] != heap or row["postings_after_cleanup"] != heap
                    or first < heap or row["vacuum_retried"] != (first > heap)
                    or bool(row["vacuum_reports"]) != row["vacuum_retried"]):
                raise ValueError("invalid audited delete cleanup")
            cleanup_count += row["vacuum_retried"]
        cleanup_stats["cleanup_retries"] = cleanup_count
    rebuilds = list(records(root, "vacuum"))
    positions = {key: [sum(bucket["live"] for bucket in level["buckets"])
                       for level in snap["census"]["levels"]] for key, snap in snapshots.items()}
    e1_final, best_final = (positions[arm, count - 1] for arm in ARMS)
    if scope["rehearsal"]:
        mechanism_pass = None
    elif scenario == "constant_r":
        levels = (level for (arm, _), snapshot in snapshots.items() if arm == "best"
                  for level in snapshot["census"]["levels"])
        mechanism_pass = bool(rebuilds) and all(
            5 * sum(b["slots"] - b["live"] for b in level["buckets"]) <= sum(b["slots"] for b in level["buckets"])
            for level in levels)
    else:
        mechanism_pass = bool(e1_final and best_final and best_final[-1] > e1_final[-1]
                              and 4 * sum(best_final[:-1]) <= best_final[-1])
    stop_ratio = any(r["work_ratio"] is not None and r["work_ratio"] > 1.05 for r in contrasts.values())
    return {"scope": scope, "validated_rows": len(seen), "known_answer_pass": bool(gate),
            "mechanism_pass": mechanism_pass, "ratio_stop": stop_ratio,
            "vacuum_publications": len(rebuilds), **cleanup_stats, "e1_final_populations": positions["e1", count - 1],
            "best_final_populations": positions["best", count - 1], "panels": batch_panels,
            "matched_contrasts": contrasts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    report = validate(args.replay, json.loads(args.plan.read_text()), args.plan.parent)
    print(json.dumps(report, indent=2, allow_nan=False))
    if (not report["known_answer_pass"] or report["mechanism_pass"] is False
            or (report["ratio_stop"] and not report["scope"]["rehearsal"])):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
