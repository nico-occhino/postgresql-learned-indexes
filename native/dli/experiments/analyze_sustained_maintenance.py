"""Summarize sampled backlog and stale work from a validated maintenance pair."""
import argparse
import json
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
        result["backlog_timeline"] = backlog_windows(rows(root / "backlog.jsonl"), start)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    print(json.dumps(analyze(parser.parse_args().archive), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
