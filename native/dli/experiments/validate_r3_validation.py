"""Independently reconcile the R3 validation grid and report target brackets."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics

import numpy as np

from native.dli.experiments.r3_validation import BUDGETS, CONTROLS, PANELS, first_crossing, recall


def read(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def validate(directory, plan, arms, snapshots):
    scenario = plan["scenario"]
    expected = {(arm, batch["index"]): batch for arm in arms for batch in plan["batches"][:snapshots]}
    batches = {}
    for row in read(directory / "batches.jsonl"):
        key = row["arm"], row["batch"]
        target = expected[key]
        if key in batches or any(row[k] != target[k] for k in ("live_count", "live_sha256")):
            raise ValueError(f"invalid batch ledger {key}")
        batches[key] = row
    if batches.keys() != expected.keys() or not (directory / "COMPLETE").is_file():
        raise ValueError("incomplete run ledger")

    publications = {}
    for arm in (arm for arm in arms if arm not in CONTROLS):
        active = {}
        trained_occupied = reused_occupied = 0
        events = read(directory / f"publications-{arm}.jsonl")
        for position, event in enumerate(events, 1):
            level = event["target_level"]
            previous = active.get(level)
            training = event["training"]
            digest = event["model_sha256"]
            if not event["published"] or event["iteration"] != position or event["generation"] != position + 1:
                raise ValueError(f"broken publication sequence {arm}/{position}")
            if previous and arm == "e1":
                if not event["model_reused"] or training is not None or previous != digest:
                    raise ValueError(f"occupied E1 destination did not reuse its router at {position}")
                reused_occupied += 1
            else:
                if event["model_reused"] or not training or training["model_sha256"] != digest:
                    raise ValueError(f"training evidence is missing at {arm}/{position}")
                trained_occupied += int(previous is not None)
            active = {k: v for k, v in active.items() if k > level}
            active[level] = digest
        if not events or (arm == "e1r" and not trained_occupied):
            raise ValueError(f"no required publication activity for {arm}")
        publications[arm] = {"count": len(events), "trained_occupied": trained_occupied,
                             "reused_occupied": reused_occupied, "final_router_sha256": active}

    known = {}
    for row in read(directory / "known.jsonl"):
        key = row["arm"], row["batch"]
        name = row["panel"]
        identity = (*key, row["setting"], name, row["query"])
        count = expected[key]["sets"][name]["n"]
        if (identity in known or name not in PANELS[scenario] or not 0 <= row["query"] < count
                or row["recall"] != recall(row["ids"], row["gold"])):
            raise ValueError(f"invalid known answer {identity}")
        known[identity] = row
    curves = defaultdict(dict)
    for row in read(directory / "rows.jsonl"):
        key = row["arm"], row["batch"]
        panel, query = row["panel"], row["query"]
        exact = known[(*key, "exact", panel, query)]
        if row["recall"] != recall(row["ids"], exact["gold"]):
            raise ValueError(f"recall disagrees with raw IDs for {key}")
        group = curves[(*key, panel, row["setting"])]
        if query in group:
            raise ValueError(f"duplicate query {key}")
        group[query] = row
    outcomes, pass_known, pass_brackets = [], True, True
    for (arm, batch_num), batch in expected.items():
        temporal = arm not in CONTROLS
        grid = BUDGETS if temporal else CONTROLS[arm][1]
        for name in PANELS[scenario]:
            n = batch["sets"][name]["n"]
            for kind in ("exact", "full") if temporal else ("exact",):
                rows = [known[(arm, batch_num, kind, name, i)] for i in range(n)]
                raw = statistics.mean(r["recall"] for r in rows)
                kept = [r["recall"] for r in rows if not r["exact_tie"]]
                pass_known &= bool(kept) and min(raw, statistics.mean(kept)) >= .995
            means, work, p50, p95 = [], [], [], []
            for setting in grid:
                group = curves[(arm, batch_num, name, setting)]
                if set(group) != set(range(n)):
                    raise ValueError(f"incomplete grid {arm}/{batch_num}/{name}/{setting}")
                means.append(statistics.mean(q["recall"] for q in group.values()))
                work.append(statistics.mean(q["scored"] if temporal else q["ms"] for q in group.values()))
                median, tail = np.percentile([q["ms"] for q in group.values()], [50, 95]).tolist()
                p50.append(median)
                p95.append(tail)
            cost, status = first_crossing(means, work)
            pass_brackets &= status == "ok"
            outcomes.append({"arm": arm, "batch": batch_num, "panel": name, "grid": grid, "recall": means,
                             "mean_work_or_ms": work, "p50_ms": p50, "p95_ms": p95,
                             "target_cost": cost, "bracket": status,
                             "cost_unit": "scores" if temporal else "ms"})
    return {"scenario": scenario, "snapshots": snapshots, "arms": arms, "known_answer_pass": pass_known,
            "brackets_pass": pass_brackets, "publications": publications, "curves": outcomes}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("--arms", required=True, nargs="+")
    p.add_argument("--snapshots", required=True, type=int)
    p.add_argument("--require-brackets", action="store_true")
    args = p.parse_args()
    report = validate(args.directory, json.loads(args.plan.read_text()), args.arms, args.snapshots)
    print(json.dumps(report, indent=2, allow_nan=False))
    if not report["known_answer_pass"] or (args.require_brackets and not report["brackets_pass"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
