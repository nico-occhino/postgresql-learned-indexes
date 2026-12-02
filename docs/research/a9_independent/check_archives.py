"""Read-only A9 integrity check. Parses only completion/gate receipts and plan JSON."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

SKIP = {"26183810", "26183789"}
PRIMARY_COMMIT = "4d2f5d4081f8c2f2572d4e80d31b19449b354011"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect(root, item):
    job = item["job"]
    number = job.split(".")[0]
    parent = root / ("cli-20261128/results" if item["kind"] == "cli" else "a9-20261130/results")
    matches = list(parent.glob("*-" + job))
    row = {key: item[key] for key in ("job","dataset","workload","arm","kind","plan_variant")}
    row["manifest_status"] = item.get("status")
    row["disagreements"] = []
    if len(matches) != 1:
        row["disagreements"].append(f"expected exactly one archive, found {len(matches)}")
        return row
    archive = matches[0]
    row["path"] = "$ROOT/" + archive.relative_to(root).as_posix()
    row["expected_commit"] = item["expected_commit"]
    if number in SKIP:
        row["admission"] = "excluded failed attempt" if number == "26183810" else "incomplete, descriptive (A7.5)"
        row["checksum_check"] = "skipped as authorised: no SHA256SUMS"
    else:
        check = archive / "SHA256SUMS"
        row["sha256sums_sha256"] = sha(check)
        # All listed bytes are hashed by sha256sum. No result rows are parsed.
        completed = subprocess.run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=archive,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        row["checksum_pass"] = completed.returncode == 0
        if completed.returncode:
            row["disagreements"].append("sha256sum -c failed")
            row["checksum_diagnostics"] = (completed.stdout + completed.stderr)[-4000:]
        receipt = json.loads((archive / "COMPLETE.json").read_bytes())
        row["complete_receipt_sha256"] = sha(archive / "COMPLETE.json")
        row["commit"] = receipt.get("commit")
        row["complete_job_matches"] = receipt.get("job") == job
        if row["commit"] != item["expected_commit"] or not row["complete_job_matches"]:
            row["disagreements"].append("completion commit/job differs from manifest")
        if item["kind"] == "cli":
            analysis = json.loads((archive / "analysis.json").read_bytes())
            row["gate_pass"] = {name: run["gates"].get("pass") is True
                                for name,run in analysis["runs"].items()}
            passed = bool(row["gate_pass"]) and all(row["gate_pass"].values())
            expected_run = item["workload"] + ":" + item["arm"]
            if set(row["gate_pass"]) != {expected_run}:
                row["disagreements"].append("CLI receipt run inventory differs")
        else:
            row["gate_pass"] = json.loads((archive / "gates.json").read_bytes()).get("pass") is True
            row["oracle_pass"] = json.loads((archive / "oracle.json").read_bytes()).get("pass") is True
            passed = row["gate_pass"] and row["oracle_pass"]
        if not passed:
            row["disagreements"].append("gate/oracle receipt disagrees with reported pass")
        row["admission"] = "checksum and receipt verified" if not row["disagreements"] else "disagreement"
    variant = "plans-f16q" if item["plan_variant"] == "f16_query" else "plans"
    plan = root / "a9-20261130" / variant / (item["dataset"] + "-" + item["workload"]) / "plan.json"
    row["plan_path"] = "$ROOT/" + plan.relative_to(root).as_posix()
    row["plan_sha256"] = sha(plan)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("inputs",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("output exists")
    inputs = json.loads(args.inputs.read_bytes())
    rows = []
    for item in inputs["jobs"]:
        try:
            row = inspect(args.root.resolve(),item)
        except Exception as error:
            row = {"job":item["job"],"disagreements":[f"{type(error).__name__}: {error}"]}
        rows.append(row)
        print(item["job"], row.get("admission"),row["disagreements"],flush=True)
    output = {"input_sha256":sha(args.inputs),"source_manifests":inputs["source_manifests"],
              "jobs":rows,"checked_complete_archives":sum("checksum_pass" in r for r in rows),
              "disagreements":sum(bool(r["disagreements"]) for r in rows)}
    args.output.write_text(json.dumps(output,indent=2)+"\n")


if __name__ == "__main__":
    main()
