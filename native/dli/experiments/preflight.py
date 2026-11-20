"""Prepare and independently validate the real-vector DLI preflight."""
import argparse
import hashlib
import json
import re
from pathlib import Path

import numpy as np


DIMS = 768
ROWS = 10_000
BASE = 5_000
WARMUP = [20, 21, 22, 23]
MEASURED = list(range(1000, 1006)) + list(range(2000, 2006))
PANELS = WARMUP + MEASURED
MODEL_SHA256 = "f6bb94054ca77bb5c460a355bcbcbfb2a0f3c52bcaba6ee754a057db08379d38"
CORPUS_SHA256 = "5df241595af34696e7c3903ac6c5e14fa9965eb22fb8b55def1f5e065cf26d25"
QUERY_SHA256 = "03ef80fafa40bf09f69562e6304b90a3c1329588a79c5130abb64f691b435bb6"
POINTS = {
    ("exact", 0), ("ivfflat", 4), ("ivfflat", 16), ("hnsw", 40), ("hnsw", 100),
    ("lmi", 8), ("lmi", 32), ("dli", 8), ("dli", 32), ("dli", 548),
}
CARDINALITY = {"bootstrap": BASE, "buffered": ROWS, "drained": ROWS}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(out, corpus, queries, model):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lmi/experiments"))
    from sisap300k_prepare import write_copy

    pins = [(corpus, CORPUS_SHA256), (queries, QUERY_SHA256), (model, MODEL_SHA256)]
    for path, expected in pins:
        if digest(path) != expected:
            raise ValueError(f"source digest mismatch: {path.name}")
    vectors = np.memmap(corpus, mode="r", dtype="<f2", shape=(300_000, DIMS))[:ROWS]
    raw_queries = np.memmap(queries, mode="r", dtype="<f4", shape=(10_000, DIMS))
    query_half = raw_queries[PANELS].astype("<f2")
    out.mkdir(exist_ok=False)
    vectors.tofile(out / "corpus.f16")
    query_half.tofile(out / "queries.f16")
    write_copy(out / "corpus.copy", [vectors], DIMS, "halfvec")
    write_copy(out / "queries.copy", [query_half], DIMS, "halfvec")
    (out / "model.csv").write_text("sisap300k," + chr(92) + "x" + model.read_bytes().hex() + "\n")
    files = ["corpus.f16", "queries.f16", "corpus.copy", "queries.copy", "model.csv"]
    metadata = {
        "corpus_scope": "first 10000 source rows of canonical SISAP23 300K",
        "source_hashes": {"vectors": CORPUS_SHA256, "queries": QUERY_SHA256, "model": MODEL_SHA256},
        "router_shape": [768, 512, 548],
        "router_training": "frozen 300K router, training sample may contain later streamed rows",
        "warmup_source_rows": WARMUP,
        "measured_source_rows": MEASURED,
        "sha256": {name: digest(out / name) for name in files},
    }
    (out / "inputs.json").write_text(json.dumps(metadata, indent=2) + "\n")


def read_json_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def plan_nodes(plan):
    yield plan
    for child in plan.get("Plans", []):
        yield from plan_nodes(child)


def validate(path):
    meta = json.loads((path / "inputs.json").read_text())
    for name, expected in meta["sha256"].items():
        if digest(path / name) != expected:
            raise ValueError(f"staged input changed: {name}")

    x = np.fromfile(path / "corpus.f16", dtype="<f2").reshape(ROWS, DIMS).astype("f8")
    q = np.fromfile(path / "queries.f16", dtype="<f2").reshape(len(PANELS), DIMS).astype("f8")
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    scores = 1 - q @ x.T
    observations = {}
    for row in read_json_lines(path / "observations.jsonl"):
        key = (row["phase"], row["method"], row["effort"], row["qid"])
        if key in observations:
            raise ValueError(f"duplicate observation: {key}")
        observations[key] = row
    qids = range(len(WARMUP) + 1, len(PANELS) + 1)
    expected_observations = {(phase, m, e, i) for phase in CARDINALITY for m, e in POINTS for i in qids}
    if set(observations) != expected_observations:
        raise ValueError("observation matrix is incomplete")

    expected_plans = {(phase, m, e) for phase in CARDINALITY for m, e in POINTS}
    plans = set()
    for row in read_json_lines(path / "plans.jsonl"):
        key = (row["phase"], row["method"], row["effort"])
        nodes = list(plan_nodes(row["plan"][0]["Plan"]))
        scans = [n for n in nodes if n["Node Type"].endswith("Scan")]
        if key in plans or len(scans) != 1:
            raise ValueError(f"ambiguous plan: {key}")
        scan = scans[0]
        expected = "Seq Scan" if row["method"] == "exact" else "Index Scan"
        if scan["Node Type"] != expected or scan["Relation Name"] != row["method"] + "_rows":
            raise ValueError(f"wrong access path: {key}")
        if expected == "Index Scan" and scan["Index Name"] != row["method"] + "_idx":
            raise ValueError(f"wrong index: {key}")
        plans.add(key)
    if plans != expected_plans:
        raise ValueError("plan matrix is incomplete")

    traces = []
    pending = None
    for line in (path / "postgres.log").read_text().splitlines():
        phase_match = re.search(r"DLI_PREFLIGHT_TRACE (\w+)", line)
        if phase_match:
            pending = phase_match[1]
        route = re.search(
            r"DLI route: learned_buckets=(\d+) buffer_candidates=(\d+) scored=(\d+) fallbacks=(\d+)",
            line,
        )
        if route and pending:
            buckets, buffered, scored, fallbacks = map(int, route.groups())
            if buckets != 548 or fallbacks:
                raise ValueError(f"unexpected DLI route: {line}")
            traces.append({"phase": pending, "buffer_entries": buffered, "scored_entries": scored})
            pending = None
    if [(r["phase"], r["buffer_entries"], r["scored_entries"])
            for r in traces] != [("bootstrap", 0, BASE), ("buffered", ROWS-BASE, ROWS), ("drained", 0, ROWS)]:
        raise ValueError(f"DLI full-route counters contradict the workload: {traces}")

    summary = []
    exhaustive_max_deficit = 0.0
    for phase, count in CARDINALITY.items():
        for method, effort in sorted(POINTS):
            elapsed, r10, r30, counts = [], [], [], []
            for qid in qids:
                row = observations[phase, method, effort, qid]
                got = row["ids"] or []
                if len(got) > 30 or len(set(got)) != len(got) or not all(1 <= i <= count for i in got):
                    raise ValueError(f"bad result IDs: {phase}/{method}/{effort}/{qid}")
                ref = observations[phase, "exact", 0, qid]["ids"]
                if (method, effort) in {("exact", 0), ("dli", 548)}:
                    distance = scores[qid - 1, :count]
                    ranked = np.sort(distance)[:30]
                    actual = distance[np.asarray(got, dtype=int) - 1]
                    if len(actual) != 30 or np.max(np.abs(actual - ranked)) > 2e-6:
                        raise ValueError(f"Float64 search disagreement: {phase}/{method}/{qid}")
                    exhaustive_max_deficit = max(exhaustive_max_deficit, float(np.max(np.abs(actual - ranked))))
                elapsed.append(row["ms"])
                counts.append(len(got))
                r10.append(len(set(got[:10]) & set(ref[:10])) / 10)
                r30.append(len(set(got) & set(ref)) / 30)
            summary.append({
                "phase": phase, "method": method, "effort": effort,
                "recall_at_10": float(np.mean(r10)), "recall_at_30": float(np.mean(r30)),
                "p50_ms": float(np.percentile(elapsed, 50)),
                "p95_ms": float(np.percentile(elapsed, 95)),
                "p99_ms": float(np.percentile(elapsed, 99)),
                "underfill_queries": sum(n < 30 for n in counts),
            })
    events = read_json_lines(path / "events.jsonl")
    expected_events = {(p, m, "insert") for p in ("bootstrap", "buffered")
                       for m in ("exact", "ivfflat", "hnsw", "lmi", "dli")}
    expected_events |= {("bootstrap",m,"build") for m in ("ivfflat","hnsw","lmi","dli")}
    expected_events.add(("drained","dli","whole_index_rebuild"))
    if len(events) != len(expected_events) or {
        (r["phase"], r["method"], r["operation"]) for r in events
    } != expected_events or any(r["ms"] < 0 or r["wal_bytes"] < 0 for r in events):
        raise ValueError("invalid workload event evidence")
    result = {
        "events": events,
        "status": "passed", "phase_counts": CARDINALITY,
        "observations": len(observations), "plan_checks": len(plans),
        "float64_max_rank_distance_delta": exhaustive_max_deficit,
        "dli_full_route_counts": traces, "configurations": summary,
    }
    (path / "validation.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "validate"))
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(*args.paths)
    else:
        validate(*args.paths)
