"""Compare already validated W3 replay prefixes in place on cluster storage."""

import argparse
import json
from pathlib import Path
import subprocess

from native.cli.experiments.replication_contract import lines, read_json, require, sha_file

STATE = ("model_sha256", "allocated_buckets", "bucket_sizes", "live_sha256",
         "selected_generation")
OPTIONAL_STATE = ("bucket_ids", "per_bucket_membership_sha256")
TRIGGERS = ("growth", "drift", "recluster", "path", "publication", "affected",
            "created_ids", "removed_ids")


def compare(batch, earlier, later):
    left, right = earlier[batch], later[batch]
    fields = (*STATE, *OPTIONAL_STATE, "preparation_digest")
    comparisons = {
        field: ("unavailable" if field not in left or field not in right
                else "identical" if left[field] == right[field] else "differing")
        for field in fields
    }
    history = [
        {"batch": index, "differing": [key for key in TRIGGERS
                                      if earlier[index].get(key) != later[index].get(key)]}
        for index in range(1, batch + 1)
    ]
    changes = [row for row in history if row["differing"]]
    # The preparation token includes a relation locator, block anchors and
    # heap TIDs. Its difference alone does not establish logical divergence.
    logical = "differing" if changes or any(
        comparisons[key] == "differing" for key in (*STATE, *OPTIONAL_STATE)
    ) else "identical"
    return {"batch": batch, "logged_logical_state": logical,
            "fields": comparisons, "trigger_history_differences": changes}


def archive(path):
    require((path / "COMPLETE").read_text().strip() == path.name
            and not (path / "FAILED").exists(), f"archive has no successful terminal marker: {path.name}")
    checksum = path / "SHA256SUMS"
    subprocess.run(["sha256sum", "--check", "--strict", "--status", checksum.name],
                   cwd=path, check=True)
    entries = {row.split(maxsplit=1)[1].removeprefix("./")
               for row in checksum.read_text().splitlines()}
    require({"validation.json", "batches.jsonl"} <= entries, "archive lacks checksums for boundary evidence")
    gate = read_json(path / "validation.json")
    require(gate["passed"] is True
            and sha_file(path / "batches.jsonl") == gate["receipt_sha256"]["batches"],
            f"no independent acceptance of batch records: {path.name}")
    records = list(lines(path / "batches.jsonl"))
    job = gate["job"]
    first, last = gate["window"]
    require(job["window"] == [first, last] and job["workload"] == "W3"
            and job["option"] == "A" and job["seed"] == 20261201 and job["b_max"] == 500,
            f"archive is outside the frozen W3 design: {path.name}")
    require([row["batch"] for row in records] == list(range(last + 1))
            and all(set((*STATE, "preparation_digest")) <= row.keys() for row in records),
            f"incomplete W3 prefix records: {path.name}")
    return (job, records, {"job_id": path.name, "window": [first, last],
                           "archive_manifest_sha256": sha_file(checksum)})


def audit(manifest, paths):
    groups = {arm: {} for arm in manifest["arms"]}
    for path in paths:
        job, records, evidence = archive(path)
        arm = groups[job["arm"]]
        window = tuple(evidence["window"])
        require(window not in arm, f"duplicate archive window: {job['arm']} {window}")
        arm[window] = (job, records, evidence)

    result = []
    for arm, archives in groups.items():
        expected = [(0, 8), *(tuple(row["window"]) for row in manifest["arms"][arm]["remaining"])]
        require(sorted(archives) == expected, f"incomplete W3 archive coverage for {arm}")
        for earlier, later in zip(expected, expected[1:]):
            left_job, left, left_evidence = archives[earlier]
            right_job, right, right_evidence = archives[later]
            require({k: v for k, v in left_job.items() if k != "window"}
                    == {k: v for k, v in right_job.items() if k != "window"},
                    f"incompatible replay inputs for {arm} at batch {earlier[1]}")
            result.append({"arm": arm, "earlier": left_evidence, "later": right_evidence,
                           **compare(earlier[1], left, right)})
    return {"status": "descriptive", "boundaries": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, required=True)
    parser.add_argument("archives", type=Path, nargs="+")
    args = parser.parse_args()
    output = audit(read_json(args.execution_manifest), args.archives)
    output["execution_manifest_sha256"] = sha_file(args.execution_manifest)
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
