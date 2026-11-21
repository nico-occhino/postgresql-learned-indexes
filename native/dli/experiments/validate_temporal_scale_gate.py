"""Fail closed unless the measured 5.5M run leaves room for a 10M run."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parse_memory_bytes(value):
    """Parse PBS's common byte/kB/MB/GB accounting spellings."""
    match = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([kmgt]?b)?\s*", value, re.I)
    require(match is not None, f"unrecognized PBS memory value: {value!r}")
    amount = float(match.group(1))
    unit = (match.group(2) or "b").lower()
    scale = {"b": 1, "kb": 1024, "mb": 1024**2, "gb": 1024**3,
             "tb": 1024**4, "kib": 1024, "mib": 1024**2,
             "gib": 1024**3, "tib": 1024**4}[unit]
    return int(amount * scale)


def validate(directory, job_id, memory_limit_gib=153, scratch_free_min_gib=80):
    directory = Path(directory)
    require((directory / "COMPLETE").read_text().strip() == job_id,
            "the 5.5M gate job has no matching COMPLETE marker")
    # Verify the complete archived record, including the independently
    # generated driver checksums, before using any reported resource value.
    subprocess.run(["sha256sum", "-c", "ARTIFACTS.SHA256"], cwd=directory,
                   check=True, capture_output=True, text=True)
    subprocess.run(["sha256sum", "-c", "DRIVER.SHA256"], cwd=directory,
                   check=True, capture_output=True, text=True)
    summary = json.loads((directory / "validation.json").read_text())
    independent = json.loads((directory / "independent-validation.json").read_text())
    require(summary.get("status") == independent.get("status") == "passed"
            and summary.get("rows") == independent.get("rows") == 5_500_000
            and summary.get("publications") == independent.get("verified_publications") == 1_100
            and summary.get("recycle_postings") is True,
            "the measured gate is not a validated 5.5M recycle run")

    lines = (directory / "resources.tsv").read_text().splitlines()
    require(len(lines) > 1, "missing sampled scratch and cgroup resource data")
    header = lines[0].split("\t")
    indexes = {name: header.index(name) for name in
               ("filesystem_free_bytes", "work_allocated_bytes", "cgroup_memory_bytes")}
    samples = []
    for line in lines[1:]:
        cells = line.split("\t")
        require(len(cells) == len(header), "malformed resource sample")
        try:
            samples.append({name: int(cells[index]) for name, index in indexes.items()})
        except ValueError as exc:
            raise ValueError("resource samples do not contain numeric memory and scratch evidence") from exc
    require(samples, "empty sampled resource series")
    cgroup_peak = max(row["cgroup_memory_bytes"] for row in samples)
    minimum_free = min(row["filesystem_free_bytes"] for row in samples)
    scratch_peak = max(row["work_allocated_bytes"] for row in samples)
    require(cgroup_peak > 0 and minimum_free > 0 and scratch_peak > 0,
            "resource samples are missing or invalid")

    qstat = subprocess.run(["qstat", "-xf", job_id], check=True, capture_output=True, text=True).stdout
    require(re.search(rf"^Job Id:\s*{re.escape(job_id)}\s*$", qstat, re.M | re.I) is not None
            and re.search(r"^\s*job_state\s*=\s*F\s*$", qstat, re.M | re.I) is not None
            and re.search(r"^\s*exit_status\s*=\s*0\s*$", qstat, re.M | re.I) is not None,
            "PBS does not report the 5.5M gate job as finished successfully")
    match = re.search(r"^\s*resources_used\.mem\s*=\s*(.+?)\s*$", qstat, re.M)
    require(match is not None, "PBS final accounting has no resources_used.mem value")
    pbs_memory = parse_memory_bytes(match.group(1))
    memory_limit = memory_limit_gib * 1024**3
    scratch_floor = scratch_free_min_gib * 1024**3
    require(cgroup_peak < memory_limit and pbs_memory < memory_limit,
            "measured 5.5M memory peak leaves less than the configured 10M margin")
    require(minimum_free >= scratch_floor,
            "measured 5.5M scratch headroom is too small for the 10M campaign")

    return {
        "status": "passed",
        "gate_job_id": job_id,
        "gate_artifact_sha256": hashlib.sha256((directory / "ARTIFACTS.SHA256").read_bytes()).hexdigest(),
        "gate_rows": summary["rows"],
        "recycle_postings": True,
        "cgroup_sample_peak_bytes": cgroup_peak,
        "pbs_accounting_memory_bytes": pbs_memory,
        "max_accepted_memory_bytes": memory_limit,
        "minimum_sampled_scratch_free_bytes": minimum_free,
        "required_minimum_scratch_free_bytes": scratch_floor,
        "maximum_sampled_work_directory_bytes": scratch_peak,
        "resource_samples": len(samples),
        "limitation": "Cgroup and scratch samples are periodic; PBS memory accounting is an independent peak signal.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("job_id")
    parser.add_argument("--memory-limit-gib", type=int, default=153)
    parser.add_argument("--scratch-free-min-gib", type=int, default=80)
    args = parser.parse_args()
    print(json.dumps(validate(args.directory, args.job_id, args.memory_limit_gib,
                              args.scratch_free_min_gib), indent=2, sort_keys=True))
