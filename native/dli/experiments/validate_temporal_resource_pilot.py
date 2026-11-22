"""Replay a temporal resource pilot from its small, independently archived artifacts."""
import argparse
import hashlib
import json
from pathlib import Path

from native.dli.compaction_plan import plan_drain
from native.dli.experiments.validate_temporal_compute_preflight import read_lines, scans
from native.dli.temporal_policy import sample_size
from native.dli.experiments.recycling_evidence import validate_recycling

FULL_CORPUS_ROWS = 10_120_191


def supports_expected_rows(rows):
    """Accept complete 5K prefixes and the canonical corpus's 191-row tail."""
    return rows >= 5_000 and (rows % 5_000 == 0 or rows == FULL_CORPUS_ROWS)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(directory, expected_rows, *, checksum_name="ARTIFACTS.SHA256"):
    artifact_names = {"validation.json", "publications.jsonl", "audits.jsonl", "resources.jsonl"}
    # The optional query-quality phase adds its own files; validate_temporal_quality checks them.
    optional_names = {f"quality-{kind}.jsonl" for kind in ("exact", "timed", "work", "plans")}
    hashes = {}
    for line in (directory / checksum_name).read_text().splitlines():
        sha, name = line.split()
        require(name in artifact_names | optional_names and name not in hashes, "unexpected or duplicate artifact")
        hashes[name] = sha
    require(artifact_names <= hashes.keys(), "missing artifact digest")
    require(not (hashes.keys() & optional_names) or optional_names <= hashes.keys(),
            "incomplete quality artifact set")
    for name, sha in hashes.items():
        with (directory / name).open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == sha, f"checksum mismatch for {name}")

    summary = json.loads((directory / "validation.json").read_text())
    events = read_lines(directory / "publications.jsonl")
    samples = read_lines(directory / "resources.jsonl")
    audits = read_lines(directory / "audits.jsonl")
    published_rows = 5000 * len(events)
    buffered_rows = expected_rows - published_rows
    require(summary["status"] == "passed" and summary["rows"] == expected_rows
            and 0 <= buffered_rows < 5000 and summary.get("final_buffered_rows", 0) == buffered_rows
            and len(events) == len(samples) == summary["publications"],
            "unexpected resource run population")

    levels, routers = [], {}
    for step, (event, sample) in enumerate(zip(events, samples), 1):
        plan = plan_drain(5000, 10, 5000, levels)
        level = plan.target_level
        require(event["published"] and event["generation"] == step + 1 and event["iteration"] == step
                and event["target_level"] == level and event["buckets"] == 10 ** level
                and event["retained_levels"] == sum(count > 0 for count in levels[level:])
                and event["entries"] == plan.output_points
                and event["assigned"] == plan.output_points - plan.target_existing_points,
                f"invalid publication {step}")
        require(sample["iteration"] == step and sample["index_bytes"] == event["index_bytes"]
                and min(sample["free_bytes_before"], sample["free_bytes_after"]) >= summary["scratch_reserve_bytes"]
                and sample["backend_rss_kib_high_water"] > 0, f"invalid resource sample {step}")
        identity = event["model_root"], event["model_sha256"]
        training = event["training"]
        if plan.target_existing_points:
            require(event["model_reused"] and identity == routers[level] and training is None,
                    f"invalid router reuse at {step}")
        else:
            require(not event["model_reused"] and training and training["model_sha256"] == identity[1]
                    and training["shape"] == [768, 128, 10 ** level] and training["population"] == plan.output_points
                    and training["sample_count"] == sample_size(plan.output_points, 10 ** level),
                    f"invalid training evidence at {step}")
        levels.extend([0] * max(0, level - len(levels)))
        levels[:level] = [0] * (level - 1) + [plan.output_points]
        routers[level] = identity

    require(levels == summary["final_level_populations"] and sum(levels) == published_rows
            and sum(event["entries"] for event in events) == summary["learned_postings_written"]
            and sum(event["wal_bytes"] for event in events) == summary["maintenance_wal_bytes"]
            and sum(event["training"] is not None for event in events) == summary["training_events"]
            and summary["index_bytes"] >= events[-1]["index_bytes"]
            and summary["index_peak_bytes"] >= max(event["index_bytes"] for event in events)
            and summary["index_peak_bytes"] >= summary["index_bytes"]
            and max(sample["backend_rss_kib_high_water"] for sample in samples) == summary["backend_peak_rss_kib"],
            "summary disagrees with raw evidence")
    require([audit["qid"] for audit in audits] == [1, 1001, 1002], "missing exhaustive query evidence")
    for audit in audits:
        require(len(set(audit["actual"])) == len(set(audit["exact"])) == len(audit["exact_scores"]) == 30
                and audit["actual_scores"] == audit["exact_scores"] == sorted(audit["exact_scores"])
                and audit["ordered_ids_match"] == (audit["actual"] == audit["exact"])
                and scans(audit["exact_plan"][0]["Plan"]) == {("Seq Scan", None)}
                and scans(audit["plan"][0]["Plan"]) == {("Index Scan", "temporal_idx")},
                f"invalid exhaustive query {audit['qid']}")

    if "posting_pool_wal_bytes" in events[0]:
        validate_recycling(events, summary["final_page_census"])
    deep = [event for event in events if event["target_level"] >= 3]
    require(summary["deep_publications"] == deep, "deep-publication summary disagrees with ledger")
    if expected_rows == 5_500_000:
        require(events[-1]["target_level"] == 4 and events[-1]["assigned"] == 5_500_000,
                "first level-four publication is missing")
    return {"status": "passed", "rows": expected_rows, "verified_publications": len(events),
            "verified_exhaustive_score_orders": len(audits),
            "tie_permutations": sum(not audit["ordered_ids_match"] for audit in audits),
            "largest_level": max(event["target_level"] for event in events)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--expected-rows", type=int, required=True)
    parser.add_argument("--checksum-name", default="ARTIFACTS.SHA256",
                        help="checksum manifest filename (PBS archives rename the driver's manifest)")
    args = parser.parse_args()
    if not supports_expected_rows(args.expected_rows):
        parser.error("expected rows must be a positive 5,000-row multiple or the full 10,120,191-row corpus")
    print(json.dumps(validate(args.directory, args.expected_rows, checksum_name=args.checksum_name)))
