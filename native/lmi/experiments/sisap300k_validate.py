"""Validate complete-corpus truth, plans and holdout operating points."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from qdrant_router import load_router
from sisap300k_prepare import check_router_pin


TARGETS = ((0.90, 0.88), (0.95, 0.92))
EXPECTED_300K = {
    "exact": (0,),
    "ivfflat": (4, 16, 32, 64, 128),
    "hnsw": (40, 80, 160, 320),
    "lmi": (8, 16, 32, 64, 128, 548),
    "lmi_cached": (8, 16, 32, 64, 128, 548),
}


def csv_rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unit(values):
    return values / np.linalg.norm(values, axis=1, keepdims=True)


def route_values(values, precision):
    # Halfvec builds and scans route the pgvector-normalized, re-rounded value.
    x = unit(values.astype(np.float64)).astype(np.float32)
    return x.astype(np.float16).astype(np.float32) if precision == "halfvec" else x


def logits(values, layers):
    w1, b1, w2, b2 = layers
    return np.maximum(values @ w1.T + b1, 0) @ w2.T + b2


def references(emb, queries, precision, layers):
    # The independent oracle accumulates cosine in float64. Keep only each
    # block's top 31 and merge, retaining the first score outside the cutoff.
    q_unit = unit(queries.astype(np.float64))
    ranks = np.argsort(-logits(route_values(queries, precision), layers), axis=1, kind="stable")
    assigned = np.empty(len(emb), dtype=np.int32)
    best_ids = np.empty((0, len(queries)), dtype=np.int32)
    best_scores = np.empty((0, len(queries)), dtype=np.float64)
    for start in range(0, len(emb), 4096):
        x = emb[start:start + 4096]
        if precision == "halfvec":
            x = x.astype(np.float16)
        assigned[start:start + len(x)] = logits(route_values(x, precision), layers).argmax(axis=1)
        scores = unit(x.astype(np.float64)) @ q_unit.T
        # Input and merged blocks are ordered by ID within an exact score tie.
        indices = np.argsort(-scores, axis=0, kind="stable")[:31]
        best_scores = np.concatenate((best_scores, np.take_along_axis(scores, indices, axis=0)))
        best_ids = np.concatenate((best_ids, (indices + start + 1).astype(np.int32)))
        take = np.argsort(-best_scores, axis=0, kind="stable")[:31]
        best_scores = np.take_along_axis(best_scores, take, axis=0)
        best_ids = np.take_along_axis(best_ids, take, axis=0)
    return best_ids.T, best_scores.T, assigned, ranks


def plan_nodes(root):
    yield root
    for child in root.get("Plans", []):
        yield from plan_nodes(child)


def read_point_plans(path):
    plans = {}
    for row in csv_rows(path):
        key = (row["method"], int(row["effort"]))
        plan = json.loads(row["plan"])[0]
        root = plan["Plan"]
        child = root.get("Plans", [{}])[0]
        timed_nodes = list(plan_nodes(root))
        if row["mode"] == "timed_shape":
            index_names = [node["Index Name"] for node in timed_nodes if "Index Name" in node]
            wanted = {"exact": [], "ivfflat": ["bench_ivf"], "hnsw": ["bench_hnsw"],
                      "lmi": ["bench_lmi"], "lmi_cached": ["bench_lmi"]}[key[0]]
            if index_names != wanted or (not wanted and "Seq Scan" not in [n["Node Type"] for n in timed_nodes]):
                raise ValueError(f"wrong timed query path for {key}")
        if row["mode"] == "measured":
            expected = {"exact": None, "ivfflat": "bench_ivf", "hnsw": "bench_hnsw",
                        "lmi": "bench_lmi", "lmi_cached": "bench_lmi"}[key[0]]
            node = "Sort" if expected is None else "Index Scan"
            if child["Node Type"] != node or child.get("Index Name") != expected:
                raise ValueError(f"unexpected plan for {key}: {child}")
        plans.setdefault(key, {})[row["mode"]] = {
            "nodes": [n["Node Type"] for n in timed_nodes],
            "index": next((n["Index Name"] for n in timed_nodes if "Index Name" in n), None),
            "planning_ms": plan.get("Planning Time"),
            "execution_ms": plan.get("Execution Time"),
            "shared_hit_blocks": root.get("Shared Hit Blocks"),
            "shared_read_blocks": root.get("Shared Read Blocks"),
            "read_ms": root.get("Shared I/O Read Time", root.get("I/O Read Time")),
            "temp_read_blocks": root.get("Temp Read Blocks"), "temp_written_blocks": root.get("Temp Written Blocks"),
        }
    return plans


def recall(found, truth, k):
    return len(set(found[:k]) & set(truth[:k])) / k


def point_summary(values):
    return {
        "n": len(values),
        "latency_ms": dict(zip(("p50", "p95", "p99"), np.percentile([v["ms"] for v in values], [50, 95, 99]).tolist())),
        **{metric: float(np.mean([v[metric] for v in values]))
           for metric in ("recall10", "recall30", "oracle_recall10", "oracle_recall30")},
        **({metric: float(np.mean([v[metric] for v in values]))
            for metric in ("coverage10", "coverage30", "candidates")} if "coverage10" in values[0] else {}),
    }


def frontier(points, panel):
    def coordinates(p):
        v = p[panel]
        return (-v["latency_ms"]["p50"], v["recall10"], v["recall30"])

    def dominates(a, b):
        pairs = list(zip(coordinates(a), coordinates(b)))
        return all(x >= y for x, y in pairs) and any(x > y for x, y in pairs)

    return [{"method": p["method"], "effort": p["effort"]} for p in points
            if not any(dominates(other, p) for other in points)]


def summarize(root, precision, emb, queries, layers, expected=EXPECTED_300K):
    folder = root / precision
    queries = queries.astype(np.float16 if precision == "halfvec" else np.float32)
    truth, scores, assignments, ranks = references(emb, queries, precision, layers)
    bucket_count = layers[2].shape[0]
    bucket_sizes = np.bincount(assignments, minlength=bucket_count)
    points = {}
    for row in csv_rows(folder / "results.csv"):
        method, effort, qid = row["method"], int(row["effort"]), int(row["qid"])
        ids = tuple(int(i) for i in row["ids"].strip("{}").split(",") if i)
        if len(ids) > 30 or len(set(ids)) != len(ids) or any(i < 1 or i > len(emb) for i in ids):
            raise ValueError("invalid result IDs")
        rows = points.setdefault((method, effort), {})
        if qid in rows:
            raise ValueError("duplicate observation")
        rows[qid] = (ids, float(row["ms"]))

    if set(points) != {(method, effort) for method, efforts in expected.items() for effort in efforts}:
        raise ValueError("missing or unexpected points")
    plans = read_point_plans(folder / "plans.csv")
    if set(plans) != set(points) or any(set(p) != {"default", "measured", "timed_shape"} for p in plans.values()):
        raise ValueError("incomplete plan evidence")
    gold = points["exact", 0]
    buckets = {int(r["id"]): int(r["bucket"]) for r in csv_rows(folder / "neighbor_buckets.csv")}
    native_ranks = {int(r["qid"]): np.fromstring(r["buckets"].strip("{}"), dtype=int, sep=",")
                    for r in csv_rows(folder / "query_buckets.csv")}
    if (set(buckets) != {i for ids, _ in gold.values() for i in ids}
        or set(native_ranks) != set(gold)
        or any(set(r) != set(range(bucket_count)) for r in native_ranks.values())):
        raise ValueError("incomplete native routing evidence")
    output, exact_disagreements, all_bucket_disagreements = [], [], []
    trace = re.findall(r"LMI route: probes=(\d+) scored=(\d+) fallbacks=(\d+)",
                       (folder / "run.log").read_text())
    trace_keys = [(method, effort) for method in ("lmi", "lmi_cached") for effort in expected[method]]
    expected_trace = [effort for _, effort in trace_keys]
    if [int(t[0]) for t in trace] != expected_trace or any(int(t[2]) for t in trace):
        raise ValueError("missing LMI traces or unexpected fallback")
    if any(int(count) != len(emb) for p, count, _ in trace if int(p) == bucket_count):
        raise ValueError("incomplete full-bucket candidate scan")
    trace_by_key = {key: int(count) for key, (_, count, _) in zip(trace_keys, trace)}
    disagreements = {}
    for qid, (ids, _) in gold.items():
        idx = qid - 1
        if len(ids) != 30:
            raise ValueError("incomplete exact query")
        if recall(ids, truth[idx], 30) != 1:
            raw = np.stack([emb[i - 1] for i in ids]).astype(queries.dtype).astype(np.float64)
            lowest = float(np.min(unit(raw) @ unit(queries[idx:idx + 1].astype(np.float64))[0]))
            exact_disagreements.append({"qid": qid, "deficit": float(scores[idx, 29] - lowest)})
        full = points["lmi", bucket_count][qid][0]
        if len(full) != 30:
            raise ValueError(f"incomplete all-bucket scan for {qid}")
        for position, (want, got) in enumerate(zip(ids, full), 1):
            if want != got:
                disagreements[qid, position] = (want, got)
        if set(full) != set(ids):
            raw = np.stack([emb[i - 1] for i in full]).astype(queries.dtype).astype(np.float64)
            lowest = float(np.min(unit(raw) @ unit(queries[idx:idx + 1].astype(np.float64))[0]))
            all_bucket_disagreements.append({"qid": qid, "deficit": float(scores[idx, 29] - lowest)})
    score_rows = csv_rows(folder / "score_audit.csv")
    audited_ids = {(int(r["qid"]), int(r["position"])): (int(r["exact_id"]), int(r["lmi_id"]))
                   for r in score_rows}
    if len(audited_ids) != len(score_rows) or audited_ids != disagreements:
        raise ValueError("missing or unexpected SQL score evidence for all-bucket differences")
    if any(r["exact_bits"] != r["lmi_bits"] for r in score_rows):
        raise ValueError("LMI ordering changed a non-tied SQL distance")
    for (method, effort), rows in points.items():
        if set(rows) != set(range(21, 141)):
            raise ValueError(f"incomplete panel for {(method, effort)}")
        values = []
        for qid, (ids, ms) in sorted(rows.items()):
            idx = qid - 1
            exact = gold[qid][0]
            if method == "lmi_cached" and ids != points["lmi", effort][qid][0]:
                raise ValueError(f"cache changed result order for {(effort, qid)}")
            row = dict(ms=ms, recall10=recall(ids, exact, 10), recall30=recall(ids, exact, 30),
                       oracle_recall10=recall(ids, truth[idx], 10), oracle_recall30=recall(ids, truth[idx], 30))
            if method in ("lmi", "lmi_cached"):
                selected = native_ranks[qid][:effort]
                member = np.isin([buckets[i] for i in exact], selected)
                row.update(coverage10=member[:10].mean(), coverage30=member.mean())
                selected = ranks[idx, :effort]
                row["candidates"] = bucket_sizes[selected].sum()
                row["returned_outside_reconstruction"] = int(
                    np.count_nonzero(~np.isin(assignments[np.asarray(ids, dtype=int) - 1], selected)))
            values.append(row)
        diagnostic = {}
        if (method, effort) in trace_by_key:
            diagnostic = {
                "qid": 21, "observed_scored": trace_by_key[method, effort],
                "reconstructed_scored": int(values[0]["candidates"]),
                "returned_outside_reconstruction": sum(v["returned_outside_reconstruction"] for v in values),
            }
        output.append(dict(method=method, effort=effort, plans=plans[method, effort],
                           routing_diagnostic=diagnostic,
                           validation=point_summary(values[:40]), test=point_summary(values[40:])))
    frontiers = {}
    matched = []
    for method in sorted({p["method"] for p in output}):
        choices = [p for p in output if p["method"] == method]
        frontiers[method] = {panel: frontier(choices, panel) for panel in ("validation", "test")}
        for r10, r30 in TARGETS:
            eligible = [p for p in choices if p["validation"]["recall10"] >= r10 and p["validation"]["recall30"] >= r30]
            point = min(eligible, key=lambda v: (v["validation"]["latency_ms"]["p50"], v["effort"]), default=None)
            matched.append(dict(method=method, target=[r10, r30], effort=point["effort"] if point else None,
                                test=point["test"] if point else None))
    frontiers["all_methods"] = {panel: frontier(output, panel) for panel in ("validation", "test")}
    # Differences are emitted for SQL boundary inspection. They never redefine truth.
    metadata = dict(points=output, frontiers=frontiers, matched=matched,
                    exact_oracle_disagreements=exact_disagreements,
                    all_bucket_disagreements=all_bucket_disagreements,
                    all_bucket_score_audit=score_rows,
                    all_bucket_order_disagreement_queries=sorted({q for q, _ in disagreements}),
                    builds=csv_rows(folder / "builds.csv"), environment=csv_rows(folder / "environment.csv"),
                    scalar_vs_blas={"exact_neighbor_bucket_mismatches":
                                    sum(int(assignments[i - 1] != b) for i, b in buckets.items()),
                                    "query_rank_disagreements":
                                    sum(not np.array_equal(ranks[qid - 1], r) for qid, r in native_ranks.items())})
    return metadata, truth, gold


def main():
    import h5py

    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("corpus", "queries", "router", "run", "out"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    inputs = json.loads((args.run / "inputs.json").read_text())
    _, layers, model = load_router(args.router)
    check_router_pin(model)
    if any(inputs[k] != v for k, v in model.items()):
        raise ValueError("router identity mismatch")
    if any(sha256(args.run / name) != entry["sha256"]
           for name, entry in inputs["binary_copy_sha256"].items()):
        raise ValueError("saved binary COPY input checksum mismatch")
    panels = inputs["panels"]
    ids = sum((panels[k] for k in ("warmup", "validation", "test")), [])
    with h5py.File(args.corpus) as db, h5py.File(args.queries) as qs:
        emb = db["emb"]
        if list(emb.shape) != [300000, 768]:
            raise ValueError("not the complete 300K corpus")
        queries = qs["emb"][ids]
        tracks = {}
        for precision in ("halfvec", "vector"):
            tracks[precision] = summarize(args.run, precision, emb, queries, layers)
    half, full = tracks["halfvec"], tracks["vector"]
    representation = {}
    for panel, qids in (("validation", range(21, 61)), ("test", range(61, 141))):
        representation[panel] = {kind: {str(k): float(np.mean([
            recall(half[1][qid - 1] if kind == "float64" else half[2][qid][0],
                   full[1][qid - 1] if kind == "float64" else full[2][qid][0], k)
            for qid in qids])) for k in (10, 30)} for kind in ("float64", "sql")}
    manifest = {"inputs": inputs, "representation_overlap": representation,
                "matching_targets_recall10_recall30": TARGETS,
                "matching_selection": "lowest validation p50 attaining both validation thresholds",
                "tracks": {p: t[0] for p, t in tracks.items()},
                "source_sha256": {"corpus_hdf5": sha256(args.corpus), "queries_hdf5": sha256(args.queries)},
                "artifact_hashes": {f"{p}/{name}": sha256(args.run / p / name)
                                    for p in tracks for name in ("results.csv", "plans.csv", "builds.csv", "environment.csv", "run.log", "neighbor_buckets.csv", "query_buckets.csv", "score_audit.csv")}}
    with args.out.open("x") as output:
        json.dump(manifest, output, indent=2, allow_nan=False)
        output.write("\n")


if __name__ == "__main__":
    main()
