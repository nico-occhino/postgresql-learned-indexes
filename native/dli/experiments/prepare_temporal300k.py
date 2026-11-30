"""Prepare pinned local inputs and exhaustive references for the 300K stream."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import h5py
import numpy as np

SRC = Path(__file__).resolve().parents[2] / "lmi" / "experiments"
sys.path.insert(0, str(SRC))
from sisap300k_prepare import write_copy

COUNT = 300_000
DIMENSIONS = 768
BATCH = 50_000
BLOCK = 4096
K = 30
PANELS = {
    "qdrant_pre": list(range(1000)),
    "qdrant_post": list(range(100)),
    "validation": list(range(1000, 1040)),
}
SOURCE_SHA256 = {
    "vectors.f16": "5df241595af34696e7c3903ac6c5e14fa9965eb22fb8b55def1f5e065cf26d25",
    "queries.f32": "03ef80fafa40bf09f69562e6304b90a3c1329588a79c5130abb64f691b435bb6",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def export(source, path, shape, dtype):
    with h5py.File(source) as hdf, path.open("xb") as out:
        vectors = hdf["emb"]
        if vectors.shape != shape or vectors.dtype != np.dtype(dtype):
            raise ValueError(f"unexpected SISAP23 shape or source type: {source.name}")
        for i in range(0, len(vectors), BLOCK):
            out.write(np.asarray(vectors[i:i + BLOCK], dtype=dtype).tobytes())
    if digest(path) != SOURCE_SHA256[path.name]:
        raise ValueError(f"canonical SISAP23 raw SHA-256 mismatch: {path.name}")


def unit(values):
    x = np.asarray(values, dtype=np.float64)
    norm = np.linalg.norm(x, axis=1, keepdims=True)
    if not np.isfinite(x).all() or np.any(norm == 0):
        raise ValueError("invalid stored halfvec in the exhaustive reference")
    return x / norm


def merge(best_ids, best_values, ids, values):
    """Retain top K with a deterministic low-source-ID policy for exact ties."""
    # Each block arrives in ascending source-ID order. Stable block sorts
    # retain the policy even when a tie spans the cut between blocks.
    order = np.argsort(-values, axis=1, kind="stable")[:, :K]
    candidate_ids = np.concatenate((best_ids, ids[order]), axis=1)
    candidate_values = np.concatenate(
        (best_values, np.take_along_axis(values, order, axis=1)), axis=1
    )
    take = np.lexsort((candidate_ids, -candidate_values), axis=1)[:, :K]
    return (np.take_along_axis(candidate_ids, take, axis=1),
            np.take_along_axis(candidate_values, take, axis=1))


def reference(corpus, query_half, batch_size, deleted_ids, post_indices):
    """Compute a new exhaustive reference at every logical live snapshot."""
    queries = unit(query_half)
    identity = np.empty((len(queries), 0), dtype=np.int32)
    values = np.empty((len(queries), 0), dtype=np.float64)
    post_ids = identity[:len(post_indices)]
    post_values = values[:len(post_indices)]
    output = {}
    for base in range(0, len(corpus), batch_size):
        end = min(base + batch_size, len(corpus))
        for start in range(base, end, BLOCK):
            stop = min(start + BLOCK, end)
            ids = np.arange(start + 1, stop + 1, dtype=np.int32)
            score = queries @ unit(corpus[start:stop]).T
            # Clamp cosine similarity as in the stored halfvec SQL operator.
            np.clip(score, -1.0, 1.0, out=score)
            identity, values = merge(identity, values, ids, score)
            survives = ~np.isin(ids, deleted_ids)
            post_ids, post_values = merge(
                post_ids, post_values, ids[survives], score[np.ix_(post_indices, survives)]
            )
        output[f"rows_{end}_ids"] = identity
        output[f"rows_{end}_distances"] = 1.0 - values
        print(f"Exhaustive checkpoint {end:,} complete", flush=True)
    output["post_update_ids"] = post_ids
    output["post_update_distances"] = 1.0 - post_values
    return output


def validate_reference(output, corpus, query_half, batch_size, deleted_ids, post_indices):
    for n in range(batch_size, len(corpus) + 1, batch_size):
        validate_checkpoint(output[f"rows_{n}_ids"], output[f"rows_{n}_distances"],
                            corpus, query_half, n)
    post = output["post_update_ids"]
    if np.isin(post, deleted_ids).any():
        raise ValueError("deleted ID in post-update exact results")
    validate_checkpoint(post, output["post_update_distances"], corpus,
                        query_half[post_indices], len(corpus))


def validate_checkpoint(ids, distances, corpus, query_half, n):
    if ids.shape != (len(query_half), K) or distances.shape != ids.shape:
        raise ValueError("unexpected reference shape")
    if not np.all((ids >= 1) & (ids <= n)) or np.any(np.diff(np.sort(ids, axis=1), axis=1) == 0):
        raise ValueError("invalid reference IDs")
    if np.any(np.diff(distances, axis=1) < 0):
        raise ValueError("reference distances are not ordered")
    # Rescore the returned neighbors independently of the merge. An exact
    # PostgreSQL plan will be run separately by the final benchmark driver.
    for q, selected, ranked in zip(unit(query_half), ids, distances, strict=True):
        actual = 1.0 - np.clip(unit(corpus[selected - 1]) @ q, -1.0, 1.0)
        np.testing.assert_allclose(actual, ranked, atol=2e-12, rtol=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("queries", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output
    out.mkdir()
    export(args.corpus, out / "vectors.f16", (COUNT, DIMENSIONS), "<f2")
    export(args.queries, out / "queries.f32", (10_000, DIMENSIONS), "<f4")
    corpus = np.memmap(out / "vectors.f16", mode="r", dtype="<f2", shape=(COUNT,DIMENSIONS))
    source_queries = np.memmap(out / "queries.f32", mode="r", dtype="<f4", shape=(10_000,DIMENSIONS))
    query_rows = PANELS["qdrant_pre"] + PANELS["validation"]
    query_half = source_queries[query_rows].astype("<f2")
    post_indices = np.asarray(PANELS["qdrant_post"] + PANELS["validation"], dtype=int)
    deleted = np.arange(129,257)
    results = reference(corpus, query_half, BATCH, deleted, post_indices)
    validate_reference(results, corpus, query_half, BATCH, deleted, post_indices)
    np.savez(out / "references.npz", **results)
    write_copy(out / "corpus.copy", (corpus[i:i+BLOCK] for i in range(0,COUNT,BLOCK)),
               DIMENSIONS, "halfvec")
    write_copy(out / "queries.copy", [query_half], DIMENSIONS, "halfvec")
    files = ("vectors.f16","queries.f32","references.npz","corpus.copy","queries.copy")
    manifest = {
        "kind":"independent_reference_only", "rows":COUNT, "dimensions":DIMENSIONS,
        "source":"canonical SISAP23 300K", "corpus_id":"one-based source ordinal",
        "query_id":"one-based COPY ordinal; source rows follow pre-update then validation",
        "stored_type":"halfvec", "scoring":"Float64 cosine of stored halfvec coordinates",
        "tie_policy":"source ID ascending", "k":K,
        "checkpoints":list(range(BATCH,COUNT+1,BATCH)),
        "same_vector_upsert_ids":[1,128], "deleted_id_range_inclusive":[129,256],
        "panels":{name:{"first":ids[0],"last":ids[-1],"count":len(ids)}
                  for name,ids in PANELS.items()},
        "post_update_live_count":COUNT-len(deleted),
        "sha256":{f:digest(out / f) for f in files},
        "validation":"all expected IDs in range and unique, deleted IDs excluded; distances independently rescored",
        "numpy_version":np.__version__, "h5py_version":h5py.__version__,
    }
    (out / "inputs.json").write_text(json.dumps(manifest,indent=2,allow_nan=False)+"\n")
    print(out, flush=True)


if __name__ == "__main__":
    main()
