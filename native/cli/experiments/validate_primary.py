"""Independently validate CLI result artifacts against a sealed replication plan."""

import argparse
from collections import defaultdict
import math
from pathlib import Path
import struct

import numpy as np

from native.cli.experiments.replication_contract import Inputs, emit, lines, live_digest, require, sha_file

RECEIPTS = ("run", "batches", "rows", "oracle", "plans", "stored")


def take(stream, **keys):
    item = next(stream, None)
    require(item is not None and all(item.get(key) == value for key, value in keys.items()),
            f"missing, duplicate or misordered result at {keys}")
    return item


def check_plan(plan, approximate):
    stack = [plan]
    scans = []
    while stack:
        node = stack.pop()
        if node.get("Relation Name") == "cli_primary":
            scans.append(node)
        stack.extend(node.get("Plans", ()))
    require(len(scans) == 1, "result must have one indexed relation scan")
    scan = scans[0]
    if approximate:
        require(scan.get("Index Name") == "cli_primary_idx" and scan["Node Type"] == "Index Scan",
                "ANN plan does not name the native CLI index")
    else:
        require(scan["Node Type"] == "Seq Scan", "ground-truth scan is not independent")


def audit_oracle(corpus, ids, query, truth, k, epsilon):
    """Full Float64 audit on a fixed query per panel, independent of SQL."""
    query = query.astype(np.float64)
    query /= np.linalg.norm(query)
    distances = np.empty(len(ids), dtype=np.float64)
    for start in range(0, len(ids), 8192):
        stop = min(start + 8192, len(ids))
        stored = corpus[ids[start:stop] - 1].astype(np.float64)
        distances[start:stop] = 1 - stored @ query / np.linalg.norm(stored, axis=1)
    boundary = np.partition(distances, k - 1)[k - 1]
    # SQL uses its own cosine kernel. Independently reject any difference
    # beyond the declared tolerance, including a moved rank-30 boundary.
    require(abs(boundary - truth["threshold_distance"]) <= epsilon / 4, "Float64 boundary audit failed")
    difference = epsilon / 2
    certain = set(ids[distances < boundary + epsilon - difference].tolist())
    possible = set(ids[distances <= boundary + epsilon + difference].tolist())
    require(certain <= set(truth["ties"]) <= possible, "Float64 tie-set audit failed")


def stored_sample(stream, inputs, live, batch):
    n = min(1000, len(live))
    ids = live[np.linspace(0, len(live) - 1, n, dtype=np.int64)]
    for point in ids.tolist():
        row = take(stream, batch=batch, id=point)
        raw = bytes.fromhex(row["halfvec_network_hex"])
        wanted = struct.pack(">HH", inputs.dims, 0) + inputs.corpus[point - 1].astype(">f2").tobytes()
        require(raw == wanted, "sampled native halfvec bytes do not match archived corpus")
    return n


def verify_batch(row, claim, job, previous):
    n = claim["live_count"]
    require(row["live_count"] == n and row["live_sha256"] == claim["live_sha256"], "live ledger differs")
    sizes = row["bucket_sizes"]
    require(len(sizes) == row["allocated_buckets"] and all(type(v) is int and v >= 0 for v in sizes)
            and sum(sizes) == n, "invalid persisted live bucket census")
    for key in ("model_sha256", "preparation_digest"):
        require(len(bytes.fromhex(row[key])) == 32, f"invalid {key}")
    if previous is not None:
        publication = row["publication"]
        require(publication in ("published", "noop", "idle_empty"), "invalid isolated publication outcome")
        require(row["selected_generation"] == previous["selected_generation"] + (publication == "published"),
                "recorded generation did not advance exactly once")
        if job["arm"] == "C-CLI":
            require(row["routing"] == "centroid" and all(row[key] is None for key in
                    ("entropy", "drift", "replay_rows", "fine_tune_epochs_run", "routing_loss")),
                    "invalid centroid maintenance receipt")
        else:
            require(row["spec_sha256"] == job["spec_sha256"] and row["replay_fraction"] == [2, 100]
                    and row["replay_target"] == n // 50 and row["fine_tune_epochs_configured"] == 20,
                    "frozen maintenance settings differ")
            count = row["replay_rows"]
            require(count == sum(row["replay_quotas"].values())
                    and 0 <= count <= min(row["replay_target"], row["replay_eligible"])
                    and row["fine_tune_epochs_run"] in (0, 20), "invalid replay or epoch record")
    else:
        require(row["selected_generation"] == 1 and row["publication"] == "build", "invalid build generation")


def validate(inputs, output):
    streams = {name: lines(output / f"{name}.jsonl") for name in RECEIPTS}
    take(streams["run"], job=inputs.job)
    live = np.zeros(inputs.rows + 1, dtype=bool)
    count = defaultdict(int)
    worst = 1.0
    previous = None
    for batch, claim in enumerate(inputs.batches[:inputs.last + 1]):
        new, deleted = inputs.mutations(batch)
        require(not live[new].any(), "input replay repeated an insertion")
        live[new] = True
        require(live[deleted].all(), "input replay contains an absent deletion")
        live[deleted] = False
        ids = np.flatnonzero(live).astype(np.int64)
        require(len(ids) == claim["live_count"] and live_digest(ids) == claim["live_sha256"],
                "independent heap ledger replay failed")
        batch_row = take(streams["batches"], batch=batch)
        verify_batch(batch_row, claim, inputs.job, previous)
        previous = batch_row
        if batch < inputs.first:
            continue
        if batch in (inputs.first, inputs.last):
            count["stored_samples"] += stored_sample(streams["stored"], inputs, ids, batch)
        for panel_name in inputs.panels:
            exhaustive = []
            panel = inputs.panel(batch, panel_name)
            for i, (qid, query, source) in enumerate(zip(panel.ids, panel.queries, panel.source_gold)):
                key = {"batch": batch, "panel": panel_name, "position": i, "query_id": int(qid)}
                actual = take(streams["oracle"], **key)
                check_plan(take(streams["plans"], **key, budget=None)["plan"], False)
                top, ties = actual["top"], actual["ties"]
                require(len(top) == inputs.k and ties[:inputs.k] == top and len(ties) == len(set(ties))
                        and all(1 <= x <= inputs.rows and live[x] for x in ties)
                        and actual["source"] == source.tolist(), "invalid gold or source membership")
                require(math.isfinite(actual["threshold_distance"]) and math.isfinite(actual["best_distance"])
                        and actual["best_distance"] <= actual["threshold_distance"], "invalid gold scores")
                if i == 0:
                    audit_oracle(inputs.corpus, ids, query, actual, inputs.k, inputs.epsilon)
                    count["float64_audits"] += 1
                ties = set(ties)
                prior_work = 0
                for budget in inputs.budgets(batch, panel_name, i, len(panel.ids)):
                    row = take(streams["rows"], **key, budget=budget)
                    check_plan(take(streams["plans"], **key, budget=budget)["plan"], True)
                    counters = row["counters"]
                    work = counters["scored"]
                    returned, distances = row["returned"], row["distances"]
                    require(counters["generation"] == batch_row["selected_generation"]
                            and counters["logits"] == batch_row["allocated_buckets"]
                            and 0 <= counters["buckets"] <= counters["logits"]
                            and prior_work <= work <= len(ids)
                            and work >= min(budget, len(ids))
                            and work <= counters["visibility_probes"]
                            and counters["slots"] == counters["tombstones"] + counters["visibility_probes"],
                            "work, visibility or selected generation mismatch")
                    require(len(returned) == len(distances) == min(inputs.k, work)
                            and len(returned) == len(set(returned))
                            and all(1 <= x <= inputs.rows and live[x] for x in returned)
                            and all(math.isfinite(d) and 0 <= d <= 2 for d in distances)
                            and list(zip(distances, returned)) == sorted(zip(distances, returned)),
                            "invalid returned IDs or SQL order")
                    hits = set(returned)
                    g1 = len(hits & ties) / inputs.k
                    for metric, expected in (("g1", g1), ("strict_recall", len(hits & set(top)) / inputs.k),
                                             ("source_recall", len(hits & set(source.tolist())) / inputs.k)):
                        require(math.isclose(expected, row[metric], abs_tol=1e-12),
                                f"reported {metric} differs from raw IDs")
                    if budget == inputs.exhaustive:
                        require(work == len(ids) and counters["buckets"] == counters["logits"],
                                "control did not score all visible IDs through CLI")
                        exhaustive.append(g1)
                    prior_work = work
                    count["queries_at_budget"] += 1
            mean = math.fsum(exhaustive) / len(exhaustive)
            require(mean >= 0.999, "per-panel exhaustive known answer failed")
            worst = min(worst, mean)
            count["batch_panels"] += 1
        count["batches"] += 1
    require(all(next(s, None) is None for s in streams.values()), "unexpected trailing results")
    return {"passed": True, "job": inputs.job, "window": [inputs.first, inputs.last], "counts": dict(count), "minimum_exhaustive_g1": worst,
            "receipt_sha256": {name: sha_file(output / f"{name}.jsonl") for name in RECEIPTS}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--fixture", action="store_true")
    args = p.parse_args()
    receipt = validate(Inputs(args.inputs, args.fixture), args.output)
    with (args.output / "validation.json").open("x") as stream:
        emit(stream, receipt)
    print(f"Independent CLI gate passed: {receipt['counts']}")


if __name__ == "__main__":
    main()
