"""Frozen Shift MQ primary, bucket imbalance and cross-engine equivalence."""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import statistics

import numpy as np

from native.dli.experiments.analyze_r3_shift import BATCHES, QUERIES, postgres_arms, qdrant_arm, shift_contrast

MARGIN_PP = 2.0
# Student t .95 quantile with 999 degrees of freedom. The freeze requires
# exactly 1000 pairs per batch, so the cutoff is fixed across all 20 tests.
T95_DF999 = 1.646380345426


def read_rows(path):
    with path.open(encoding="utf-8") as source:
        for line in source:
            yield json.loads(line)


def file_hash(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def verify_plan_identity(pg_plan, qdrant_plan):
    # Corpus and query *paths* differ across engines. These manifest entries
    # bind the actual replay operations and query bytes.
    left, right = (json.loads((path / "plan.json").read_text()) for path in (pg_plan, qdrant_plan))
    for key in ("scenario", "rows", "seed", "batches", "meta", "gold_rule", "files"):
        if left[key] != right[key]:
            raise ValueError(f"Qdrant and PostgreSQL plan differ in {key}")
    query_file = "mq.queries.f32"
    expected = left["files"][query_file]
    # The Qdrant archive preserves its original plan and its payload
    # hashes. Verify that plan against the archive manifest separately.
    if file_hash(pg_plan / query_file) != expected:
        raise ValueError("MQ query payload does not match the shared plan")
    qdrant_payload = qdrant_plan / query_file
    if qdrant_payload.exists() and file_hash(qdrant_payload) != expected:
        raise ValueError("Qdrant MQ query payload does not match its plan")
    return expected


def verify_qdrant_archive(root):
    if not (root / "COMPLETE.json").is_file():
        raise ValueError("Qdrant archive is missing its completion marker")
    entries = {}
    with (root / "SHA256SUMS").open(encoding="utf-8") as source:
        for line in source:
            checksum, name = line.rstrip("\n").split(maxsplit=1)
            entries[name.removeprefix("./")] = checksum
    required = ["plans/shift/plan.json", *(f"shift-E1/batch_{i:02d}/rows.jsonl" for i in BATCHES)]
    for name in required:
        if name not in entries or file_hash(root / name) != entries[name]:
            raise ValueError(f"Qdrant archive checksum mismatch: {name}")


def paired_tost(postgres, qdrant):
    shape = (len(BATCHES), len(QUERIES))
    if postgres.shape != shape or qdrant.shape != shape:
        raise ValueError("TOST requires all 20 batches of 1000 paired MQ test queries")
    diff = 100 * (postgres - qdrant)
    centers = diff.mean(axis=1)
    widths = T95_DF999 * diff.std(axis=1, ddof=1) / np.sqrt(len(QUERIES))
    rows = []
    for batch, (mean, width) in enumerate(zip(centers, widths)):
        lower, upper = float(mean - width), float(mean + width)
        rows.append({"batch":batch, "delta_pp":float(mean), "ci90_pp":[lower, upper],
                     "equivalent": -MARGIN_PP < lower and upper < MARGIN_PP})
    return {"margin_pp": MARGIN_PP, "queries_per_batch":len(QUERIES),
            "all_batches_equivalent":all(row["equivalent"] for row in rows), "per_batch":rows}


def bucket_size(counts):
    total = sum(counts)
    return {"maximum":max(counts), "mean":total / len(counts),
            "nonempty":sum(count > 0 for count in counts), "max_over_mean":max(counts) * len(counts) / total
            if total else None}


def window_buckets(root):
    purchases = {}
    for row in read_rows(root / "replay" / "bucket_selections.jsonl"):
        if row["panel"] != "mq":
            continue
        key = row["arm"], row["batch"]
        counts = Counter(level for level, _, _ in row["selected"])
        purchases.setdefault(key, []).append((counts, row["scored"]))
    publications = {
        arm:list(read_rows(root / "replay" / f"publications-{arm}.jsonl")) for arm in ("e1", "e1r")
    }
    for snapshot in read_rows(root / "replay" / "bucket_census.jsonl"):
        arm, batch = snapshot["arm"], snapshot["batch"]
        observations = purchases[(arm, batch)]
        if len(observations) != len(QUERIES):
            raise ValueError(f"incomplete MQ bucket purchases for {arm}/{batch}")
        levels = []
        for level in snapshot["levels"]:
            number = level["level"]
            slots = bucket_size([bucket["slots"] for bucket in level["buckets"]])
            live = bucket_size([bucket["live"] for bucket in level["buckets"]])
            generation = snapshot["generation"]
            trained = next(ev for ev in reversed(publications[arm])
                           if ev["generation"] <= generation and ev["target_level"] == number
                           and not ev["model_reused"])
            if trained["model_sha256"] != level["model_sha256"]:
                raise ValueError(f"router history disagrees with census for {arm}/{batch}/{number}")
            bought = [counter[number] for counter, _ in observations]
            levels.append({"level":number, "allocated_buckets":len(level["buckets"]),
                           "slots":slots, "live_postings":live, "model_sha256":level["model_sha256"],
                           "router_age_publications":generation - trained["generation"],
                           "mq_50k_buckets_bought":{"mean":statistics.mean(bought),
                                                    "min":min(bought), "max":max(bought)}})
        yield {"arm":arm, "batch":batch, "levels":levels, "generation":snapshot["generation"],
               "mean_mq_50k_scored":statistics.mean(scored for _, scored in observations)}


def bucket_imbalance(archives, contrast):
    snapshots = [row for root in archives for row in window_buckets(root)]
    by_arm_batch = {(row["arm"], row["batch"]):row["levels"] for row in snapshots}
    if len(snapshots) != 2 * len(BATCHES) or set(by_arm_batch) != {
        (arm, batch) for arm in ("e1", "e1r") for batch in BATCHES
    }:
        raise ValueError("incomplete or duplicate R3b snapshots")
    pairs = []
    for row in contrast["per_batch"]:
        batch = row["batch"]
        values = [next((level["slots"]["max_over_mean"] for level in by_arm_batch[(arm, batch)]
                        if level["level"] == 2), None) for arm in ("e1", "e1r")]
        if None not in values:
            pairs.append({"batch":batch, "e1":values[0], "e1r":values[1],
                          "imbalance_difference":values[0] - values[1], "recall_gain_pp":row["delta_pp"]})
    x, y = ([row[key] for row in pairs] for key in ("imbalance_difference", "recall_gain_pp"))
    correlation = statistics.correlation(x, y) if len(x) >= 2 and max(x) != min(x) and max(y) != min(y) else None
    return {"level2_eligible_batches":len(pairs), "level2_pearson_r_descriptive":correlation,
            "level2_pairs":pairs, "snapshots":sorted(snapshots, key=lambda r: (r["batch"], r["arm"]))}


def training_cost(archives):
    # The last window replays all 20 batches with both arms on one node.
    # Counting earlier windows too would count repeat prefix publications.
    last = next(root for root in archives
                if json.loads((root / "validation.json").read_text())["primary_window"][-1] == BATCHES[-1])
    costs = {}
    for arm in ("e1", "e1r"):
        training = [event["training"] for event in read_rows(last / "replay" / f"publications-{arm}.jsonl")
                    if event["training"] is not None]
        costs[arm] = {"trainings":len(training),
                      "trainer_wall_s":sum(event["trainer_wall_seconds"] for event in training)}
    return {"archive":last.name, "arms":costs,
            "e1r_over_e1":costs["e1r"]["trainer_wall_s"] / costs["e1"]["trainer_wall_s"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postgres", nargs=4, type=Path, required=True, metavar="VERIFIED_ARCHIVE")
    parser.add_argument("--qdrant", type=Path, required=True, metavar="VERIFIED_SHIFT_ARCHIVE")
    args = parser.parse_args()
    verify_qdrant_archive(args.qdrant)
    hashes = {verify_plan_identity(root / "plan", args.qdrant / "plans" / "shift") for root in args.postgres}
    if len(hashes) != 1:
        raise ValueError("the four windows must share their MQ query bytes")
    e1r, e1 = postgres_arms(args.postgres)
    contrast = shift_contrast(e1r, e1)
    imbalance = bucket_imbalance(args.postgres, contrast)
    contrast["training_cost"] = training_cost(args.postgres)
    contrast["realized_work"] = [
        {key:row[key] for key in ("arm", "batch", "mean_mq_50k_scored")} for row in imbalance["snapshots"]
    ]
    report = {"mq_query_sha256":hashes.pop(), "qdrant_archive_manifest_sha256":file_hash(args.qdrant / "SHA256SUMS"),
              "r3a":contrast, "r3b":imbalance,
              "equivalence":paired_tost(e1, qdrant_arm(args.qdrant / "shift-E1"))}
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
