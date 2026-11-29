"""Derive descriptive space and maintenance totals on MetaCentrum (read-only inputs)."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess


PBS_SUFFIX = ".pbs-m1.metacentrum.cz"
QUALITY = 25859979
R3 = {
    ("insert_only", "test"): (25998622, 26041853, 26041859, 26041860, 26041867, 26041873),
    ("shift", "mq"): (25910367, 25940231, 25940232, 25940234),
    ("shift", "ids"): (26074823, 26076991, 26076996, 26077003),
    ("shift", "ood"): (26074824, 26077006, 26077008, 26077010),
}
CLI_FIRST_WAVE = (26131252, 26131253, 26131259, 26131260, 26131261, 26132133, 26132134, 26132135)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def records(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def verified(archive, manifest, files):
    require(not (archive / "FAILED").exists() and
            (archive / "COMPLETE").read_text().strip() == archive.name,
            f"{archive.name}: missing terminal success marker")
    checksums = {}
    for line in (archive / manifest).read_text().splitlines():
        sha, name = line.split(maxsplit=1)
        name = name.removeprefix("./")
        require(name not in checksums, f"{archive.name}: duplicate manifest entry")
        checksums[name] = sha
    # Older launchers wrote the terminal marker after sealing the archive.
    if "COMPLETE" in checksums:
        files = (*files, "COMPLETE")
    for name in files:
        require(digest(archive / name) == checksums.get(name),
                f"{archive.name}: unverified {name}")
    return digest(archive / manifest)


def pbs_memory(job):
    proc = subprocess.run(["qstat", "-xf", f"{job}.pbs-m1"], capture_output=True, text=True, check=False)
    if proc.returncode:
        require("Unknown Job Id" in proc.stderr, f"{job}: PBS query failed")
        return {"whole_job_peak_bytes": None, "pbs_mem": None, "pbs_status": "history_expired"}
    fields = dict(re.findall(r"^\s*(\S+) = (.+)$", proc.stdout, flags=re.MULTILINE))
    require(fields.get("job_state") == "F" and fields.get("Exit_status") == "0",
            f"{job}: PBS did not record successful completion")
    raw = fields.get("resources_used.mem")
    value = None
    if raw is not None:
        unit = re.fullmatch(r"(\d+)(b|kb|mb|gb|tb)", raw.strip().lower())
        require(unit is not None, f"{job}: unknown PBS memory unit")
        value = int(unit[1]) * 1024 ** ("b", "kb", "mb", "gb", "tb").index(unit[2])
    return {"whole_job_peak_bytes": value, "pbs_mem": raw,
            "pbs_status": "available" if value is not None else "field_missing"}


def duration(samples, source, unit):
    require(all(math.isfinite(x) and x >= 0 for x in samples), "invalid wall time")
    total = math.fsum(samples)
    return {"total_seconds": total, "mean_seconds": total / len(samples) if samples else None,
            "batches": len(samples), "batch_unit": unit, "source": source}


def size(main_bytes, live, relation):
    require(type(main_bytes) is int and main_bytes > 0 and live > 0, "invalid measured size")
    return {"relation": relation, "source": "pg_relation_size (main fork)",
            "bytes": main_bytes, "bytes_per_live_tuple": main_bytes / live,
            "total_index_and_side_relation_bytes": None, "heap_bytes": None,
            "heap_bytes_per_live_tuple": None}


def quality(root):
    a = root / f"{QUALITY}{PBS_SUFFIX}"
    pin = verified(a, "ARTIFACTS.SHA256", ("validation.json", "independent-validation.json",
                   "quality-validation.json", "publications.jsonl", "revision.txt"))
    summary, replay, query = (json.loads((a / f).read_text()) for f in
                             ("validation.json", "independent-validation.json", "quality-validation.json"))
    require(all(r["status"] == "passed" and r["rows"] == summary["rows"] for r in (summary, replay, query)),
            "10M ingest, replay or quality gate failed")
    events = records(a / "publications.jsonl")
    require([r["iteration"] for r in events] == list(range(1, summary["publications"] + 1))
            and replay["verified_publications"] == len(events)
            and all(r["published"] for r in events), "10M publication sequence differs")
    return {"study": "temporal_quality", "workload": "full_corpus_growth", "arm": "e1",
            "job": a.name, "source_revision": (a / "revision.txt").read_text().strip(),
            "archive_manifest_sha256": pin, "live_tuples": summary["rows"],
            "plan_seed": None, "quality_order_seed": summary["quality"]["quality_seed"],
            "maintenance": duration([r["maintenance_ms"] / 1000 for r in events],
                                    "publications.jsonl maintenance_ms", "5000-row publication"),
            "initial_build_seconds": None, "initial_batch_seconds": None,
            "first_publication_seconds": events[0]["maintenance_ms"] / 1000,
            "unpublished_tail_rows": summary["final_buffered_rows"],
            "size": size(summary["index_bytes"], summary["rows"], "temporal_idx"),
            "pbs": pbs_memory(QUALITY), "complete_prefix": True}


def r3(root, job, scenario, panel):
    a = root / f"{job}{PBS_SUFFIX}"
    pin = verified(a, "ARTIFACTS.SHA256", ("validation.json", "plan/plan.json",
                   "replay/batches.jsonl", "revision.txt"))
    gate = json.loads((a / "validation.json").read_text())
    plan = json.loads((a / "plan/plan.json").read_text())
    require(gate["scenario"] == plan["scenario"] == scenario and gate["primary_panel"] == panel
            and gate["known_answer_pass"] and gate["brackets_pass"], f"{job}: R3 gate failed")
    end = gate["primary_window"][1]
    ledger = records(a / "replay/batches.jsonl")
    require(len(ledger) == len(gate["arms"]) * (end + 1), f"{job}: ledger size differs")
    pbs = pbs_memory(job)
    for arm in gate["arms"]:
        rows = [r for r in ledger if r["arm"] == arm]
        require([r["batch"] for r in rows] == list(range(end + 1)), f"{job}: missing replay batch")
        for b, row in enumerate(rows):
            expected = plan["batches"][b]
            require(all(row[k] == expected[k] for k in ("live_count", "live_sha256")),
                    f"{job}: live ledger differs")
        last = rows[-1]
        relation = {"e1":"temporal_idx","e1r":"temporal_idx","ivfflat":"ivf_idx",
                    "hnsw":"hnsw_idx","hnsw_m4":"hnsw_idx"}[arm]
        yield {"study":"r3", "job":a.name, "workload":scenario, "panel":panel, "arm":arm,
               "plan_seed":plan["seed"], "evaluated_window":gate["primary_window"],
               "source_revision":(a/"revision.txt").read_text().strip(),
               "archive_manifest_sha256":pin, "live_tuples":last["live_count"],
               "complete_prefix":end == len(plan["batches"]) - 1,
               "maintenance":duration([r["maintenance_and_build_s"] for r in rows[1:]],
                                      "replay/batches.jsonl maintenance_and_build_s", "plan batch"),
               "initial_build_seconds":rows[0]["build_seconds"],
               "initial_batch_seconds":rows[0]["maintenance_and_build_s"],
               "size":size(last["index_bytes"],last["live_count"],relation), "pbs":pbs}


def cli(root, job):
    a = root / f"{job}{PBS_SUFFIX}"
    if not (a / "COMPLETE").is_file():
        return None
    pin = verified(a, "SHA256SUMS", ("validation.json", "batches.jsonl", "provenance/job.json"))
    gate = json.loads((a / "validation.json").read_text())
    config = json.loads((a / "provenance/job.json").read_text())
    require(gate["passed"] and gate["job"] == config and gate["window"] == config["window"],
            f"{job}: CLI independent gate failed")
    rows = records(a / "batches.jsonl")
    require([r["batch"] for r in rows] == list(range(config["window"][1] + 1)),
            f"{job}: missing replay batch")
    last = rows[-1]
    # The runner only records publication wall time when it actually publishes.
    measured = [r["ingest_wall_seconds"] + r["preparation_and_training_wall_seconds"]
                + (r["publication_wall_seconds"] if r["publication"] == "published" else 0)
                for r in rows[1:]]
    return {"study":"cli", "job":a.name, "workload":config["workload"], "arm":config["arm"],
            "plan_seed":config["seed"], "evaluated_window":config["window"], "live_tuples":last["live_count"],
            "archive_manifest_sha256":pin,
            "maintenance":duration(measured, "batches.jsonl ingest + preparation/training + publication",
                                   "plan batch (logged phases)"),
            "initial_build_seconds":None, "initial_trainer_seconds":rows[0]["training_wall_seconds"],
            "size":size(last["index_bytes"],last["live_count"],"cli_primary_idx"),
            "table_total_with_indexes_bytes":last["table_total_bytes"], "pbs":pbs_memory(job)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--temporal-runs", type=Path, required=True)
    p.add_argument("--cli-runs", type=Path, required=True)
    p.add_argument("--cli-extra-job", type=int, action="append", default=[])
    args = p.parse_args()
    runs, pending = [quality(args.temporal_runs)], []
    for (scenario, panel), jobs in R3.items():
        for job in jobs:
            runs.extend(r3(args.temporal_runs, job, scenario, panel))
    for job in dict.fromkeys((*CLI_FIRST_WAVE, *args.cli_extra_job)):
        entry = cli(args.cli_runs, job)
        if entry:
            runs.append(entry)
        else:
            pending.append(f"{job}{PBS_SUFFIX}")
    print(json.dumps({"descriptive": True, "observations": runs,
                      "cli_without_accepted_archive": pending}, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
