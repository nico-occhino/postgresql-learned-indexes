"""Independent A10.3 run admission from pinned plan, ledgers and kept rows.

This module does not import the Qdrant gate or analysis implementation. It
checks only consumed files, so post-gate node logs from the known persist
cleanup fault do not invalidate otherwise complete row archives.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

EXPECTED = {("DLI-best", 1): 8, ("DLI-best", 2): 4, ("DLI-best", 4): 4,
            ("HNSW", 1): 1, ("HNSW", 2): 1, ("HNSW", 4): 1}
GRID_POLICY = {"DLI-best": "server", "HNSW": "server_hnsw"}


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def checksum_map(archive):
    checks = {}
    for line in (archive / "SHA256SUMS").read_text().splitlines():
        value, name = line.split(maxsplit=1)
        name = name.removeprefix("./")
        if name in checks or len(value) != 64:
            raise ValueError(f"duplicate or malformed checksum entry: {name}")
        checks[name] = value
    return checks


def checked(archive, checks, relative):
    path = archive / relative
    if relative not in checks or not path.is_file() or digest(path) != checks[relative]:
        raise ValueError(f"missing or mismatched consumed file: {relative}")
    return path


def rows(path):
    with path.open() as stream:
        for line in stream:
            yield json.loads(line)


def query_span(value):
    if value in (None, "all"):
        return 0, 1000
    lo, hi = map(int, value.split(":"))
    if not 0 <= lo < hi <= 1000:
        raise ValueError("bad query span")
    return lo, hi


def validate_run(entry, root, plan):
    if entry["arm"] not in GRID_POLICY or int(entry["S"]) not in (1, 2, 4):
        raise ValueError("unexpected arm or shard count")
    if entry.get("cpu") != "AMD EPYC 7543 32-Core Processor":
        raise ValueError("unregistered host CPU")
    if entry.get("admission") != "A10.3 gates passed":
        raise ValueError("input was not admitted")
    run = Path(entry["path"].replace("$ROOT", str(root))).resolve()
    if not run.is_relative_to(root.resolve()) or run.name != "run":
        raise ValueError("run path escapes research root")
    archive = run.parent
    checks = checksum_map(archive)
    gate = json.loads(checked(archive, checks, "gates.json").read_text())
    if not gate.get("pass") or gate.get("batches_logged") != 21:
        raise ValueError("archive gate failed or incomplete")
    completion = entry.get("completion")
    if completion == "persist cleanup fault":
        marker = json.loads((archive / "FAILED.json").read_text())
        if (marker.get("phase") != "persist" or marker.get("job") != entry["job"] or
            (archive / "COMPLETE.json").exists()):
            raise ValueError("unexpected failed-run phase")
    elif completion == "complete":
        # The completion marker is written after SHA256SUMS publication. Pin
        # its digest in our admission output; row files remain checksummed.
        marker = json.loads((archive / "COMPLETE.json").read_text())
        if (marker.get("job") != entry["job"] or
            not marker.get("status", "").startswith("COMPLETED") or
            (archive / "FAILED.json").exists()):
            raise ValueError("complete run has failure marker")
    else:
        raise ValueError("unrecognized completion classification")
    ledger = list(rows(checked(archive, checks, "run/batches.jsonl")))
    if len(ledger) != 21:
        raise ValueError("missing batch ledger")
    lo, hi = query_span(entry.get("queries"))
    policy = GRID_POLICY[entry["arm"]]
    checked_row_files = 0
    work_rows = timed_rows = known_rows = 0
    for batch in range(21):
        expected = plan["batches"][batch]
        observed = ledger[batch]
        if (observed["batch"] != expected["index"] or
            observed["live"] != expected["live_count"] or
            observed["live_sha256"] != expected["live_sha256"]):
            raise ValueError(f"batch {batch}: plan ledger mismatch")
        if observed.get("fallbacks") != {}:
            raise ValueError(f"batch {batch}: unexpected fallback")
        prefix = f"run/batch_{batch:02d}/"
        work_path = checked(archive, checks, prefix + "rows.jsonl")
        timed_path = checked(archive, checks, prefix + "timed_rows.jsonl")
        checked_row_files += 2
        grid = defaultdict(set)
        exact = set()
        for row in rows(work_path):
            if row.get("set") != "test":
                continue
            q, budget = int(row["query"]), int(row["budget"])
            if not lo <= q < hi or row.get("k_eff") != 30:
                raise ValueError(f"batch {batch}: row outside test panel")
            if entry["arm"] == "HNSW" and row.get("policy") == "server_hnsw_exact" and budget == 0:
                if q in exact or row["recall30_g1"] != 30 or row["scored_total"] <= 0:
                    raise ValueError(f"batch {batch}: invalid HNSW exact control")
                exact.add(q)
                continue
            if row.get("policy") != policy or budget <= 0:
                raise ValueError(f"batch {batch}: unexpected work policy or budget")
            if q in grid[budget] or not 0 <= row["recall30_g1"] <= 30 or row["scored_total"] <= 0:
                raise ValueError(f"batch {batch}: duplicate or invalid work row")
            grid[budget].add(q)
            work_rows += 1
            if entry["arm"] == "DLI-best" and budget == 2_000_000:
                if row["recall30_g1"] != 30:
                    raise ValueError(f"batch {batch}: DLI exhaustive control missed gold")
                exact.add(q)
        wanted = set(range(lo, hi))
        if exact != wanted or not grid or any(seen != wanted for seen in grid.values()):
            raise ValueError(f"batch {batch}: missing known answer or work-grid queries")
        known_rows += len(exact)
        timed = defaultdict(set)
        for row in rows(timed_path):
            if row.get("set") != "test" or row.get("policy") != policy:
                continue
            q, budget = int(row["query"]), int(row["budget"])
            if not lo <= q < hi or budget <= 0 or row["elapsed_ns"] < 0 or q in timed[budget]:
                raise ValueError(f"batch {batch}: invalid timed row")
            timed[budget].add(q)
            timed_rows += 1
        if timed != grid:
            raise ValueError(f"batch {batch}: timed grid differs from work grid")
    return {"job": entry["job"], "arm": entry["arm"], "S": entry["S"],
            "queries": entry.get("queries", "all"), "completion": completion,
            "completion_marker_sha256": digest(archive / ("COMPLETE.json" if completion == "complete" else "FAILED.json")),
            "archive_sha256s_sha256": digest(archive / "SHA256SUMS"),
            "ledger_batches": len(ledger), "checked_row_files": checked_row_files,
            "work_rows": work_rows, "timed_rows": timed_rows,
            "known_answer_rows": known_rows}


def admit(inputs, expected_sha, root, plan_path, plan_sha):
    if digest(inputs) != expected_sha or digest(plan_path) != plan_sha:
        raise ValueError("input list or frozen plan hash mismatch")
    source = json.loads(inputs.read_text())
    plan = json.loads(plan_path.read_text())
    if len(source["runs"]) != 19 or len(plan["batches"]) != 21:
        raise ValueError("wrong input or plan coverage")
    if source.get("plan") != "$ROOT/final-benchmark-20261126/plans/W1-20261201/plan.json":
        raise ValueError("wrong plan identity")
    groups = defaultdict(list)
    for entry in source["runs"]:
        groups[(entry["arm"], int(entry["S"]))].append(entry)
    if {key: len(value) for key, value in groups.items()} != EXPECTED:
        raise ValueError("wrong 19-run design")
    for parts in groups.values():
        if sorted(q for entry in parts for q in range(*query_span(entry.get("queries")))) != list(range(1000)):
            raise ValueError("query parts do not cover the full panel once")
    records = [validate_run(entry, root, plan) for entry in source["runs"]]
    return {"pass": True, "input_list_sha256": expected_sha, "plan_sha256": plan_sha,
            "runs": records, "total_checked_row_files": sum(r["checked_row_files"] for r in records)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--inputs-sha256", required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = admit(args.inputs, args.inputs_sha256, args.root, args.plan, args.plan_sha256)
    except Exception as exc:
        args.out.write_text(json.dumps({"pass": False, "error": str(exc)}, indent=2) + "\n")
        raise
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
