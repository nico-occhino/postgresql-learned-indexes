"""Summarize sampled backlog and stale work from a validated maintenance pair."""
import argparse
import json
from math import comb
from pathlib import Path

import numpy as np

from native.dli.experiments.validate_sustained_maintenance import rows, summarize


def percentiles(values):
    return np.percentile(values, [50, 95, 99]).tolist() if values else None


def backlog_windows(samples, start, width=30):
    """Align samples to scheduled arrivals and keep unavailable samples explicit."""
    windows = {}
    for row in samples:
        index = int((row["sample"] - start) // width)
        windows.setdefault(index, []).append(row["state"])
    timeline = []
    for index, states in sorted(windows.items()):
        available = [state for state in states if state is not None]
        entries = [state["buffer_entries"] for state in available]
        timeline.append({
            "from_s": index * width,
            "until_s": (index + 1) * width,
            "samples": len(states),
            "unavailable": len(states) - len(available),
            "ready_observed": sum(state["ready"] for state in available),
            "median_buffer_entries": float(np.median(entries)) if entries else None,
            "peak_buffer_entries": max(entries) if entries else None,
        })
    return timeline


def writer_p99_sensitivity(locked, unlocked, block=30, replicates=10_000):
    """Exploratory paired resampling of schedule blocks, not repeat-run uncertainty."""
    keys = list(range(len(locked)))
    if (len(locked) != len(unlocked) or not keys or len(keys) % block
            or any([row["batch"] for row in arm] != keys for arm in (locked, unlocked))):
        raise ValueError("writer schedule blocks do not match")
    durations = np.array([[1000 * (row["end"] - row["start"]) for row in arm]
                          for arm in (locked, unlocked)]).reshape(2, -1, block)
    blocks = durations.shape[1]
    indices = np.random.default_rng(20261126).integers(0, blocks, size=(replicates, blocks))
    draws = durations[:, indices, :].reshape(2, replicates, -1)
    difference = np.percentile(draws[1], 99, axis=1) - np.percentile(draws[0], 99, axis=1)
    return {
        "difference_ms": float(np.percentile(durations[1], 99) - np.percentile(durations[0], 99)),
        "exploratory_interval_ms": np.percentile(difference, [2.5, 97.5]).tolist(),
        "block_size": block,
        "replicates": replicates,
        "seed": 20261126,
    }


def analyze(archive):
    if not (archive / "COMPLETE").is_file() or (archive / "FAILED").exists():
        raise ValueError("analysis requires a verified completion archive")
    replay = archive / "replay"
    verified = summarize(replay)
    if verified["fixture"] or verified != json.loads((archive / "validation.json").read_text()):
        raise ValueError("independent validation did not reproduce the primary report")
    writes = {}
    for mode, result in verified["modes"].items():
        root = replay / mode
        writes[mode] = rows(root / "writes.jsonl")
        start = writes[mode][0]["scheduled"]
        samples = rows(root / "backlog.jsonl")
        observed = [row["state"]["buffer_entries"] for row in samples if row["state"] is not None]
        result["backlog_timeline"] = backlog_windows(samples, start)
        result["mean_observed_buffer_entries"] = float(np.mean(observed))
        result["observed_backlog_samples"] = len(observed)
        stale = [row for row in rows(root / "maintenance-load.jsonl") if row.get("stale_training_source")]
        if any(row.get("training") is None for row in stale):
            raise ValueError("stale training event is missing its trainer evidence")
        result["stale_trainer_wall_s"] = sum(row["training"]["trainer_wall_seconds"] for row in stale)
        result["stale_maintenance_wall_s"] = sum(row["maintenance_ms"] / 1000 for row in stale)
        result["publication_delay_percentiles_s"] = percentiles(result["first_observed_ready_to_event_s"])
    locked = verified["modes"]["locked"]
    unlocked = verified["modes"]["unlocked"]
    verified["writer_p99_sensitivity"] = writer_p99_sensitivity(writes["locked"], writes["unlocked"])
    verified["locked_first_criterion"] = {
        "exact_and_recovery_pass": True,
        "unlocked_drained_within_5min": unlocked["post_request_drain_s"] <= 300,
        "unlocked_writer_service_p99_lower": unlocked["write"]["service_ms"][2] < locked["write"]["service_ms"][2],
    }
    return verified


def paired_sign_test(differences):
    positive = sum(value > 0 for value in differences)
    negative = sum(value < 0 for value in differences)
    valid = positive + negative
    exact = min(1.0, 2 * sum(comb(valid, i) for i in range(min(positive, negative) + 1)) / 2**valid)
    return {"positive": positive, "negative": negative, "ties": len(differences) - valid,
            "median_delta_ms": float(np.median(differences)), "p_two_sided": exact}


def replication(archives):
    if len(archives) != 5 or len({path.name for path in archives}) != 5:
        raise ValueError("five distinct admitted pair archives are required")
    if not archives[0].name.startswith("26001647."):
        raise ValueError("the original accepted pair must be first")
    reports = []
    for pair, archive in enumerate(archives, start=1):
        frozen_order = ["locked", "unlocked"] if pair % 2 else ["unlocked", "locked"]
        spec = json.loads((archive / "replay/input.json").read_text())
        if spec["order"] != frozen_order:
            raise ValueError(f"wrong frozen run order in pair {pair}")
        report = analyze(archive)
        reports.append({"pair": pair, "job": archive.name, "order": frozen_order,
                        "node": (archive / "host.txt").read_text().splitlines()[0],
                        "difference_ms": report["writer_p99_sensitivity"]["difference_ms"],
                        "modes": report["modes"]})
    differences = [row["difference_ms"] for row in reports]
    return {"pairs": reports, "five_pair_sign_test": paired_sign_test(differences),
            "new_pairs_only_sign_test": paired_sign_test(differences[1:])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="+")
    args = parser.parse_args()
    result = analyze(args.archive[0]) if len(args.archive) == 1 else replication(args.archive)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
