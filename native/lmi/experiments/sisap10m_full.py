"""Prepare and independently validate one full SISAP23 10.12M precision track."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from qdrant_router import load_router
from sisap300k_prepare import TEST, VALIDATION, WARMUP, write_copy
from sisap300k_validate import summarize


CORPUS_COUNT = 10_120_191
DIMENSIONS = 768
BUCKETS = 3162
LMI_POINTS = (16, 64, 128, 256, 512, 1024, BUCKETS)
SWEEP = {
    "exact": (0,),
    "ivfflat": (4, 16, 32, 64, 128, 256, 512),
    "hnsw": (40, 80, 160, 320),
    "lmi": LMI_POINTS,
    "lmi_cached": LMI_POINTS,
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_arrays(root, count):
    corpus = np.memmap(root / "corpus.f16le", mode="r", dtype="<f2", shape=(count, DIMENSIONS))
    queries = np.memmap(root / "queries.f32le", mode="r", dtype="<f4", shape=(9980, DIMENSIONS))
    return corpus, queries[np.asarray([*WARMUP, *VALIDATION, *TEST]) - 20]


def frozen_model(stage):
    pin = json.loads((stage / "sisap10m_router_pin.json").read_text())
    model, layers, source = load_router(stage)
    keys = ("shape", "model_sha256", "qdrant_router_sha256", "qdrant_state_sha256", "qdrant_config")
    if source["shape"] != [DIMENSIONS, 512, BUCKETS] or any(source[k] != pin[k] for k in keys):
        raise ValueError("frozen files do not match the official full-corpus pin")
    return pin, model, layers


def measurement_sql():
    tables = {"exact": "exact_corpus", "ivfflat": "ivf_corpus", "hnsw": "hnsw_corpus",
              "lmi": "lmi_corpus", "lmi_cached": "lmi_corpus"}
    indexes = {"exact": "NULL", "ivfflat": "'bench_ivf'", "hnsw": "'bench_hnsw'",
               "lmi": "'bench_lmi'", "lmi_cached": "'bench_lmi'"}
    yield "SET max_parallel_workers_per_gather=0;"
    yield "SET jit=off;"
    yield "SET track_io_timing=on;"
    yield "SET work_mem='512MB';"
    yield "SET benchmark.verify_timed_shape=on;"
    yield r"\ir measure.sql"
    for method, efforts in SWEEP.items():
        if method in ("lmi", "lmi_cached"):
            setting = "on" if method == "lmi_cached" else "off"
            yield f"SET lmi.cache_model={setting};"
        for effort in efforts:
            # qid range and actual activity are visible even if PBS later
            # interrupts the allocation. Raw rows export once per sweep.
            yield f"CALL run_point('{method}',{effort},'{tables[method]}',{indexes[method]});"
    yield r"\copy (SELECT * FROM observations ORDER BY method,effort,qid) TO 'results.csv' CSV HEADER"
    yield r"\copy (SELECT * FROM plans ORDER BY method,effort,mode) TO 'plans.csv' CSV HEADER"
    yield r"\copy (SELECT pg_database_size(current_database()) AS database_bytes, current_setting('shared_buffers') AS shared_buffers, current_setting('work_mem') AS work_mem, version() AS postgres, (SELECT json_object_agg(indexname,indexdef) FROM pg_indexes WHERE indexname IN ('bench_ivf','bench_hnsw','bench_lmi')) AS index_definitions) TO 'environment.csv' CSV HEADER"
    yield r"\set router_name qdrant-accepted-10m"
    yield r"\ir sisap300k_routes.sql"
    yield rf"\set all_buckets {BUCKETS}"
    yield r"\ir sisap300k_score_audit.sql"


def prepare(root, stage, precision, smoke_count):
    pin, model, _ = frozen_model(stage)
    # The published run requires the complete, hash-verified corpus. The
    # explicit smoke mode reads a prefix only for integration verification.
    count = CORPUS_COUNT if smoke_count is None else smoke_count
    path = root / "corpus.f16le"
    if path.stat().st_size != count * DIMENSIONS * 2:
        raise ValueError("unexpected corpus size")
    corpus_sha = sha256(path)
    if ((smoke_count is None and corpus_sha != pin["corpus_sha256"])
        or sha256(root / "queries.f32le") != pin["queries_sha256"]):
        raise ValueError("accepted source input checksum mismatch")
    corpus, queries = source_arrays(root, count)
    data_sha, _ = write_copy(root / "corpus.copy", (corpus[i:i+4096] for i in range(0, count, 4096)),
                             DIMENSIONS, precision)
    query_sha, _ = write_copy(root / "queries.copy", (queries,), DIMENSIONS, precision)
    with (root / "model.csv").open("x", encoding="ascii") as stream:
        stream.write("qdrant-accepted-10m,\\x" + model.hex() + "\n")
    with (root / "measure_full.sql").open("x", encoding="ascii") as stream:
        stream.write("\n".join(measurement_sql()) + "\n")
    with (root / "inputs.json").open("x") as stream:
        json.dump({"pin": pin, "rows": count, "precision": precision, "smoke": smoke_count is not None,
                   "corpus_sha256": corpus_sha, "corpus_copy_sha256": data_sha, "queries_copy_sha256": query_sha,
                   "sweep": SWEEP, "panels": {"warmup": list(WARMUP), "validation": list(VALIDATION),
                                             "test": list(TEST)}}, stream, indent=2)
        stream.write("\n")


def validate(root, stage, precision):
    pin, _, layers = frozen_model(stage)
    path = root / precision
    metadata = json.loads((path / "inputs.json").read_text())
    if metadata["pin"] != pin or metadata["precision"] != precision:
        raise ValueError("track provenance mismatch")
    corpus, queries = source_arrays(path, metadata["rows"])
    summary, truth, gold = summarize(root, precision, corpus, queries, layers, expected=SWEEP)
    # Keep each track's independent ranking for an offline comparison of
    # representation effects after both large jobs complete.
    independent_top30 = {qid: truth[qid - 1, :30].tolist() for qid in sorted(gold)}
    out = {"inputs": metadata, "summary": summary, "independent_top30": independent_top30,
           "artifact_hashes": {name: sha256(path / name) for name in
                               ("results.csv", "plans.csv", "builds.csv", "environment.csv", "run.log",
                                "neighbor_buckets.csv", "query_buckets.csv", "score_audit.csv")}}
    if any(abs(row["deficit"]) > 1e-6 for row in summary["exact_oracle_disagreements"]):
        raise ValueError("SQL exhaustive results diverged from the independent full-corpus oracle")
    with (path / "validation.json").open("x") as stream:
        json.dump(out, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "validate"))
    parser.add_argument("work", type=Path)
    parser.add_argument("stage", type=Path)
    parser.add_argument("precision", choices=("halfvec", "vector"))
    parser.add_argument("--smoke-count", type=int)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.work / args.precision, args.stage, args.precision, args.smoke_count)
    else:
        validate(args.work, args.stage, args.precision)


if __name__ == "__main__":
    main()
