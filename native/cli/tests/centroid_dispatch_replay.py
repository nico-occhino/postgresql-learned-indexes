"""Small C-CLI replay and isolated FAISS arithmetic checks."""
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import psycopg
from psycopg import sql

from native.cli.experiments.run_primary import INDEX, TABLE, create_index, maintain_index
from native.cli.tests.smoke import apply_batch, read_census, router_input
from native.cli.trainer import Settings, configure_runtime, faiss, sample, seed_for, targets


def digest(a):
    return hashlib.sha256(a).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket", type=Path, required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not args.socket.is_absolute() or not args.socket.is_dir():
        parser.error("use an absolute private Unix socket directory for a disposable cluster")
    runtime = configure_runtime(1)
    rng = np.random.default_rng(42)
    corpus = rng.normal(size=(2300, 768)).astype("<f2")
    corpus[1400:] = (corpus[0].astype(np.float32) + 0.02 * rng.normal(size=(900, 768))).astype("<f2")
    settings = Settings()
    inputs = SimpleNamespace(corpus=corpus, job={"arm": "C-CLI", "b_max": 90})
    ids0 = np.arange(1, 1401, dtype=np.uint64)
    x = router_input(corpus[:len(ids0)])
    k = 2 * len(ids0) // inputs.job["b_max"]
    manifest = []
    chosen = sample(np.arange(len(x)), min(len(x), k * inputs.job["b_max"] // 10),
                    ids0, settings.seed, "build/sample", manifest)
    sample_x = x[chosen]
    cluster_seed = seed_for(settings.seed, "build/cluster")
    centers, labels = targets(sample_x, k, cluster_seed)
    normal_probe = sample_x.copy()
    faiss.normalize_L2(normal_probe)
    score_probe = faiss.IndexFlatIP(sample_x.shape[1])
    score_probe.add(sample_x[:k])
    scores, ids = score_probe.search(sample_x[k:], k)
    np.savez(args.out / f"{args.case}.npz", centers=centers, labels=labels,
             normal_probe=normal_probe, scores=scores, nearest=ids)
    db = f"cli_replay_{args.case}"
    with psycopg.connect(host=str(args.socket), dbname="postgres", autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db)))
    records = []
    states = {}
    with psycopg.connect(host=str(args.socket), dbname=db) as conn:
        for ext in ("vector", "lmi VERSION '0.4'", "cli VERSION '0.1'"):
            conn.execute("CREATE EXTENSION " + ext)
        conn.execute("CREATE TABLE cli_primary (id bigint PRIMARY KEY, embedding halfvec(768) NOT NULL) "
                     "WITH (autovacuum_enabled=off)")
        conn.commit()
        first = 1
        for batch, stop in enumerate((1400, 1700, 2000, 2300)):
            new = np.arange(first, stop + 1, dtype=np.uint64)
            live = np.arange(1, stop + 1, dtype=np.uint64)
            apply_batch(conn, TABLE, new, np.empty(0, dtype=np.uint64), corpus)
            if batch == 0:
                trace = create_index(conn, inputs, live, settings)
                assert trace["samples"] == manifest
            else:
                trace, _, _ = maintain_index(conn, inputs, live, new, batch, settings)
            ids, buckets, state = read_census(conn, TABLE, INDEX)
            assert np.array_equal(ids, live)
            remaining = state["bucket_ids"]
            states[f"batch_{batch}_buckets"] = buckets
            states[f"batch_{batch}_model"] = np.frombuffer(state["model"], dtype=np.uint8)
            records.append({"batch": batch, "live": len(ids), "generation": state["generation"],
                            "bucket_count": len(remaining), "path": trace["path"],
                            "model_sha256": digest(state["model"]),
                            "membership_sha256": digest(buckets.astype("<i8").tobytes()),
                            "map_sha256": digest(np.asarray(remaining, dtype="<u8").tobytes()),
                            "training_samples": trace["samples"]})
            first = stop + 1
    np.savez(args.out / f"{args.case}_state.npz", **states)
    report = {"case": args.case, "faiss": faiss.get_compile_options(), "runtime": runtime,
              "corpus_sha256": digest(corpus.tobytes()), "trainer_input_sha256": digest(sample_x.tobytes()),
              "build_sample": manifest[0], "cluster_seed": cluster_seed, "batches": records}
    (args.out / f"{args.case}.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
