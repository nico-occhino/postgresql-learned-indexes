"""Frozen R3a and same-query-index sensitivity contrast for Shift MQ."""

import argparse
import json
from pathlib import Path

import numpy as np

from native.dli.experiments.r3_primary_spec import WINDOWS
from native.dli.experiments.r3_validation import paired_batch_difference

BUDGET = 50_000
BATCHES = range(20)
QUERIES = range(1_000)
SEED = 20261121
RESAMPLES = 10_000


def grid_from_rows(paths, select):
    """Require complete pairing keys before constructing recall vectors."""
    batches = {batch: {} for batch in BATCHES}
    for batch_hint, path in paths:
        with path.open(encoding="utf-8") as source:
            for line in source:
                item = select(json.loads(line), batch_hint)
                if item is None:
                    continue
                batch, query, recall = item
                if batch not in batches or query not in QUERIES or query in batches[batch]:
                    raise ValueError(f"invalid or duplicate pairing key {batch}/{query}")
                if not 0 <= recall <= 1:
                    raise ValueError(f"invalid recall on {batch}/{query}")
                batches[batch][query] = recall
    if any(len(rows) != len(QUERIES) for rows in batches.values()):
        raise ValueError("incomplete Shift MQ pairs")
    return np.array([[batches[batch][query] for query in QUERIES] for batch in BATCHES])


def qdrant_arm(directory):
    def select(row, batch):
        if row["policy"] == "mdn_code" and row["set"] == "mq" and row["budget"] == BUDGET:
            return batch, row["query"], row["recall30"] / 30

    paths = ((batch, directory / f"batch_{batch:02d}" / "rows.jsonl") for batch in BATCHES)
    return grid_from_rows(paths, select)


def postgres_arms(archives):
    seen = set()
    paths = []
    for root in archives:
        if not (root / "COMPLETE").is_file():
            raise ValueError(f"archive has no completion record: {root}")
        report = json.loads((root / "validation.json").read_text(encoding="utf-8"))
        window = tuple(report["primary_window"])
        if (report["scenario"] != "shift" or report["primary_panel"] != "mq"
                or report["arms"] != ["e1", "e1r"] or not report["known_answer_pass"]
                or window not in WINDOWS["shift"] or window in seen):
            raise ValueError(f"wrong or duplicate Shift MQ archive: {root}")
        seen.add(window)
        paths.append((window, root / "replay" / "rows.jsonl"))
    if seen != set(WINDOWS["shift"]):
        raise ValueError("all frozen Shift MQ windows are required")

    def read_arm(arm):
        def select(row, window):
            if row["arm"] == arm and row["panel"] == "mq" and row["setting"] == BUDGET:
                if not window[0] <= row["batch"] <= window[1]:
                    raise ValueError("archived row falls outside its window")
                return row["batch"], row["query"], row["recall"]
        return grid_from_rows(paths, select)

    return read_arm("e1r"), read_arm("e1")


def shift_contrast(e1r, e1):
    expected = (len(BATCHES), len(QUERIES))
    if e1r.shape != expected or e1.shape != expected:
        raise ValueError("R3a requires all 20 complete, paired MQ batches")
    point, ci = paired_batch_difference(e1r, e1, seed=SEED, resamples=RESAMPLES)
    # MQ repeats the same query IDs across batches. Draw indices once per
    # resample so each selected query stays paired across the whole stream.
    query_means = (e1r - e1).mean(axis=0)
    shared_draws = np.random.default_rng(SEED).integers(0, len(QUERIES), size=(RESAMPLES, len(QUERIES)))
    shared_ci = 100 * np.percentile(query_means[shared_draws].mean(axis=1), [2.5, 97.5])
    delta, lower, upper = 100 * point, 100 * ci[0], 100 * ci[1]
    if delta >= 2 and lower > 0:
        decision = "supported"
    elif (upper - lower) / 2 > 2:
        decision = "inconclusive"
    else:
        decision = "not supported"
    return {
        "budget": BUDGET, "bootstrap_seed": SEED, "resamples": RESAMPLES,
        "queries_per_batch": len(QUERIES), "batch_count": len(BATCHES),
        "delta_pp": delta, "ci95_pp": [lower, upper],
        "shared_query_index_ci95_pp": shared_ci.tolist(), "r3a_decision": decision,
        "per_batch": [
            {"batch": int(batch), "e1_recall30": float(e1[batch].mean()),
             "e1r_recall30": float(e1r[batch].mean()),
             "delta_pp": float(100 * (e1r[batch] - e1[batch]).mean())}
            for batch in BATCHES
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--postgres", nargs=4, type=Path, metavar="VERIFIED_ARCHIVE")
    source.add_argument("--qdrant-fixture", type=Path, metavar="SHIFT_ARCHIVE")
    args = parser.parse_args()
    if args.postgres:
        arms = postgres_arms(args.postgres)
    else:
        arms = tuple(qdrant_arm(args.qdrant_fixture / f"shift-{arm}") for arm in ("E1R", "E1"))
    report = shift_contrast(*arms)
    report["source"] = "postgres" if args.postgres else "qdrant_known_answer"
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
