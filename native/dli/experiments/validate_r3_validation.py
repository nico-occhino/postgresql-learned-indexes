"""Independently reconcile the R3 validation grid and report target brackets."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics

import numpy as np

from native.dli.experiments.r3_primary_spec import validate_scope
from native.dli.experiments.run_native300k import scan_names
from native.dli.experiments.r3_validation import INDEXES, id_digest, load_plan, CONTROLS, LATE_BUDGETS, PANELS, effort_grid, first_crossing, recall


def read(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def validate_bucket_artifacts(directory, measured, panels, curves, batches):
    censuses = {}
    for row in read(directory / "bucket_census.jsonl"):
        key = row["arm"], row["batch"]
        if key in censuses or key not in measured or row["generation"] != batches[key]["census"]["generation"]:
            raise ValueError("wrong bucket census generation")
        counts = {(0, 0): (row["buffer_slots"], row["buffer_live"])}
        for level in row["levels"]:
            buckets = level["buckets"]
            live = [b["live"] for b in buckets]
            if (not live or not sum(live) or level["max_over_mean"] != max(live)*len(live)/sum(live)
                    or [b["bucket"] for b in buckets] != list(range(len(buckets)))):
                raise ValueError("invalid allocated-bucket census")
            for b in buckets:
                point = (level["level"], b["bucket"])
                if point in counts or not 0 <= b["live"] <= b["slots"]:
                    raise ValueError("invalid bucket count")
                counts[point] = b["slots"], b["live"]
        if sum(c[1] for c in counts.values()) != measured[key]["live_count"]:
            raise ValueError("bucket census does not cover the live set")
        censuses[key] = row["generation"], counts
    if censuses.keys() != measured.keys():
        raise ValueError("missing bucket census")
    checked = set()
    for row in read(directory / "bucket_selections.jsonl"):
        key = row["arm"], row["batch"]
        panel, query = row["panel"], row["query"]
        generation, counts = censuses[key]
        identity = (*key, panel, query)
        expected = curves[(*key, panel, 50_000)][query]
        selected = [(level, bucket) for level, bucket, _ in row["selected"]]
        slots = sum(count for _, _, count in row["selected"])
        scored = sum(counts[point][1] for point in selected)
        if (identity in checked or generation != row["generation"] or len(set(selected)) != len(selected)
                or any(count <= 0 or counts[level, bucket][0] != count for level, bucket, count in row["selected"])
                or slots != expected["posting_slots"] or scored != expected["scored"] or scored != row["scored"]):
            raise ValueError("invalid bucket purchase evidence")
        checked.add(identity)
    if len(checked) != sum(batch["sets"][panel]["n"] for batch in measured.values() for panel in panels):
        raise ValueError("incomplete bucket purchases")
    return len(checked)


def validate_cleanup_audits(directory, plan, arms, snapshots, expected):
    required = {(arm, batch["index"]) for arm in arms if arm not in CONTROLS
                for batch in plan["batches"][:snapshots] if batch["deletes"]}
    audits = {}
    for row in read(directory / "cleanup.jsonl"):
        key = row["arm"], row["batch"]
        if key in audits or key not in required:
            raise ValueError("unexpected or duplicate cleanup audit")
        live = expected[key]["live_count"]
        first = row["postings_after_first_vacuum"]
        if (row["heap_live"] != live or row["postings_after_cleanup"] != live
                or row["vacuum_retried"] != (first > live)
                or not isinstance(row["retry_seconds"], (int, float)) or row["retry_seconds"] < 0):
            raise ValueError("cleanup audit failed parity or retry rule")
        audits[key] = row
    if set(audits) != required:
        raise ValueError("missing cleanup audit")



def validate(directory, plan, arms, snapshots, *, late_timing=False, primary_window=None, primary_panel=None, plan_dir=None):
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

    if scenario == "constant_r":
        validate_cleanup_audits(directory, plan, arms, snapshots, expected)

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
    live_by_batch, gold_by_panel, plans = {}, {}, {}
    if primary_window:
        panels = validate_scope(plan, arms, snapshots, primary_window, primary_panel)
        measured = {key: batch for key, batch in expected.items() if key[1] >= primary_window[0]}
        live = set()
        for batch in plan["batches"][:snapshots]:
            index = batch["index"]
            folder = plan_dir / f"batch_{index:02d}"
            live.update(map(int, np.fromfile(folder / "insert.u32", "<u4")))
            live.difference_update(map(int, np.fromfile(folder / "delete.u32", "<u4")))
            if len(live) != batch["live_count"] or id_digest(live) != batch["live_sha256"]:
                raise ValueError(f"independent live ledger differs at batch {index}")
            if index >= primary_window[0]:
                live_by_batch[index] = live.copy()
                for panel in panels:
                    path = plan_dir / batch["sets"][panel]["gold"]
                    gold_by_panel[index, panel] = np.fromfile(path, "<u8").reshape(-1, 30)
        for row in read(directory / "plans.jsonl"):
            key = row["arm"], row["batch"], row["setting"]
            if key[:2] not in measured or key in plans:
                raise ValueError(f"unexpected or duplicate plan {key}")
            plans[key] = scan_names(row["plan"])

    def check_evidence(row, panel):
        if primary_window:
            ids = row["ids"]
            if len(ids) != 30 or len(set(ids)) != 30 or not live_by_batch[row["batch"]].issuperset(ids):
                raise ValueError("archived result is not a valid top-30 on its live set")
            return gold_by_panel[row["batch"], panel][row["query"]].tolist()
    known = {}
    for row in read(directory / "known.jsonl"):
        key = row["arm"], row["batch"]
        name = row["panel"]
        identity = (*key, row["setting"], name, row["query"])
        count = measured[key]["sets"][name]["n"]
        if (identity in known or name not in panels or not 0 <= row["query"] < count
                or row["recall"] != recall(row["ids"], row["gold"])):
            raise ValueError(f"invalid known answer {identity}")
        truth = check_evidence(row, name)
        if truth is not None and truth != row["gold"]:
            raise ValueError(f"known-answer gold differs from the pinned payload: {identity}")
        known[identity] = row
    curves = defaultdict(dict)
    for row in read(directory / "rows.jsonl"):
        key = row["arm"], row["batch"]
        panel, query = row["panel"], row["query"]
        if key not in measured or panel not in panels:
            raise ValueError(f"query outside the measured scope: {key}/{panel}")
        gold = row["gold"] if late_timing else known[(*key, "exact", panel, query)]["gold"]
        truth = check_evidence(row, panel)
        if truth is not None and truth != gold:
            raise ValueError(f"wrong timed gold pairing for {key}")
        if primary_window and row["arm"] not in CONTROLS:
            if (row.get("fallbacks") != 0 or row["scored"] > row["posting_slots"]
                    or row["trace_ids"] != row["ids"]):
                raise ValueError("invalid primary trace accounting")
        if row["recall"] != recall(row["ids"], gold):
            raise ValueError(f"recall disagrees with raw IDs for {key}")
        group = curves[(*key, panel, row["setting"])]
        if query in group:
            raise ValueError(f"duplicate query {key}")
        group[query] = row
    outcomes, known_reports, pass_known, pass_brackets = [], [], True, True
    for (arm, batch_num), batch in measured.items():
        temporal = arm not in CONTROLS
        _, grid = effort_grid(arm, plan["rows"], primary=bool(primary_window))
        if late_timing:
            grid = LATE_BUDGETS
        if primary_window:
            configured = {"default", "exact", *grid, *(("full",) if temporal else ())}
            if {key[2] for key in plans if key[:2] == (arm, batch_num)} != configured:
                raise ValueError("incomplete named-plan evidence")
            if plans[arm, batch_num, "exact"] != {("Seq Scan", None)}:
                raise ValueError("primary exact reference used the wrong scan")
            for setting in (*grid, *(("full",) if temporal else ())):
                if plans[arm, batch_num, setting] != {("Index Scan", INDEXES[arm])}:
                    raise ValueError("primary query used the wrong named index")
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
                adjusted = statistics.mean(kept) if kept else None
                pass_known &= adjusted is not None and adjusted >= .995 and (raw >= .995 or bool(primary_window))
                if primary_window:
                    known_reports.append({"arm": arm, "batch": batch_num, "panel": name, "kind": kind,
                                          "raw": raw, "tie_excluded": adjusted, "raw_n": len(rows),
                                          "tie_excluded_n": len(kept),
                                          "tied_query_ids": [r["query"] for r in rows if r["exact_tie"]]})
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
            if primary_window and arm in ("hnsw", "hnsw_m4") and status == "below_range":
                cost, status = work[0], "first_point_upper_bound"
            pass_brackets &= status in ("ok", "first_point_upper_bound")
            outcomes.append({"arm": arm, "batch": batch_num, "panel": name, "grid": grid, "recall": means,
                             "mean_work_or_ms": work, "p50_ms": p50, "p95_ms": p95,
                             "target_cost": cost, "bracket": status,
                             "cost_unit": "scores" if temporal else "ms"})
    report = {"scenario": scenario, "snapshots": snapshots, "arms": arms, "known_answer_pass": pass_known,
              "brackets_pass": pass_brackets, "publications": publications, "curves": outcomes}
    if primary_window:
        report.update(primary_window=primary_window, primary_panel=primary_panel,
                      known_reports=known_reports)
        if scenario == "shift":
            report["bucket_selection_rows"] = validate_bucket_artifacts(directory, measured, panels, curves, batches)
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
    p.add_argument("--primary-window", type=int, nargs=2)
    p.add_argument("--primary-panel")
    p.add_argument("--reference", type=Path)
    args = p.parse_args()
    if args.primary_window and (args.late_timing or args.reference is None or args.plan.name != "plan.json"):
        p.error("primary validation requires the full plan directory and its reference")
    plan = (load_plan(args.plan.parent, args.reference) if args.primary_window
            else json.loads(args.plan.read_text()))
    report = validate(args.directory, plan, args.arms, args.snapshots, late_timing=args.late_timing,
                      primary_window=args.primary_window, primary_panel=args.primary_panel,
                      plan_dir=args.plan.parent)
    print(json.dumps(report, indent=2, allow_nan=False))
    if not report["known_answer_pass"] or (args.require_brackets and not report["brackets_pass"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
