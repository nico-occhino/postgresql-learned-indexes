"""Validate recorded ordered ANN plans, events and recall against exact SQL."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path

import numpy as np

from preflight import digest, plan_nodes, read_json_lines

SWEEP = {"ivfflat": [4,16,64], "hnsw": [40,100,200], "lmi": [8,32,128]}


def validate(method, exact, run):
    independent = json.loads((exact / "exact_validation.json").read_text())
    if independent["status"] != "passed" or any(
        digest(exact / name) != value for name,value in independent["artifacts_sha256"].items()
    ):
        raise ValueError("exact SQL references are not validated")
    truth = {(row["phase"], row["qid"]):row["ids"]
             for row in read_json_lines(exact / "exact_results.jsonl")}
    checkpoints = {str(n):n for n in range(50000,300001,50000)}
    checkpoints["post_update"] = 300000
    wanted = {(phase,effort) for phase in checkpoints for effort in SWEEP[method]}
    plans = {}
    for row in read_json_lines(run / "control_plans.jsonl"):
        key = (row["phase"], row["effort"])
        root = row["plan"][0]["Plan"]
        scans = [n for n in plan_nodes(root) if n["Node Type"].endswith("Scan")]
        if key in plans or len(scans)!=1 or (
            scans[0]["Node Type"],scans[0].get("Relation Name"),scans[0].get("Index Name")
        ) != ("Index Scan","live","control_idx"):
            raise ValueError(f"wrong access path {key}")
        plans[key] = {
            "phase":key[0],"effort":key[1],"node":"Index Scan","index":"control_idx",
            "shared_hits":root.get("Shared Hit Blocks"),"shared_reads":root.get("Shared Read Blocks"),
        }
    if set(plans) != wanted:
        raise ValueError("plan matrix incomplete")

    seen = set()
    points = defaultdict(list)
    for row in read_json_lines(run / "control_results.jsonl"):
        phase, effort, qid = (row[k] for k in ("phase","effort","qid"))
        key = (phase,effort,qid)
        ids = row["ids"]
        if key in seen or (phase,qid) not in truth or (phase,effort) not in wanted:
            raise ValueError(f"unexpected observation {key}")
        if len(ids)>30 or len(ids)!=len(set(ids)) or not all(1<=i<=checkpoints[phase] for i in ids):
            raise ValueError(f"invalid returned IDs {key}")
        if phase=="post_update" and any(129<=i<=256 for i in ids):
            raise ValueError(f"observable deleted TID {key}")
        ms = row["ms"]
        if not math.isfinite(ms) or ms<0:
            raise ValueError("bad latency")
        seen.add(key)
        ref = truth[phase,qid]
        panel = "validation" if qid>1000 else "qdrant"
        points[phase,effort,panel].append((ms, len(ids),
            len(set(ref[:10]) & set(ids[:10]))/10, len(set(ref) & set(ids))/30))
    if seen != {(phase,effort,qid) for phase,qid in truth for effort in SWEEP[method]}:
        raise ValueError("observation matrix incomplete")

    configurations = []
    for (phase,effort,panel), rows in sorted(points.items()):
        values = np.asarray(rows,dtype=np.float64)
        p50,p95,p99 = (float(v) for v in np.percentile(values[:,0],[50,95,99]))
        configurations.append({
            "phase":phase,"effort":effort,"panel":panel,"queries":len(rows),
            "p50_ms":p50,"p95_ms":p95,"p99_ms":p99,
            "recall_at_10":float(values[:,2].mean()),"recall_at_30":float(values[:,3].mean()),
            "underfill":int(np.sum(values[:,1]<30)),
        })
    events = read_json_lines(run / "control_events.jsonl")
    expected = {(str(n),"insert") for n in range(50000,300001,50000)} | {
        ("50000","initial_build"),("post_update","same_value_update"),("post_update","delete")}
    if len(events)!=len(expected) or {(r["phase"],r["operation"]) for r in events}!=expected:
        raise ValueError("workload events incomplete")

    # Choose effort from the validation panel alone. The shared query panel
    # can also be used to describe the full measured search frontier.
    operating_points = []
    for phase in ("300000","post_update"):
        for r10,r30 in ((0.9,0.88),(0.95,0.92)):
            candidates = [r for r in configurations if r["phase"]==phase and r["panel"]=="validation"
                          and r["recall_at_10"]>=r10 and r["recall_at_30"]>=r30]
            chosen = min(candidates,key=lambda r:r["p50_ms"]) if candidates else None
            operating_points.append({"phase":phase,"target_recall_at_10":r10,"target_recall_at_30":r30,
                "validation":chosen,
                "qdrant_panel":next((r for r in configurations if chosen and r["phase"]==phase and
                                     r["panel"]=="qdrant" and r["effort"]==chosen["effort"]),None)})
    return {"status":"passed","method":method,"observations":len(seen),"plans":list(plans.values()),
            "events":events,"configurations":configurations,"operating_points":operating_points,
            "exact_results_sha256":digest(exact / "exact_results.jsonl"),
            "artifacts_sha256":{n:digest(run / n) for n in
                                ("control_results.jsonl","control_plans.jsonl","control_events.jsonl")}}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method",choices=SWEEP)
    parser.add_argument("exact",type=Path)
    parser.add_argument("run",type=Path)
    args=parser.parse_args()
    summary=validate(args.method,args.exact,args.run)
    with (args.run / "control_validation.json").open("x") as out:
        json.dump(summary,out,indent=2,allow_nan=False)
        out.write("\n")
    print(f"Verified {summary['method']}: {summary['observations']} queries, {len(summary['plans'])} plans")
