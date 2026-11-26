"""Validate a fresh Shift replay and report query work and policy recovery."""
from collections import defaultdict
import argparse
import json
from pathlib import Path
import statistics

import numpy as np

from native.dli.experiments.analyze_r3_replication import read_rows
from native.dli.experiments.r3_validation import LATE_BUDGETS, first_crossing, id_digest, load_plan, paired_batch_difference, recall
from native.dli.experiments.run_native300k import INDEX, scan_names
from native.dli.experiments.run_shift_imbalance import ARMS, WINDOWS


def validate(plan_root, directory, window=None):
    plan = load_plan(plan_root, None)
    first, last = window or (0, len(plan["batches"]) - 1)
    batches = {batch["index"]:batch for batch in plan["batches"][:last + 1]}
    measured = list(range(first, last + 1))
    result_keys = {(a,b) for a in ARMS for b in measured}
    arms_batches = {(a,b) for a in ARMS for b in batches}
    expected_paths = {"default","exact","full",*LATE_BUDGETS}
    gold, live, counts = {}, {}, {}
    for b, batch in batches.items():
        inserts = np.fromfile(plan_root / f"batch_{b:02d}" / "insert.u32", "<u4")
        if batch["deletes"] or len(inserts) != batch["inserts"]:
            raise ValueError("policy plan is not the expected append-only Shift stream")
        live[b] = set(inserts.tolist()).union(live.get(b - 1, ()))
        if len(live[b]) != batch["live_count"] or id_digest(live[b]) != batch["live_sha256"]:
            raise ValueError("independently rebuilt live-set digest differs")
        for panel in ("mq","mq_val"):
            entry = batch["sets"][panel]
            counts[b,panel] = entry["n"]
            gold[b,panel] = np.fromfile(plan_root/entry["gold"],"<u8").reshape(-1,30)
    ledger = set()
    maintenance = defaultdict(float)
    for row in read_rows(directory/"batches.jsonl"):
        arm,b = row["arm"],row["batch"]
        key = arm,b
        if (key not in arms_batches or key in ledger or row["live_count"] != len(live[b]) or
                row["live_sha256"] != batches[b]["live_sha256"]):
            raise ValueError("unexpected or duplicate policy ledger")
        ledger.add(key)
        maintenance[arm] += row["maintenance_and_build_s"]
    if ledger != arms_batches:
        raise ValueError("incomplete policy ledgers")

    plans = defaultdict(set)
    for row in read_rows(directory/"plans.jsonl"):
        key = row["arm"],row["batch"]
        setting = row["setting"]
        if key not in result_keys or setting in plans[key] or setting not in expected_paths:
            raise ValueError("unexpected or duplicate policy plan")
        if setting != "default":
            expected = {("Seq Scan",None)} if setting == "exact" else {("Index Scan",INDEX)}
            if scan_names(row["plan"]) != expected:
                raise ValueError("wrong policy execution plan")
        plans[key].add(setting)
    if any(plans[key] != expected_paths for key in result_keys):
        raise ValueError("incomplete policy plans")

    known = defaultdict(dict)
    for row in read_rows(directory/"known.jsonl"):
        arm,b,panel,query,kind = (row[k] for k in ("arm","batch","panel","query","setting"))
        if (arm,b) not in result_keys or kind not in ("exact","full"):
            raise ValueError("invalid policy known-answer scope")
        target = gold[b,panel][query].tolist()
        actual = row["ids"]
        key = arm,b,panel,kind
        if (query in known[key] or len(actual) != 30 or len(set(actual)) != 30 or not set(actual) <= live[b] or row["gold"] != target
                or row["recall"] != recall(actual,target)):
            raise ValueError("bad policy known-answer IDs")
        known[key][query] = row["recall"],row["exact_tie"]
    for arm,b in result_keys:
        for panel in ("mq","mq_val"):
            for kind in ("exact","full"):
                rows = known[arm,b,panel,kind]
                if set(rows) != set(range(counts[b,panel])):
                    raise ValueError("incomplete policy known-answer grid")
                raw = [x for x,_ in rows.values()]
                retained = [x for x,tied in rows.values() if not tied]
                if (not retained or statistics.mean(retained)<.995 or
                        (statistics.mean(raw)<.995 and any(x<1.0 for x in retained))):
                    raise ValueError("policy known-answer gate failed")

    results = defaultdict(dict)
    for row in read_rows(directory/"rows.jsonl"):
        arm,b,panel,setting,query = (row[k] for k in ("arm","batch","panel","setting","query"))
        group = results[arm,b,panel,setting]
        actual = row["ids"]
        if ((arm,b) not in result_keys or setting not in LATE_BUDGETS or query in group
                or row["fallbacks"] or row["trace_ids"] != actual or row["scored"] > row["posting_slots"]
                or len(actual)!=30 or len(set(actual))!=30 or not set(actual)<=live[b]
                or row["recall"]!=recall(actual,gold[b,panel][query])):
            raise ValueError("bad policy timed capture")
        group[query] = row["recall"],row["scored"]
    for arm,b in result_keys:
        for panel in ("mq","mq_val"):
            for setting in LATE_BUDGETS:
                if set(results[arm,b,panel,setting]) != set(range(counts[b,panel])):
                    raise ValueError("incomplete policy effort grids")

    published = {arm:list(read_rows(directory/f"publications-{arm}.jsonl")) for arm in ARMS}
    schedules = {
        arm:[(row["iteration"],row["generation"],row["target_level"],row["entries"]) for row in events]
        for arm,events in published.items()
    }
    if any(schedule != schedules["e1"] for schedule in schedules.values()):
        raise ValueError("policy arms used different publication schedules")
    decisions = list(read_rows(directory/"decisions.jsonl"))
    if len(decisions) != len(published["trigger"]):
        raise ValueError("incomplete native trigger decisions")
    for decision,event in zip(decisions,published["trigger"],strict=True):
        retrain = decision["target_level"] >= 2 and decision["occupied"] and decision["maximum_bucket"] * decision["allocated_buckets"] >= 8 * decision["live_postings"]
        if (decision["iteration"] != event["iteration"] or decision["target_level"] != event["target_level"]
                or decision["generation"]+1 != event["generation"] or decision["retrain"] != retrain
                or event["model_reused"] != (decision["occupied"] and not retrain)):
            raise ValueError("publication disagrees with policy records")

    paired = {a:np.array([[results[a,b,"mq",50_000][q][0] for q in range(counts[b,"mq"])]
                         for b in measured]) for a in ARMS}
    fit = {a:sum(r["training"]["trainer_wall_seconds"] for r in events if r["training"])
           for a,events in published.items()}
    report = {"batches":len(measured), "window":[first,last], "timed_rows":sum(map(len,results.values())),
              "trainer_wall_s":fit, "maintenance_s":dict(maintenance),
              "triggered_retrains":sum(d["retrain"] for d in decisions),
              "census_decision_s":sum(d["census_and_decision_s"] for d in decisions),
              "mean_recall_at_50k":{a:float(x.mean()) for a,x in paired.items()}}
    report["paired_recall_at_50k"] = {arm: rows.tolist() for arm, rows in paired.items()}
    report["curves"] = []
    for arm in ARMS:
        for batch in measured:
            points = [results[arm,batch,"mq",setting].values() for setting in LATE_BUDGETS]
            recalls = [statistics.mean(r for r,_ in rows) for rows in points]
            work = [statistics.mean(w for _,w in rows) for rows in points]
            crossing, disposition = first_crossing(recalls,work)
            report["curves"].append({"arm":arm,"batch":batch,"budgets":LATE_BUDGETS,"recall":recalls,
                                     "mean_scored":work,"scores_at_90":crossing,"bracket":disposition})
    if len(measured) == 20:
        report["paired_contrasts"] = {}
        draws = np.random.default_rng(20261127).integers(0, paired["e1"].shape[1],
                                                        size=(10_000,paired["e1"].shape[1]))
        for a,b in (("trigger","e1"),("e1r","e1"),("trigger","e1r")):
            delta,limits = paired_batch_difference(paired[a],paired[b],seed=20261127)
            shared = (paired[a]-paired[b]).mean(axis=0)[draws].mean(axis=1)
            report["paired_contrasts"][f"{a}_minus_{b}"] = {
                "recall_delta":delta,"ci95":limits,"shared_query_ci95":np.percentile(shared,[2.5,97.5]).tolist(),
            }
        e1r_gain = report["paired_contrasts"]["e1r_minus_e1"]["recall_delta"]
        trigger_gain = report["paired_contrasts"]["trigger_minus_e1"]
        recovery = trigger_gain["recall_delta"] / e1r_gain if e1r_gain > 0 else None
        report["recovered_fraction"] = recovery
        report["train_time_fraction"] = fit["trigger"] / fit["e1r"]
        report["quality_criterion_pass"] = (recovery is not None and recovery >= .5 and trigger_gain["ci95"][0] > 0
                                             and report["train_time_fraction"] <= .5)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan",type=Path)
    parser.add_argument("replay",type=Path)
    args = parser.parse_args()
    scope = json.loads((args.replay / "scope.json").read_text())
    window = tuple(scope["window"])
    if not (args.replay / "COMPLETE").is_file() or (
        not scope["fixture"] and window not in WINDOWS
    ):
        raise ValueError("incomplete or unexpected replay scope")
    print(json.dumps(validate(args.plan,args.replay,window),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
