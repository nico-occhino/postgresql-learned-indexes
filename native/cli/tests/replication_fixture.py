"""Three-arm Constant-R regression through the primary driver and validator."""

import argparse
import json
from pathlib import Path

import numpy as np
import psycopg
from psycopg import sql

from native.cli.experiments.analyze_primary import analyze
from native.cli.experiments.replication_contract import Inputs, SPEC_SHA256, live_digest, sha_file
from native.cli.experiments.run_primary import run
from native.cli.experiments.validate_primary import validate
from native.cli.trainer import configure_runtime


def fixture(inputs, arm):
    plan = inputs / "plan"
    plan.mkdir(parents=True)
    rng = np.random.default_rng(71)
    corpus = rng.normal(size=(168, 4)).astype("<f2")
    query = rng.normal(size=(4, 4)).astype("<f2")
    dims = corpus.shape[1]
    k = 3
    corpus.tofile(inputs / "corpus.f16le")
    query.astype("<f4").tofile(plan / "test.queries.f32")
    np.arange(1001, 1005, dtype="<u8").tofile(plan / "test.query_ids.u64")
    batches = []
    live = np.empty(0, dtype="<u4")
    for batch, (start, end) in enumerate(((1, 121), (121, 151), (151, 169))):
        sub = plan / f"batch_{batch:02d}"
        sub.mkdir()
        new = np.arange(start, end, dtype="<u4")
        new.tofile(sub / "insert.u32")
        # Draw deletions from both old and newly inserted rows. The
        # trainer must see only surviving inserts, in their event order.
        deleted = np.concatenate((live[:len(new) // 2], new[:len(new) - len(new) // 2])) if batch else live
        deleted.tofile(sub / "delete.u32")
        live = np.setdiff1d(np.concatenate((live, new)), deleted)
        vectors = corpus[live - 1].astype(np.float64)
        v = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
        q = query.astype(np.float64)
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        ids = live[np.argsort(-(q @ v.T), axis=1, kind="stable")[:, :k]]
        ids.astype("<u8").tofile(sub / "test.gold.u64")
        batches.append({"index": batch, "inserts": len(new), "deletes": len(deleted),
                        "live_count": len(live), "live_sha256": live_digest(live),
                        "sets": {"test": {"queries": "test.queries.f32", "n": len(query),
                                          "gold": f"batch_{batch:02d}/test.gold.u64"}}})
    hashes = {str(p.relative_to(plan)): sha_file(p) for p in plan.rglob("*") if p.is_file()}
    (plan / "plan.json").write_text(json.dumps({"seed": 71, "scenario": "constant_r", "rows": len(corpus),
                                               "batches": batches, "files": hashes}))
    (inputs / "job.json").write_text(json.dumps({"profile": "fixture", "workload": "W2", "arm": arm,
                                                 "seed": 71, "spec_sha256": SPEC_SHA256, "b_max": 90,
                                                 "k": k, "dimensions": dims, "grid": [2, 8, 32],
                                                 "exhaustive": 1000,
                                                 "plan_sha256": sha_file(plan / "plan.json"),
                                                 "corpus_sha256": sha_file(inputs / "corpus.f16le")}))
    (inputs / "selection.json").write_text(json.dumps({"b_max": 90}))


def reject_bad_work(inputs, output):
    path = output / "rows.jsonl"
    clean = path.read_text()
    broken = clean.splitlines()
    row = json.loads(broken[0])
    row["counters"]["scored"] = -1
    broken[0] = json.dumps(row)
    try:
        path.write_text("\n".join(broken) + "\n")
        try:
            validate(inputs, output)
        except ValueError as error:
            if "work" not in str(error):
                raise
        else:
            raise AssertionError("validator accepted an impossible score count")
    finally:
        path.write_text(clean)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--socket", type=Path, required=True)
    p.add_argument("--scratch", type=Path, required=True)
    args = p.parse_args()
    args.scratch.mkdir(exist_ok=False)
    runtime = configure_runtime(1)
    completed = []
    for arm, db in (("CLI", "cli_replication_entropy_fixture"), ("CLI-I", "cli_replication_imbalance_fixture"), ("C-CLI", "cli_replication_centroid_fixture")):
        inputs, output = args.scratch / db / "inputs", args.scratch / db / "output"
        fixture(inputs, arm)
        output.mkdir()
        bundle = Inputs(inputs, fixture=True)
        with psycopg.connect(host=str(args.socket), dbname="postgres", autocommit=True) as control:
            control.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db)))
        with psycopg.connect(host=str(args.socket), dbname=db) as conn:
            run(conn, bundle, output, runtime)
        result = validate(bundle, output)
        assert result["counts"] == {"stored_samples": 240, "float64_audits": 3,
                                     "queries_at_budget": 48, "batch_panels": 3, "batches": 3}
        batch_rows = [json.loads(row) for row in (output / "batches.jsonl").read_text().splitlines()]
        assert [row["live_count"] for row in batch_rows] == [120, 120, 120]
        assert all(row["batch_logit_mean"] is not None for row in batch_rows[1:])
        reject_bad_work(bundle, output)
        (output / "validation.json").write_text(json.dumps(result, sort_keys=True) + "\n")
        completed.append((bundle, output))
        print(f"{arm}: 3 batches, 48 search rows, 3 Float64 oracle audits and corrupt-work rejection")
    paired = analyze(completed[0][0], completed[1][0], completed[0][1], completed[1][1])
    assert paired["resamples"] == 10000
    assert len(paired["panels"]["test"]["batches"]) == 3
    exploratory = analyze(completed[0][0], completed[2][0], completed[0][1], completed[2][1])
    assert exploratory["exploratory"] and exploratory["panels"]["test"]["W90"]["descriptive"]
    print("Paired analyzer completed 10,000 resamples on independently verified fixture arms")


if __name__ == "__main__":
    main()
