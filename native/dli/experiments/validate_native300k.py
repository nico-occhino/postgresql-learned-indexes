"""Recompute native E1/E1R schedules and recall from archived SQL evidence."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from native.dli.compaction_plan import plan_drain
from native.dli.experiments.preflight import digest, read_json_lines
from native.dli.experiments.run_native300k import BUDGETS, FULL, INDEX, scan_names
from native.dli.temporal_policy import sample_size
from native.dli.experiments.recycling_evidence import validate_recycling


def validate(run, exact, retrain):
    if not (run / "COMPLETE").is_file():
        raise ValueError("native workload is incomplete")
    for line in (run / "ARTIFACTS.SHA256").read_text().splitlines():
        sha, filename = line.split()
        if Path(filename).name != filename or digest(run / filename) != sha:
            raise ValueError(f"invalid native archive digest: {filename}")
    reference = json.loads((exact / "exact_validation.json").read_text())
    if reference["status"] != "passed" or any(
        digest(exact / f) != sha for f, sha in reference["artifacts_sha256"].items()
    ):
        raise ValueError("unverified exact archive")
    truth = {(r["phase"], r["qid"]): r["ids"]
             for r in read_json_lines(exact / "exact_results.jsonl")}
    events = read_json_lines(run / "publications.jsonl")
    if len(events) != 60:
        raise ValueError("wrong publication count")
    if "posting_pool_wal_bytes" in events[0]:
        census, = read_json_lines(run / "census.jsonl")
        validate_recycling(events, census)
    populations = []
    models = {}
    checkpoints = {}
    for step, event in enumerate(events, 1):
        plan = plan_drain(5000, 10, 5000, populations)
        level = plan.target_level
        reuse = plan.target_existing_points > 0 and not retrain
        fields = (event["iteration"], event["generation"], event["target_level"],
                  event["entries"], event["assigned"], event["buckets"], event["model_reused"])
        expected = (step, step+1, level, plan.output_points,
                    plan.output_points - (plan.target_existing_points if reuse else 0), 10**level, reuse)
        if not event["published"] or fields != expected:
            raise ValueError(f"publication {step}: observed {fields}, expected {expected}")
        identity = (event["model_root"],event["model_sha256"])
        training = event["training"]
        if reuse:
            if training is not None or models[level] != identity:
                raise ValueError(f"reused model changed at publication {step}")
        elif (training is None or training["model_sha256"] != identity[1]
              or training["population"] != plan.output_points
              or training["sample_count"] != sample_size(plan.output_points, 10**level)
              or training["training_invocations"] != 1):
            raise ValueError(f"missing router-training evidence at publication {step}")
        while len(populations) < level:
            populations.append(0)
        for idx in range(level - 1):
            populations[idx] = 0
            models.pop(idx+1, None)
        populations[level-1] = plan.output_points
        models[level] = identity
        if step % 10 == 0:
            checkpoints[str(step*5000)] = populations[:]

    phases = {phase for phase, _ in truth}
    wanted_plans = {(p,b) for p in phases for b in ("default",*BUDGETS,FULL)}
    plans = {}
    for row in read_json_lines(run / "plans.jsonl"):
        phase,budget = key = row["phase"],row["budget"]
        if key in plans or key not in wanted_plans:
            raise ValueError("unexpected plan")
        plans[key] = row
        if budget != "default":
            if scan_names(row["plan"]) != {("Index Scan", INDEX)} or row["candidate_trace"][2] != 0:
                raise ValueError(f"invalid native scan at {key}")
            active = 299872 if phase == "post_update" else int(phase)
            if budget == FULL and row["candidate_trace"][1] != active:
                raise ValueError(f"exhaustive route missing live candidates at {key}")
    if set(plans) != wanted_plans:
        raise ValueError("missing native plans")
    audits = read_json_lines(run / "audits.jsonl")
    if len(audits) != 14 or set(Counter(r["phase"] for r in audits).values()) != {2}:
        raise ValueError("incomplete exhaustive SQL audit")
    seen = set()
    groups = defaultdict(list)
    for row in read_json_lines(run / "queries.jsonl"):
        phase,budget,qid = key = row["phase"],row["budget"],row["qid"]
        ids = row["ids"]
        expected = truth[phase,qid]
        if key in seen or budget not in BUDGETS or len(ids) != len(set(ids)):
            raise ValueError("duplicate native observations or IDs")
        seen.add(key)
        if len(ids)>30 or any(not 1<=i<=(300000 if phase=="post_update" else int(phase)) for i in ids):
            raise ValueError("out-of-range result")
        if phase=="post_update" and any(129<=i<=256 for i in ids):
            raise ValueError("deleted result")
        panel = "validation" if qid > 1000 else "qdrant"
        groups[phase,budget,panel].append((row["ms"], *(len(set(ids[:k]) & set(expected[:k]))/k
                                                        for k in (10,30))))
    if seen != {(p,b,q) for p,q in truth for b in BUDGETS}:
        raise ValueError("incomplete query sweep")
    points = []
    for (phase,budget,panel), values in sorted(groups.items()):
        lat,r10,r30 = np.asarray(values).T
        points.append({"phase":phase,"budget":budget,"panel":panel,"queries":len(values),
                       "p50_p95_p99_ms":np.percentile(lat,[50,95,99]).tolist(),
                       "recall_at_10":float(r10.mean()), "recall_at_30":float(r30.mean())})
    reference_points = {(p["phase"],p["budget"],p["panel"]):p
                        for p in read_json_lines(run/"summary.jsonl")}
    if any(reference_points[p["phase"],p["budget"],p["panel"]] != p for p in points):
        raise ValueError("archived summary disagrees with query rows")
    operations = read_json_lines(run/"mutations.jsonl")
    if [r["end"] for r in operations] != list(range(5000,300001,5000)):
        raise ValueError("missing insertion intervals")
    return {
        "status":"passed", "arm":"E1R" if retrain else "E1", "publications":len(events),
        "observations":len(seen), "plan_checks":len(plans), "exhaustive_audits":len(audits),
        "checkpoints":checkpoints, "training_events":sum(not e["model_reused"] for e in events),
        "reuse_events":sum(e["model_reused"] for e in events),
        "entries_assigned":sum(e["assigned"] for e in events),
        "entries_written":sum(e["entries"] for e in events),
        "maintenance_wal_bytes":sum(e["wal_bytes"] for e in events),
        "maintenance_ms":sum(e["maintenance_ms"] for e in events),
        "insert_ms":sum(e["insert_ms"] for e in operations),
        "index_bytes_final_ingest":events[-1]["index_bytes"], "configurations":points,
        "source_exact_sha256":digest(exact/"exact_results.jsonl"),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path)
    p.add_argument("exact", type=Path)
    p.add_argument("--retrain", action="store_true")
    args = p.parse_args()
    result = validate(args.run,args.exact,args.retrain)
    with (args.run/"independent-validation.json").open("x") as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k!="configurations"}))
