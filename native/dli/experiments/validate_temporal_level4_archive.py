"""Verify the MetaCentrum rehearsal end to end and extract observed resources."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from native.dli.experiments.validate_temporal_resource_pilot import require, validate


ARCHIVE_FILES = {
    "host.txt", "revision.txt", "DEPLOYMENT.SHA256", "resources.tsv",
    "server.log", "workload.log", "validation.json", "publications.jsonl",
    "audits.jsonl", "resources.jsonl", "DRIVER.SHA256", "independent-validation.json",
}


def sha256(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def resource_samples(file):
    with file.open(newline="") as stream:
        samples = list(csv.DictReader(stream, delimiter="\t"))
    require(samples, "missing node resource samples")

    # An unavailable cgroup reading is represented by NA by the PBS job.
    # Preserve its absence so it cannot be mistaken for zero usage.
    output = {"samples": len(samples), "first_utc": samples[0]["utc"], "last_utc": samples[-1]["utc"]}
    for column, name, extreme in (
        ("filesystem_free_bytes", "min_filesystem_free_bytes", min),
        ("work_allocated_bytes", "max_work_allocated_bytes", max),
        ("cgroup_memory_bytes", "max_sampled_cgroup_memory_bytes", max),
    ):
        values = [int(sample[column]) for sample in samples if sample[column] != "NA"]
        require(all(value >= 0 for value in values), "negative node resource sample")
        if column != "cgroup_memory_bytes":
            require(values, f"missing {column} readings")
        output[name] = extreme(values) if values else None
    return output


def verify_archive(directory, submission, scheduler):
    job_id = submission["job_id"]
    job = scheduler["Jobs"][job_id]
    require(job["job_state"] == "F" and job["Exit_status"] == 0,
            f"PBS job {job_id} has no successful final state")
    require((directory / "COMPLETE").read_text().strip() == job_id and not (directory / "FAILED").exists(),
            "archive completion markers disagree with PBS")
    require((directory / "revision.txt").read_text().strip() == submission["staged_source_revision"],
            "staged source revision mismatch")
    require(sha256(directory / "DEPLOYMENT.SHA256") == submission["deployment_sha256"],
            "deployment manifest does not match the submission")

    hashes = {}
    files = ARCHIVE_FILES | {"memory-phases.jsonl"} if (directory / "memory-phases.jsonl").is_file() else ARCHIVE_FILES
    for line in (directory / "ARTIFACTS.SHA256").read_text().splitlines():
        digest, name = line.split()
        require(name in files and name not in hashes, "unexpected or duplicate archive member")
        hashes[name] = digest
    require(hashes.keys() == files, "incomplete PBS archive digest set")
    for name, digest in hashes.items():
        require(sha256(directory / name) == digest, f"archive checksum mismatch for {name}")

    replay = validate(directory, submission["rows"], checksum_name="DRIVER.SHA256")
    require(replay == json.loads((directory / "independent-validation.json").read_text()),
            "local replay disagrees with compute-node validation")
    summary = json.loads((directory / "validation.json").read_text())
    allocator = submission.get("allocator", "append")
    require(allocator in {"append", "recycle"}
            and summary.get("recycle_postings", False) == (allocator == "recycle"),
            "workload allocator mode does not match the submission")
    require(summary["scratch_reserve_bytes"] == submission["scratch_reserve_gib"] << 30
            and replay["verified_publications"] == submission["target_publication"],
            "workload bounds disagree with the submitted job")

    return {
        "status": "passed", "job_id": job_id, "source_revision": submission["staged_source_revision"],
        "deployment_sha256": submission["deployment_sha256"], "archive_sha256": sha256(directory / "ARTIFACTS.SHA256"),
        "scheduler": {"queue": job["queue"], "host": job["exec_host"], "exit_status": job["Exit_status"],
                      "resources_used": job["resources_used"]},
        "independent_validation": replay, "node_samples": resource_samples(directory / "resources.tsv"),
        "observations": summary,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("submission", type=Path)
    parser.add_argument("pbs_accounting", type=Path)
    args = parser.parse_args()
    submission = json.loads(args.submission.read_text())
    scheduler = json.loads(args.pbs_accounting.read_text())
    print(json.dumps(verify_archive(args.archive, submission, scheduler), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
