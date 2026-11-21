"""Independently check the archived compute-node SQL and publication evidence."""
import argparse
import json
from pathlib import Path


def read_lines(file):
    return [json.loads(line) for line in file.read_text().splitlines()]


def scans(plan):
    node = plan["Node Type"]
    result = {(node, plan.get("Index Name"))} if node.endswith("Scan") else set()
    for child in plan.get("Plans", []):
        result.update(scans(child))
    return result


def validate(directory):
    summary = json.loads((directory / "validation.json").read_text())
    events = read_lines(directory / "events.jsonl")
    audits = read_lines(directory / "audits.jsonl")

    if (summary["status"] != "passed" or summary["rows"] != 15000 or summary["dimension"] != 768
            or summary["final_generation"] != 4 or not summary["interrupted_publication_wal_flushed"]
            or summary["ordered_audits"] != len(audits) or summary["committed_publications"] != len(events)):
        raise ValueError("unexpected preflight summary")
    if [(event["generation"], event["entries"], event["assigned"], event["model_reused"])
            for event in events] != [(2, 5000, 5000, False), (3, 10000, 5000, True), (4, 15000, 5000, True)]:
        raise ValueError("unexpected publication schedule")
    if len({(event["model_root"], event["model_sha256"]) for event in events}) != 1:
        raise ValueError("router identity differs across publications")
    training = events[0]["training"]
    if (training["export_chunk_rows"] != 1024 or training["model_sha256"] != events[0]["model_sha256"]
            or any(event["training"] is not None for event in events[1:])):
        raise ValueError("unexpected training evidence")

    if [a["phase"] for a in audits] != ["before_crash", "after_recovery", "after_retry"]:
        raise ValueError("missing recovery query evidence")
    for audit in audits:
        if (audit["actual"] != audit["exact"] or len(set(audit["actual"])) != 30
                or audit["actual"] != audits[0]["exact"]
                or scans(audit["exact_plan"][0]["Plan"]) != {("Seq Scan", None)}
                or scans(audit["plan"][0]["Plan"]) != {("Index Scan", "temporal_idx")}):
            raise ValueError(f"invalid SQL evidence at {audit['phase']}")

    with (directory / "server.log").open(encoding="utf-8") as log:
        if not any("automatic recovery in progress" in line for line in log):
            raise ValueError("PostgreSQL automatic recovery is absent from the server log")
    return {"status": "passed", "verified_publications": 3, "verified_ordered_queries": 3}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(validate(parser.parse_args().directory)))
