"""Reconcile paced workload, restart, and recovery evidence."""
import argparse
import json
from pathlib import Path

import numpy as np

from native.dli.experiments.r3_validation import id_digest
from native.dli.experiments.run_native300k import INDEX, scan_names


def rows(path):
    with path.open() as f:
        return [json.loads(line) for line in f]


def latency(samples):
    if not samples or any(not r["scheduled"] <= r["start"] <= r["end"] for r in samples):
        raise ValueError("missing or invalid workload timestamps")
    return {
        "requests": len(samples),
        "service_ms": np.percentile([(r["end"]-r["start"])*1000 for r in samples], [50,95,99]).tolist(),
        "response_ms": np.percentile([(r["end"]-r["scheduled"])*1000 for r in samples], [50,95,99]).tolist(),
    }


def audit_record(data, expected):
    if data["live_sha256"] != id_digest(expected) or len(expected) != data["count"]:
        raise ValueError("wrong live-ID ledger in exact-search audit")
    if len(data["queries"]) != 3:
        raise ValueError("incomplete exact-search audit")
    for q in data["queries"]:
        if (len(q["ids"]) != 30 or len(set(q["ids"])) != 30 or not set(q["ids"]) <= expected
            or q["ids"] != q["exact_ids"] or scan_names(q["exact_plan"]) != {("Seq Scan",None)}
            or scan_names(q["plan"]) != {("Index Scan",INDEX)}):
            raise ValueError("invalid exhaustive DLI query evidence")


def summarize(root):
    spec = json.loads((root / "input.json").read_text())
    if spec["fixture"]:
        writes, inserts, deletes, initial, readers, per_reader, vacuums = 12,500,10,5000,2,30,3
    else:
        writes, inserts, deletes, initial, readers, per_reader, vacuums = 300,1000,100,150000,4,6000,10
    audit_expected = set(range(deletes*writes+1, initial+inserts*writes+5001))
    output = {"fixture": spec["fixture"], "modes": {}}
    for mode in spec["order"]:
        directory = root / mode
        before = json.loads((directory/"quiescence.json").read_text())
        after = json.loads((directory/"recovered.json").read_text())
        audit_record(before, audit_expected)
        audit_record(after, audit_expected | {max(audit_expected)+1})
        if (before["after_load"]["ready"] or not before["ready_before_restart"]["ready"]
            or before["after_restart"]["ready"]
            or before["after_restart"]["generation"] <= before["ready_before_restart"]["generation"]):
            raise ValueError("worker restart/drain checkpoints disagree")
        changes = rows(directory/"writes.jsonl")
        if [r["batch"] for r in changes] != list(range(writes)) or any(
            (r["inserted"], r["deleted"]) != (inserts,deletes) for r in changes
        ):
            raise ValueError("write trace dropped or changed operations")
        read_samples = []
        for reader in range(readers):
            trace = rows(directory/f"reader-{reader}.jsonl")
            if [r["query_id"] for r in trace] != [(i+reader)%128 for i in range(per_reader)]:
                raise ValueError("read trace dropped or changed requests")
            read_samples.extend(trace)
        vacuum_samples = rows(directory/"vacuum.jsonl")
        if len(vacuum_samples) != vacuums:
            raise ValueError("VACUUM trace is incomplete")
        samples = rows(directory/"backlog.jsonl")
        observed = [r for r in samples if r["state"] is not None]
        if not observed:
            raise ValueError("no backlog observations")
        phases = rows(directory/"maintenance-load.jsonl")
        restarts = rows(directory/"maintenance-restart.jsonl")
        if any((directory/f"maintenance-{phase}.err").stat().st_size for phase in ("load","restart")):
            raise ValueError("maintenance process reported stderr")
        logged = [p["generation"] for p in phases if p["published"]]
        expected = list(range(2, before["after_load"]["generation"] + 1))
        if logged != expected:
            raise ValueError("load log does not cover every committed generation")
        logged_restart = [p["generation"] for p in restarts if p["published"]]
        expected_restart = list(range(before["ready_before_restart"]["generation"] + 1,
                                      before["after_restart"]["generation"] + 1))
        if logged_restart != expected_restart:
            raise ValueError("restart log does not match committed generations")
        first_seen_ready = {}
        for row in observed:
            state = row["state"]
            if state["ready"]:
                first_seen_ready.setdefault(state["generation"],row["sample"])
        delay = [r["observed_at"] - first_seen_ready[r["generation"]-1] for r in phases
                 if r["published"] and r["generation"]-1 in first_seen_ready and
                 r["observed_at"] >= first_seen_ready[r["generation"]-1]]
        output["modes"][mode] = {
            "read":latency(read_samples),"write":latency(changes),"vacuum":latency(vacuum_samples),
            "maximum_observed_buffer_entries":max(r["state"]["buffer_entries"] for r in observed),
            "blocked_samples":len(samples)-len(observed),
            "publications_during_load":before["after_load"]["generation"]-before["initial"]["generation"],
            "stale_trainings":sum(p.get("stale_training_source",False) for p in phases),
            "restart_publications":sum(p["published"] for p in restarts),
            "restart_ready_to_observed_s":before["restart_ready_to_observed_s"],
            "post_request_drain_s":before["drain_seconds"],
            "first_observed_ready_to_event_s":delay,
            "load_index_bytes":before["load_index_bytes"],
            "load_wal_bytes":before["load_wal_bytes"],
            "recovered_count":after["count"],
        }
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    print(json.dumps(summarize(p.parse_args().archive), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
