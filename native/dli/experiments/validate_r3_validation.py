"""Independently reconcile the R3 validation grid and report target brackets."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics

import numpy as np

from native.dli.experiments.r3_validation import CONTROLS, LATE_BUDGETS, PANELS, effort_grid, first_crossing, recall


def read(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def validate(directory, plan, arms, snapshots, *, late_timing=False):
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

    measured = ({(arm, snapshots - 1): expected[(arm, snapshots - 1)] for arm in arms}
                if late_timing else expected)
    panels = ("mq_val",) if late_timing else PANELS[scenario]
    known = {}
    for row in read(directory / "known.jsonl"):
        key = row["arm"], row["batch"]
        name = row["panel"]
        identity = (*key, row["setting"], name, row["query"])
        count = measured[key]["sets"][name]["n"]
        if (identity in known or name not in panels or not 0 <= row["query"] < count
                or row["recall"] != recall(row["ids"], row["gold"])):
            raise ValueError(f"invalid known answer {identity}")
        known[identity] = row
    curves = defaultdict(dict)
    for row in read(directory / "rows.jsonl"):
        key = row["arm"], row["batch"]
        panel, query = row["panel"], row["query"]
        if key not in measured or panel not in panels:
            raise ValueError(f"query outside the measured scope: {key}/{panel}")
        gold = row["gold"] if late_timing else known[(*key, "exact", panel, query)]["gold"]
        if row["recall"] != recall(row["ids"], gold):
            raise ValueError(f"recall disagrees with raw IDs for {key}")
        group = curves[(*key, panel, row["setting"])]
        if query in group:
            raise ValueError(f"duplicate query {key}")
        group[query] = row
    outcomes, pass_known, pass_brackets = [], True, True
    for (arm, batch_num), batch in measured.items():
        temporal = arm not in CONTROLS
        _, grid = effort_grid(arm, plan["rows"])
        if late_timing:
            grid = LATE_BUDGETS
        for name in panels:
            n = batch["sets"][name]["n"]
            for kind in ("exact", "full") if temporal else ("exact",):
                if late_timing:
                    rows = [r for k, r in known.items() if k[:4] == (arm, batch_num, kind, name)]
                    if len(rows) != 1:
                        raise ValueError(f"late timing expected one {kind} check per arm")
                else:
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
    report = {"scenario": scenario, "snapshots": snapshots, "arms": arms, "known_answer_pass": pass_known,
              "brackets_pass": pass_brackets, "publications": publications, "curves": outcomes}
    if late_timing:
        timing = read(directory / "timing.jsonl")
        if {(row["arm"], row["batch"]) for row in timing} != measured.keys() or len(timing) != len(arms):
            raise ValueError("incomplete capture timing")
        for row in timing:
            arm, batch = row["arm"], row["batch"]
            exact, full = ([r for k,r in known.items() if k[:3] == (arm, batch, kind)][0]
                           for kind in ("exact", "full"))
            if exact["query"] != full["query"] or exact["ids"] != full["ids"]:
                raise ValueError("late exhaustive check disagrees with exact SQL")
            timed = [r for k,group in curves.items() if k[:2] == (arm,batch) for r in group.values()]
            row.update(timed_rows=len(timed), timed_server_s=sum(r["ms"] for r in timed)/1000,
                       trace_wall_s=sum(r["trace_wall_s"] for r in timed),
                       exact_wall_s=exact["wall_s"], full_wall_s=full["wall_s"],
                       ingestion_wall_s=sum(r["maintenance_and_build_s"] for (a,_),r in batches.items() if a==arm))
        report["timing"] = timing
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("--arms", required=True, nargs="+")
    p.add_argument("--snapshots", required=True, type=int)
    p.add_argument("--require-brackets", action="store_true")
    p.add_argument("--late-timing", action="store_true")
    args = p.parse_args()
    report = validate(args.directory, json.loads(args.plan.read_text()), args.arms, args.snapshots, late_timing=args.late_timing)
    print(json.dumps(report, indent=2, allow_nan=False))
    if not report["known_answer_pass"] or (args.require_brackets and not report["brackets_pass"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
