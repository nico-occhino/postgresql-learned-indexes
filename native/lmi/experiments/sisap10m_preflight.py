"""Prepare and validate a bounded MetaCentrum run on the accepted corpus."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from sisap300k_prepare import write_copy


COUNT = 30_000
DIM = 768
QUERIES = [*range(20, 40), *range(1000, 1012)]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(root, pin_path):
    pin = json.loads(pin_path.read_text())
    source, queries, model = (root / p for p in ("prefix.f16le", "queries.f32le", "native-model.bin"))
    payload = model.read_bytes()
    if (len(payload) != pin["model_bytes"] or digest(model) != pin["model_sha256"]
        or struct.unpack_from("<4s3I", payload) != (b"LMI1", DIM, 512, 3162)):
        raise ValueError("native model does not match the accepted 10M router pin")
    if source.stat().st_size != COUNT * DIM * 2 or digest(queries) != pin["queries_sha256"]:
        raise ValueError("incomplete corpus prefix or query file hash mismatch")
    vectors = np.memmap(source, mode="r", dtype="<f2", shape=(COUNT, DIM))
    raw_queries = np.memmap(queries, mode="r", dtype="<f4", shape=(9980, DIM))
    stored_queries = raw_queries[np.asarray(QUERIES) - 20].astype(np.float16)
    data_hash, _ = write_copy(root / "corpus.copy", (vectors,), DIM, "halfvec")
    query_hash, _ = write_copy(root / "queries.copy", (stored_queries,), DIM, "halfvec")

    # This is an independent exhaustive oracle over the staged prefix.
    search = vectors.astype(np.float64)
    search /= np.linalg.norm(search, axis=1, keepdims=True)
    q = stored_queries[20:].astype(np.float64)
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    order = np.argsort(-(q @ search.T), axis=1, kind="stable")[:, :30] + 1
    (root / "model.csv").write_text("qdrant-accepted-10m,\\x" + payload.hex() + "\n", encoding="ascii")
    with (root / "oracle.json").open("x") as stream:
        json.dump({"vectors": COUNT, "dimensions": DIM, "source_query_rows": QUERIES,
                   "prefix_sha256": digest(source), "corpus_copy_sha256": data_hash,
                   "queries_copy_sha256": query_hash, "model_sha256": digest(model),
                   "test_top30": order.tolist()}, stream, indent=2)
        stream.write("\n")


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def validate(root):
    oracle = json.loads((root / "oracle.json").read_text())
    result = {}
    for row in rows(root / "results.csv"):
        key = (row["method"], int(row["effort"]), int(row["qid"]))
        ids = tuple(int(i) for i in row["ids"].strip("{}").split(",") if i)
        if key in result or len(ids) != 30 or len(set(ids)) != 30 or any(not 1 <= i <= COUNT for i in ids):
            raise ValueError(f"invalid observation: {key}")
        result[key] = ids

    points = (("exact", 0), ("ivfflat", 16), ("hnsw", 80), ("lmi", 64), ("lmi", 3162),
              ("lmi_cached", 64), ("lmi_cached", 3162))
    qids = range(21, 33)
    if set(result) != {(method, effort, qid) for method, effort in points for qid in qids}:
        raise ValueError("missing method/effort/query observation")
    if len(rows(root / "plans.csv")) != 3 * len(points):
        raise ValueError("plan evidence is incomplete")
    exact = [result["exact", 0, qid] for qid in qids]
    if any(set(want) != set(got) for want, got in zip(oracle["test_top30"], exact)):
        raise ValueError("SQL differs from independent prefix ground truth; inspect boundary scores")
    if any(result["lmi", effort, qid] != result["lmi_cached", effort, qid]
           for effort in (64, 3162) for qid in qids):
        raise ValueError("model cache changed an ordered result")
    changed = {(qid, pos): (want, got) for qid, gold in zip(qids, exact)
               for pos, (want, got) in enumerate(zip(gold, result["lmi", 3162, qid]), 1)
               if want != got}
    score_audit = rows(root / "score_audit.csv")
    audit = {(int(r["qid"]), int(r["position"])): (int(r["exact_id"]), int(r["lmi_id"]))
             for r in score_audit}
    if audit != changed or any(r["exact_bits"] != r["lmi_bits"] for r in score_audit):
        raise ValueError("all-bucket score order changed outside bit-identical SQL ties")
    trace = (root / "postgres.log").read_text()
    if trace.count(f"LMI route: probes=3162 scored={COUNT} fallbacks=0") != 2:
        raise ValueError("both all-bucket runs must score all postings without fallback")
    with (root / "validation.json").open("x") as stream:
        json.dump({"validated": True, "scope": "runtime preflight on accepted corpus prefix",
                   "vectors": COUNT, "queries": len(exact), "points": len(points),
                   "bit_identical_tie_positions": len(changed),
                   "all_bucket_scored": COUNT, "model_sha256": oracle["model_sha256"]}, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "validate"))
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--pin", type=Path)
    args = parser.parse_args()
    if args.mode == "prepare":
        if args.pin is None:
            parser.error("prepare requires --pin")
        prepare(args.scratch, args.pin)
    else:
        validate(args.scratch)


if __name__ == "__main__":
    main()
