"""Independently compare the local PostgreSQL exact runs with stored-halfvec truth."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from preflight import digest, plan_nodes, read_json_lines
from prepare_temporal300k import COUNT, DIMENSIONS, PANELS, unit


def validate(inputs, results):
    manifest = json.loads((inputs / "inputs.json").read_text())
    hashes = manifest["sha256"]
    if any(digest(inputs / name) != expected for name, expected in hashes.items()):
        raise ValueError("prepared artifact digest mismatch")
    phases = {str(n): n for n in manifest["checkpoints"]}
    phases["post_update"] = COUNT
    expected = {}
    for phase in phases:
        ids = list(PANELS["validation"])
        if phase == "post_update":
            ids = PANELS["qdrant_post"] + ids
        elif int(phase) == COUNT:
            ids = PANELS["qdrant_pre"] + ids
        expected[phase] = {row+1 for row in ids}

    plans = {}
    for row in read_json_lines(results / "exact_plans.jsonl"):
        phase = row["phase"]
        root = row["plan"][0]["Plan"]
        scans = [node for node in plan_nodes(root) if node["Node Type"].endswith("Scan")]
        if phase in plans or len(scans)!=1 or (scans[0]["Node Type"], scans[0]["Relation Name"]) != ("Seq Scan","live"):
            raise ValueError(f"expected heap-only exact plan: {phase}")
        plans[phase] = scan_summary(root, scans[0])
    if set(plans) != phases.keys():
        raise ValueError("plan matrix incomplete")

    corpus = np.memmap(inputs / "vectors.f16", dtype="<f2", mode="r", shape=(COUNT,DIMENSIONS))
    query_source = np.memmap(inputs / "queries.f32", dtype="<f4", mode="r", shape=(10_000,DIMENSIONS))
    seen = {phase:set() for phase in phases}
    summary = {phase:{"observations":0,"top30_set_differences":0,"max_float64_rank_delta":0.0} for phase in phases}
    with np.load(inputs / "references.npz", allow_pickle=False) as reference:
        for row in read_json_lines(results / "exact_results.jsonl"):
            phase, qid = row["phase"],row["qid"]
            if qid not in expected[phase] or qid in seen[phase] or not math.isfinite(row["ms"]) or row["ms"]<0:
                raise ValueError(f"unexpected exact observation {phase}/{qid}")
            ids = row["ids"]
            if len(ids)!=30 or len(set(ids))!=30 or not all(1<=i<=phases[phase] for i in ids):
                raise ValueError(f"unexpected exact IDs at {phase}/{qid}")
            if phase=="post_update" and any(129<=i<=256 for i in ids):
                raise ValueError(f"deleted IDs in exact SQL at {qid}")
            position = qid-1
            key = f"rows_{phase}"
            if phase=="post_update":
                key = phase
                if position>=1000:
                    position = position-1000+100
            reference_ids = reference[f"{key}_ids"][position]
            ranked = reference[f"{key}_distances"][position]
            q = unit(query_source[qid-1:qid].astype("<f2"))[0]
            actual = 1.0 - np.clip(unit(corpus[np.asarray(ids)-1]) @ q, -1.0,1.0)
            error = float(np.max(np.abs(actual-ranked)))
            if error>2e-6:
                raise ValueError(f"exact SQL diverged from exhaustive Float64 at {phase}/{qid}: {error}")
            checkpoint = summary[phase]
            checkpoint["observations"] += 1
            checkpoint["top30_set_differences"] += int(set(ids)!=set(reference_ids.tolist()))
            checkpoint["max_float64_rank_delta"] = max(error,checkpoint["max_float64_rank_delta"])
            seen[phase].add(qid)
    if seen != expected:
        raise ValueError("observation matrix incomplete")
    return {
        "status":"passed", "scope":"local PostgreSQL exact reference, no ANN timing comparisons",
        "inputs_sha256":digest(inputs / "inputs.json"), "plans":plans, "checkpoints":summary,
        "observations":sum(s["observations"] for s in summary.values()),
        "artifacts_sha256":{f:digest(results / f) for f in ("exact_results.jsonl","exact_plans.jsonl")},
    }


def scan_summary(root, seq_scan):
    return {
        "root":root["Node Type"], "scan":seq_scan["Node Type"], "relation":seq_scan["Relation Name"],
        "shared_hit_blocks":root.get("Shared Hit Blocks"), "shared_read_blocks":root.get("Shared Read Blocks"),
    }


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs",type=Path)
    parser.add_argument("results",type=Path)
    args = parser.parse_args()
    summary = validate(args.inputs,args.results)
    with (args.results / "exact_validation.json").open("x") as out:
        json.dump(summary,out,indent=2,allow_nan=False)
        out.write("\n")
    print(f"Exact reference verified: {summary['observations']} queries, {len(summary['plans'])} checkpoints")
