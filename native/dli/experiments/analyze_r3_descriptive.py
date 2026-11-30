"""Analyze the frozen Shift IDS/OOD and Constant-R test panels."""
import argparse
import json
from pathlib import Path

import numpy as np

from native.dli.experiments.analyze_r3_insert_only import collect
from native.dli.experiments.analyze_r3_replication import file_hash, read_rows
from native.dli.experiments.r3_primary_spec import ARMS, WINDOWS
from native.dli.experiments.r3_validation import BUDGETS, LATE_BUDGETS, paired_batch_difference

FIXED_BUDGET = 50_000
QUERY_COUNT = 1000
QDRANT_PINS = {
    "shift": ("25859944.pbs-m1.metacentrum.cz",
              "32395bddbc1f20741a75ed78f6c535d6bc04fdec12702e0175ac374fc2079760"),
    "constant_r": ("25859940.pbs-m1.metacentrum.cz",
                   "1c5941b81d8c32bfefcfc7392011b92119f73359b09bef730516415990045513"),
}


def checked_files(root, manifest, names):
    entries = {}
    for line in (root / manifest).read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.removeprefix("./")
        if name in entries:
            raise ValueError(f"duplicate manifest entry: {name}")
        entries[name] = digest
    for name in names:
        if name not in entries or file_hash(root / name) != entries[name]:
            raise ValueError(f"unverified archive input: {root / name}")


def evidence_windows(archives, scenario, panel):
    windows = {}
    for root in archives:
        checked_files(root, "ARTIFACTS.SHA256", (
            "COMPLETE", "validation.json", "plan/plan.json",
            "replay/batches.jsonl", "replay/rows.jsonl",
        ))
        info = json.loads((root / "validation.json").read_text())
        window = tuple(info["primary_window"])
        if (info["scenario"], info["primary_panel"], tuple(info["arms"])) != (scenario, panel, ARMS[scenario]):
            raise ValueError("wrong scenario, panel or arms")
        if not info["known_answer_pass"] or window in windows:
            raise ValueError("failed known-answer gate or duplicate window")
        windows[window] = root
    if set(windows) != set(WINDOWS[scenario]):
        raise ValueError("all frozen windows are required")
    return windows


def verify_shared_plan(root, expected, panel):
    source = root / "plan"
    observed = json.loads((source / "plan.json").read_text())
    for key in ("scenario", "rows", "seed", "batches", "meta", "gold_rule", "files"):
        if observed[key] != expected[key]:
            raise ValueError(f"cross-engine plan differs in {key}")
    # IDS queries vary by snapshot; OOD and Constant-R can share a file.
    # The frozen batch metadata is the authority for each panel's input path.
    filenames = sorted({batch["sets"][panel]["queries"] for batch in expected["batches"]})
    checked_files(root, "ARTIFACTS.SHA256", [f"plan/{name}" for name in filenames])
    for name in filenames:
        if file_hash(source / name) != expected["files"][name]:
            raise ValueError(f"test panel payload differs from the shared plan: {name}")


def postgres_rows(root, window, arms, panel):
    points = {(arm, batch): [] for arm in arms for batch in range(window[0], window[1] + 1)}
    for row in read_rows(root / "replay" / "rows.jsonl"):
        if row["panel"] == panel:
            key = row["arm"], row["batch"]
            if key not in points or row["scored"] <= 0 or row["fallbacks"] != 0:
                raise ValueError("invalid archived benchmark row")
            points[key].append((row["setting"], row["query"], row["recall"], row["ms"], row["scored"]))
    for key, records in points.items():
        yield key, collect(records, LATE_BUDGETS, QUERY_COUNT)


def qdrant_rows(path, panel):
    table = collect(
        ((row["budget"], row["query"], row["recall30"] / 30, 0, row["scored_total"])
         for row in read_rows(path) if row["set"] == panel and row["policy"] == "mdn_code"
         and row["budget"] in BUDGETS),
        BUDGETS, QUERY_COUNT,
    )
    if not (table[:, :, 2] > 0).all():
        raise ValueError("missing Qdrant scored-work samples")
    return table


def summarize(table, budgets, *, latency):
    return [{
        "budget": budget,
        "recall_at_30": float(point[:, 0].mean()),
        "mean_scored": float(point[:, 2].mean()),
        **({"latency_ms_p50_p95_p99": np.percentile(point[:, 1], (50, 95, 99)).tolist()} if latency else {}),
    } for budget, point in zip(budgets, table, strict=True)]


def contrast(left, right):
    center, interval = paired_batch_difference(left, right, seed=20261121, resamples=10_000)
    return {"mean": center, "ci95": interval}


def analyze(archives, qdrant_root, scenario, panel):
    arms = ARMS[scenario]
    batches = range(WINDOWS[scenario][-1][-1] + 1)
    sources = {arm: f"{scenario}-{arm.upper()}" for arm in arms}
    qplan = f"plans/{scenario}/plan.json"
    completion = json.loads((qdrant_root / "COMPLETE.json").read_text())
    job, plan_sha = QDRANT_PINS[scenario]
    if ((completion["status"], completion["scenario"], completion["job"]) != ("complete", scenario, job)
            or file_hash(qdrant_root / qplan) != plan_sha):
        raise ValueError("Qdrant reference differs from the frozen source")
    checked_files(qdrant_root, "SHA256SUMS", [
        qplan,
        *(f"{source}/batch_{b:02d}/rows.jsonl" for source in sources.values() for b in batches),
    ])
    expectation = json.loads((qdrant_root / qplan).read_text())
    pg, ledger = {}, {}
    for window, root in evidence_windows(archives, scenario, panel).items():
        verify_shared_plan(root, expectation, panel)
        pg.update(postgres_rows(root, window, arms, panel))
        for row in read_rows(root / "replay" / "batches.jsonl"):
            batch = row["batch"]
            if window[0] <= batch <= window[1]:
                key = row["arm"], batch
                if key in ledger or row["live_sha256"] != expectation["batches"][batch]["live_sha256"]:
                    raise ValueError("duplicate or mismatched live ledger")
                ledger[key] = row
    if set(pg) != set(ledger):
        raise ValueError("incomplete PostgreSQL live ledger")
    qd = {(arm, b): qdrant_rows(qdrant_root / source / f"batch_{b:02d}/rows.jsonl", panel)
          for arm, source in sources.items() for b in batches}
    points = [(pg[(arm, b)][LATE_BUDGETS.index(FIXED_BUDGET)],
               qd[(arm, b)][BUDGETS.index(FIXED_BUDGET)]) for arm in arms for b in batches]
    by_arm = {}
    for i, arm in enumerate(arms):
        pairs = points[i * len(batches):(i + 1) * len(batches)]
        by_arm[arm] = {
            "pg_minus_qdrant_recall": contrast([p[:, 0] for p, _ in pairs], [q[:, 0] for _, q in pairs]),
            "pg_minus_qdrant_scored": contrast([p[:, 2] for p, _ in pairs], [q[:, 2] for _, q in pairs]),
        }
    out = {"scenario": scenario, "panel": panel, "descriptive": True, "fixed_budget": FIXED_BUDGET,
           "pg_archives": [root.name for root in archives], "qdrant_archive": qdrant_root.name,
           "paired_cross_engine_at_50k": by_arm,
           "by_snapshot": [{"arm": arm, "batch": b, "postgres": summarize(pg[arm, b], LATE_BUDGETS, latency=True),
                            "qdrant": summarize(qd[arm, b], BUDGETS, latency=False), "postgres_ledger": ledger[arm, b]}
                           for arm in arms for b in batches]}
    if scenario == "shift":
        for engine, data, budgets in (("postgres", pg, LATE_BUDGETS), ("qdrant", qd, BUDGETS)):
            chosen = budgets.index(FIXED_BUDGET)
            out[f"{engine}_e1r_minus_e1_recall"] = contrast(
                [data["e1r", b][chosen, :, 0] for b in batches],
                [data["e1", b][chosen, :, 0] for b in batches],
            )
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", choices=("ids", "ood", "test"), required=True)
    parser.add_argument("--qdrant", type=Path, required=True)
    parser.add_argument("postgres", nargs="+", type=Path)
    args = parser.parse_args()
    scenario = "constant_r" if args.panel == "test" else "shift"
    print(json.dumps(analyze(args.postgres, args.qdrant, scenario, args.panel), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
