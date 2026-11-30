"""Stage and validate the single-level DLI experiment on the accepted SISAP23 corpus."""
import argparse
import json
import math
from pathlib import Path
import re

import numpy as np

from preflight import digest, plan_nodes, read_json_lines
from sisap10m_full import CORPUS_COUNT, DIMENSIONS, BUCKETS, frozen_model
from sisap300k_prepare import WARMUP, VALIDATION, TEST, write_copy

APPEND = 50_000
EFFORTS = (16, 64, 256)
QUERY_ROWS = [*WARMUP, *VALIDATION, *TEST]
MEASURED = len(VALIDATION) + len(TEST)
K = 30
TOLERANCE = 2e-6


def sources(work, count):
    corpus = np.memmap(work / "corpus.f16le", mode="r", dtype="<f2", shape=(count, DIMENSIONS))
    query_file = np.memmap(work / "queries.f32le", mode="r", dtype="<f4", shape=(9980, DIMENSIONS))
    return corpus, query_file[np.asarray(QUERY_ROWS) - 20].astype("<f2")


def prepare(work, smoke_rows):
    pin, model, _ = frozen_model(work)
    count, appended = (CORPUS_COUNT, APPEND) if smoke_rows is None else (smoke_rows, 500)
    if not appended < count <= CORPUS_COUNT:
        raise ValueError("invalid bootstrap and append counts")
    base = count - appended
    corpus_path = work / "corpus.f16le"
    query_path = work / "queries.f32le"
    if corpus_path.stat().st_size != count * DIMENSIONS * 2:
        raise ValueError("unexpected raw corpus size")
    corpus_digest = digest(corpus_path)
    if smoke_rows is None and corpus_digest != pin["corpus_sha256"]:
        raise ValueError("accepted corpus SHA-256 mismatch")
    if digest(query_path) != pin["queries_sha256"]:
        raise ValueError("accepted query SHA-256 mismatch")
    corpus, queries = sources(work, count)
    for name, values in (("base.copy", corpus[:base]), ("append.copy", corpus[base:]),
                         ("queries.copy", queries)):
        write_copy(work / name, (values[i:i+4096] for i in range(0,len(values),4096)),
                   DIMENSIONS, "halfvec")
    with (work / "model.csv").open("x", encoding="ascii") as stream:
        stream.write("qdrant-accepted-10m,\\x" + model.hex() + "\n")
    metadata = {
        "scope": "single learned level and whole-index drain",
        "smoke": smoke_rows is not None, "rows": count, "base_rows": base,
        "appended_rows": appended, "pin": pin, "raw_corpus_sha256": corpus_digest,
        "warmup_rows": list(WARMUP), "validation_rows": list(VALIDATION), "test_rows": list(TEST),
        "prepared_files": {f: digest(work / f) for f in
                           ("base.copy", "append.copy", "queries.copy", "model.csv")},
    }
    write_json(work / "inputs.json", metadata)


def write_json(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def unit(x):
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def oracle(corpus, queries, boundary):
    """Merge top scores blockwise and take the bootstrap snapshot at its boundary."""
    q = unit(queries.astype(np.float64))
    scores = np.empty((0, len(q)), dtype=np.float64)
    snapshots = {}
    for start, end in ((0, boundary), (boundary, len(corpus))):
        for position in range(start, end, 8192):
            block = unit(corpus[position:min(position + 8192, end)].astype(np.float64)) @ q.T
            merged = np.vstack((scores, block))
            kth = len(merged) - K
            scores = np.partition(merged, kth, axis=0)[kth:]
        snapshots[end] = np.sort(scores, axis=0)[::-1].T.copy()
    return snapshots, q


def validate(work):
    meta = json.loads((work / "inputs.json").read_text())
    count, base, append = (meta[field] for field in ("rows","base_rows","appended_rows"))
    if base + append != count or (not meta["smoke"] and (count, append) != (CORPUS_COUNT, APPEND)):
        raise ValueError("unexpected workload counts")
    if meta["prepared_files"] != {f: digest(work / f) for f in meta["prepared_files"]}:
        raise ValueError("prepared input checksums changed")
    corpus, queries = sources(work, count)
    snapshots, query_unit = oracle(corpus, queries[len(WARMUP):], base)
    cardinality = {"bootstrap": base, "buffered": count, "drained": count}
    configs = {("exact",0,"off")} | {("dli",p,cache) for p in EFFORTS for cache in ("off","on")}
    expected = {(phase, m, p, c) for phase in cardinality for m,p,c in configs}
    expected_plans = expected | {(phase,"dli",BUCKETS,"off") for phase in cardinality}
    plans = set()
    for row in read_json_lines(work / "plans.jsonl"):
        key = (row["phase"], row["method"], row["effort"], row["cache"])
        root = row["plan"][0]["Plan"]
        scans = [n for n in plan_nodes(root) if n["Node Type"].endswith("Scan")]
        if key in plans or len(scans) != 1 or scans[0].get("Relation Name") != "dli_corpus":
            raise ValueError(f"unexpected plan for {key}")
        scan = scans[0]
        if row["method"] == "exact" and scan["Node Type"] != "Seq Scan":
            raise ValueError(f"exact plan is not sequential for {key}")
        if row["method"] == "dli" and (scan["Node Type"], scan.get("Index Name")) != ("Index Scan","full_dli_idx"):
            raise ValueError(f"missing DLI path for {key}")
        plans.add(key)
    if plans != expected_plans:
        raise ValueError("plan matrix incomplete")

    phase = None
    traces = {}
    for line in (work / "postgres.log").read_text().splitlines():
        marker = re.search(r"DLI_FULL_AUDIT (\w+)", line)
        if marker:
            phase = marker[1]
        route = re.search(r"DLI route: learned_buckets=(\d+) buffer_candidates=(\d+) scored=(\d+) fallbacks=(\d+)", line)
        if phase and route:
            if phase in traces:
                raise ValueError(f"duplicate trace {phase}")
            traces[phase] = [int(x) for x in route.groups()]
            phase = None
    if traces != {p: [BUCKETS, append if p == "buffered" else 0, n, 0]
                  for p,n in cardinality.items()}:
        raise ValueError(f"full-route traces disagree with expected build/append/drain state: {traces}")

    observations = {}
    for row in read_json_lines(work / "observations.jsonl"):
        key = (row["phase"], row["method"], row["effort"], row["cache"], row["qid"])
        if key in observations or not math.isfinite(row["ms"]) or row["ms"] < 0:
            raise ValueError(f"invalid observation {key}")
        got = row["ids"]
        if len(got) > K or len(got) != len(set(got)) or not all(1 <= i <= cardinality[key[0]] for i in got):
            raise ValueError(f"invalid returned IDs for {key}")
        observations[key] = row
    qids = range(len(WARMUP)+1, len(QUERY_ROWS)+1)
    if set(observations) != {(*point, q) for point in expected for q in qids}:
        raise ValueError("query matrix incomplete")
    max_delta = 0.0
    for phase, n in cardinality.items():
        for position, qid in enumerate(qids):
            got = observations[phase,"exact",0,"off",qid]["ids"]
            raw = corpus[np.asarray(got,dtype=int)-1].astype(np.float64)
            if len(raw) != K:
                raise ValueError("exact query underfilled")
            delta = float(np.max(np.abs(unit(raw) @ query_unit[position] - snapshots[n][position])))
            if delta > TOLERANCE:
                raise ValueError(f"exact plan disagrees with the Float64 oracle: {phase}/{qid}: {delta}")
            max_delta = max(max_delta, delta)
            for effort in EFFORTS:
                if observations[phase,"dli",effort,"on",qid]["ids"] != observations[phase,"dli",effort,"off",qid]["ids"]:
                    raise ValueError(f"model cache changed results: {phase}/{effort}/{qid}")
    audits = {row["phase"]: row["ids"] for row in read_json_lines(work / "audits.jsonl")}
    if set(audits) != cardinality.keys():
        raise ValueError("missing full-route ID audit")
    for phase, got in audits.items():
        if len(got) != K or len(set(got)) != K or not all(1 <= i <= cardinality[phase] for i in got):
            raise ValueError("invalid all-route DLI IDs")
        actual = unit(corpus[np.asarray(got,dtype=int)-1].astype(np.float64)) @ query_unit[0]
        if np.max(np.abs(actual - snapshots[cardinality[phase]][0])) > TOLERANCE:
            raise ValueError(f"all-route DLI disagrees with exhaustive scoring: {phase}")

    summary = []
    for phase, method, effort, cache in sorted(expected):
        for panel, panel_ids in (("validation", list(qids)[:len(VALIDATION)]),
                                 ("test", list(qids)[len(VALIDATION):])):
            rows = [observations[phase,method,effort,cache,qid] for qid in panel_ids]
            point = {"phase":phase, "method":method, "effort":effort, "cache":cache, "panel":panel}
            point.update(zip(("p50_ms","p95_ms","p99_ms"),
                             [float(x) for x in np.percentile([r["ms"] for r in rows],[50,95,99])]))
            point["underfill_queries"] = sum(len(row["ids"]) < K for row in rows)
            for k in (10,30):
                point[f"recall_at_{k}"] = float(np.mean([
                    len(set(row["ids"][:k]) & set(observations[phase,"exact",0,"off",row["qid"]]["ids"][:k])) / k
                    for row in rows
                ]))
            summary.append(point)
    events = read_json_lines(work / "events.jsonl")
    if [row["operation"] for row in events] != ["build","append_bulk","reindex"] or any(
        row["ms"] < 0 or row["wal_bytes"] < 0 or row["index_bytes"] <= 0 for row in events
    ):
        raise ValueError("build/insert/drain metrics missing or invalid")
    write_json(work / "validation.json", {
        "status":"passed", "inputs":meta, "configurations":summary, "events":events,
        "trace":traces, "exact_float64_max_rank_delta":max_delta,
        "plan_checks":len(plans), "observations":len(observations),
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","validate"))
    parser.add_argument("work", type=Path)
    parser.add_argument("--smoke-rows", type=int)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.work, args.smoke_rows)
    else:
        validate(args.work)
