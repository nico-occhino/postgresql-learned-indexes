"""Prepare and validate the bounded CLIP comparison in an empty scratch directory."""
import argparse
import csv
import hashlib
import json
import struct
from pathlib import Path

import h5py
import numpy as np

from qdrant_router import load_router, ordered_logits

SEED = 20261119
QUERY_ROWS = list(range(20, 40)) + list(range(500, 600))


def write_csv(path, rows):
    with path.open("x", newline="", encoding="ascii") as stream:
        csv.writer(stream).writerows(rows)


def array_literal(row):
    return "[" + ",".join(format(x, ".9g") for x in row) + "]"


def prepare(router, corpus, queries, out):
    model, layers, meta = load_router(router)
    if meta["shape"] != [768, 512, 548]:
        raise ValueError("this experiment is pinned to the 300K v3 router shape")
    out.mkdir()
    with h5py.File(corpus, "r") as handle:
        emb = handle["emb"]
        if emb.shape != (300_000, 768):
            raise ValueError("expected the SISAP23 300K corpus")
        # Read a contiguous slab in one transfer. Keep original one-based IDs.
        vecs = np.asarray(emb[:10_000], dtype=np.float32)
        source_dtype = str(emb.dtype)
    with h5py.File(queries, "r") as handle:
        q = np.asarray(handle["emb"][QUERY_ROWS], dtype=np.float32)
    for a in (vecs, q):
        if not np.isfinite(a).all() or np.any(np.linalg.norm(a, axis=1) == 0):
            raise ValueError("invalid embedding")
    write_csv(out / "clip-corpus.csv", ((i, array_literal(row)) for i, row in enumerate(vecs, 1)))
    write_csv(out / "clip-queries.csv", ((i, array_literal(row)) for i, row in enumerate(q, 1)))
    write_csv(out / "clip-model.csv", [("qdrant-v3-300k", "\\x" + model.hex())])
    qgold = q[[0, 1, 20, 21, 48, 76, 99, 119]]
    qgold /= np.linalg.norm(qgold, axis=1, keepdims=True)
    write_csv(out / "golden-input.csv", ((i, array_literal(row)) for i, row in enumerate(qgold)))
    golden = [ordered_logits(row, layers).tolist() for row in qgold]
    (out / "golden.json").write_text(json.dumps(golden))
    meta.update({"corpus_rows": [0, 10000], "source_dtype": source_dtype,
                 "query_rows": QUERY_ROWS, "warmups": 20, "initial_training_population": 300000,
                 "corpus_subset_sha256": hashlib.sha256(vecs.astype("<f4").tobytes()).hexdigest(),
                 "query_subset_sha256": hashlib.sha256(q.astype("<f4").tobytes()).hexdigest()})
    (out / "clip-inputs.json").write_text(json.dumps(meta, indent=2) + "\n")


def rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def compare_golden(out):
    # PostgreSQL float4 display uses a round-trip decimal. Convert to f32
    # before measuring reproducible arithmetic differences.
    golden = np.asarray(json.loads((out / "golden.json").read_text()), dtype=np.float32)
    actual = np.asarray([json.loads(r["logits"]) for r in rows(out / "observed-logits.csv")], dtype=np.float32)
    if actual.shape != golden.shape:
        raise ValueError("unexpected golden coverage")
    error = float(np.max(np.abs(golden - actual)))
    same_rank = np.array_equal(np.argsort(-golden, kind="stable"), np.argsort(-actual, kind="stable"))
    if error > 1e-5 or not same_rank:
        raise ValueError(f"router compatibility failed: max error={error}, rank equality={same_rank}")
    return {"queries": len(golden), "logits_per_query": actual.shape[1],
            "max_abs_error": error, "all_bucket_ranks_equal": same_rank}


def corpus_matrix(path):
    with path.open(newline="", encoding="ascii") as stream:
        return np.asarray([np.fromstring(row.strip("[]"), sep=",", dtype=np.float32)
                           for _, row in csv.reader(stream)], dtype=np.float32)


def candidate_reference(out, kind):
    csv.field_size_limit(32 * 1024 * 1024 + 2)
    with (out / "clip-model.csv").open(newline="", encoding="ascii") as stream:
        _, payload = next(csv.reader(stream))
    raw = bytes.fromhex(payload.removeprefix("\\x"))
    _, d, h, b = struct.unpack_from("<4s3I", raw)
    values = np.frombuffer(raw, dtype="<f4", offset=16)
    w1 = values[:d*h].reshape(h, d)
    b1 = values[d*h:d*h+h]
    w2 = values[(d+1)*h:(d+1)*h+b*h].reshape(b, h)
    b2 = values[-b:]

    def normalize(a):
        if kind == "halfvec":
            a = a.astype(np.float16).astype(np.float32)
        a = (a / np.linalg.norm(a.astype(np.float64), axis=1, keepdims=True)).astype(np.float32)
        return a.astype(np.float16).astype(np.float32) if kind == "halfvec" else a

    def rank(a, *, only_first=False, unit=False):
        x = a if unit else normalize(a)
        scores = np.maximum(x @ w1.T + b1, 0) @ w2.T + b2
        return scores.argmax(axis=1) if only_first else np.argsort(-scores, axis=1, kind="stable")

    corpus = corpus_matrix(out / "clip-corpus.csv")
    query = corpus_matrix(out / "clip-queries.csv")
    # Corpus and queries are independently quantized before this float64
    # cosine oracle, mirroring the heap representation, not index rounding.
    x = corpus.astype(np.float16 if kind == "halfvec" else np.float32).astype(np.float64)
    y = query.astype(np.float16 if kind == "halfvec" else np.float32).astype(np.float64)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    y /= np.linalg.norm(y, axis=1, keepdims=True)
    similarities = y @ x.T
    truth64 = np.argsort(-similarities, axis=1, kind="stable")[:, :30] + 1
    return rank(corpus, only_first=True), rank(query), truth64, similarities


def plan_nodes(node):
    yield node
    for child in node.get("Plans", []):
        yield from plan_nodes(child)


def validate(out):
    summary = {"golden": compare_golden(out)}
    for kind in ("vector", "halfvec"):
        root = out / kind
        ms = rows(root / "benchmark-summary.csv")
        builds = rows(root / "benchmark-builds.csv")
        records = rows(root / "benchmark-queries.csv")
        plans = rows(root / "benchmark-plans.csv")
        exact = {r["qid"]: r["ids"] for r in records if r["method"] == "exact"}
        full = {r["qid"]: r["ids"] for r in records if r["method"] == "lmi" and r["effort"] == "548"}
        if len(exact) != 100 or exact.keys() != full.keys() or len(records) != 1000 or len(plans) != 20:
            raise ValueError("incomplete comparison")
        assigned, ranks, truth64, similarities = candidate_reference(out, kind)
        candidate_coverage = {}
        candidate_counts = {}
        half_boundary_deltas = []
        counts = np.bincount(assigned, minlength=548)
        underfilled = {}
        membership_diff = 0
        default_plans = {}
        oracle_set_agreement = 0
        oracle_order_agreement = 0
        expected = {"lmi": "bench_lmi", "ivfflat": "bench_ivf", "hnsw": "bench_hnsw"}
        for row in plans:
            nodes = list(plan_nodes(json.loads(row["plan"])[0]["Plan"]))
            names = [n["Index Name"] for n in nodes if "Index Name" in n]
            if row["mode"] == "measured":
                if row["method"] == "exact":
                    if names or not any(n["Node Type"] == "Seq Scan" for n in nodes):
                        raise ValueError("wrong exact plan")
                elif expected[row["method"]] not in names:
                    raise ValueError("wrong ANN plan")
            else:
                default_plans[f'{row["method"]}:{row["effort"]}'] = names or [n["Node Type"] for n in nodes]
        sets = lambda value: set(value.strip("{}").split(","))
        for r in records:
            found = [int(v) for v in r["ids"].strip("{}").split(",") if v]
            if len(found) > 30 or len(set(found)) != len(found) or any(i < 1 or i > 10_000 for i in found):
                raise ValueError(f"unexpected IDs for query {r['qid']}")
            truth = exact[r["qid"]].strip("{}").split(",")
            q = int(r["qid"]) - 1
            if r["method"] == "exact":
                oracle_order_agreement += found == truth64[q].tolist()
                oracle_set_agreement += set(found) == set(truth64[q])
            if r["method"] == "lmi":
                effort = int(r["effort"])
                selected = set(ranks[q][:effort])
                candidate_counts.setdefault(effort, []).append(int(counts[list(selected)].sum()))
                if effort == 548 and set(map(str, found)) != set(truth):
                    missing = set(map(int, truth)) - set(found)
                    extra = set(found) - set(map(int, truth))
                    gap = max(similarities[q, i-1] for i in missing) - min(similarities[q, i-1] for i in extra)
                    half_boundary_deltas.append({"qid": q+1, "float64_cosine_gap": float(gap)})
                membership_diff += sum(assigned[i-1] not in selected for i in found)
                candidate_coverage.setdefault(effort, []).append(
                    [sum(assigned[int(i)-1] in selected for i in truth[:k]) / k for k in (10, 30)])
                underfilled[effort] = underfilled.get(effort, 0) + (len(found) < 30)
            for k in (10, 30):
                recall = len(set(map(str, found[:k])).intersection(truth[:k])) / k
                if abs(recall - float(r[f"recall{k}"])) > 1e-10:
                    raise ValueError("returned recall disagrees with IDs")
        summary[kind] = {"points": ms, "builds": builds, "exact_order_matches": sum(exact[q] == full[q] for q in exact),
                         "exact_set_matches": sum(sets(exact[q]) == sets(full[q]) for q in exact),
                         "exact_vs_float64_set_matches": oracle_set_agreement,
                         "exact_vs_float64_order_matches": oracle_order_agreement,
                         "lmi_reconstructed_candidate_coverage": {p: np.mean(v, axis=0).tolist() for p, v in candidate_coverage.items()},
                         "lmi_membership_differences_vs_blas_reconstruction": membership_diff,
                         "lmi_underfilled_queries": underfilled, "default_plans": default_plans,
                         "reconstructed_mean_candidates": {p: float(np.mean(v)) for p,v in candidate_counts.items()},
                         "all_bucket_boundary_disagreements": half_boundary_deltas}
    (out / "clip-validation.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    for option in ("router", "corpus", "queries", "out"):
        prep.add_argument(option, type=Path)
    check = sub.add_parser("validate")
    check.add_argument("out", type=Path)
    sub.add_parser("golden").add_argument("out", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.router, args.corpus, args.queries, args.out)
    else:
        if args.command == "golden":
            print(json.dumps(compare_golden(args.out)))
        else:
            validate(args.out)
