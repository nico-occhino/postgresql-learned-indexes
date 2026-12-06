"""Disposable 6K halfvec gate for F-PG's trained DLI-best publication path.

This is an engineering known answer, not a 100K rehearsal or a performance
measurement. It requires an already-created empty `live` table and temporal
index in a private socket-only PostgreSQL cluster.
"""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
import psycopg

from native.dli.experiments.r3_validation import id_digest
from native.dli.experiments.run_native300k import scan_names
from native.dli.experiments.task43_temporal_batch import TemporalBatch
from native.dli.experiments.temporal_quality import literal

ROWS = 6000
DIM = 768


class OneFixtureBatch:
    shards = 1

    def advance(self):
        return {"batch": 0, "insert_ids": list(range(1, ROWS + 1)),
                "delete_ids": [], "live_count": ROWS,
                "live_sha256_u32le": id_digest(range(1, ROWS + 1))}


def run(corpus, output):
    if not Path(os.environ.get("PGHOST", "")).is_absolute():
        raise ValueError("a private PostgreSQL socket is required")
    if corpus.stat().st_size < ROWS * DIM * 2:
        raise ValueError("corpus is shorter than the fixture")
    vectors = np.memmap(corpus, dtype="<f2", mode="r", shape=(corpus.stat().st_size // (DIM * 2), DIM))[:ROWS]
    payload_r = np.arange(ROWS, dtype=np.int32) % 10000
    payload_rc = np.arange(ROWS, dtype=np.int32) % 100
    with psycopg.connect(autocommit=True, prepare_threshold=None) as db:
        if db.execute("SELECT count(*) FROM live").fetchone()[0] != 0:
            raise ValueError("fixture heap is not empty")
        db.execute("SET dli.temporal_consolidate=on")
        before = db.execute("SELECT dli_research.temporal_status('temporal_idx')").fetchone()[0]
        if before["generation"] != 1 or before["buffer_capacity"] != 5000:
            raise ValueError("unexpected initial temporal index state")
        result = TemporalBatch(OneFixtureBatch(), db, vectors, payload_r, payload_rc,
                               "dli_best", threads=2).advance()
        if result["trained_publications_total"] < 1:
            raise ValueError("fixture did not publish a trained router")
        trained = [event for event in result["publications"] if not event["model_reused"]]
        after = db.execute("SELECT dli_research.temporal_status('temporal_idx')").fetchone()[0]
        if after["generation"] <= before["generation"] or after["levels"] < 1:
            raise ValueError("trained generation was not published")
        q = literal(vectors[0])
        with db.transaction():
            db.execute("SET LOCAL enable_indexscan=off")
            db.execute("SET LOCAL enable_bitmapscan=off")
            exact = db.execute(
                "SELECT id FROM live ORDER BY embedding <=> %s::halfvec,id LIMIT 30", (q,)
            ).fetchall()
        with db.transaction():
            db.execute("SET LOCAL enable_seqscan=off")
            db.execute("SET LOCAL enable_sort=off")
            db.execute("SET LOCAL dli.temporal_budget=6000")
            db.execute("SET LOCAL dli.temporal_allocation=proportional")
            stmt = "SELECT id FROM live ORDER BY embedding <=> %s::halfvec LIMIT 30"
            plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + stmt, (q,)).fetchone()[0]
            found = db.execute(stmt, (q,)).fetchall()
        if scan_names(plan) != {("Index Scan", "temporal_idx")}:
            raise ValueError("trained DLI-best query missed its named index scan")
        if [row[0] for row in found] != [row[0] for row in exact]:
            raise ValueError("trained all-candidate route differs from exact top 30")
        evidence = {"kind": "disposable trained-publication fixture",
                    "corpus_prefix_sha256": sha256(vectors.tobytes()).hexdigest(),
                    "before": before, "after": after,
                    "trained_publications": len(trained),
                    "model_sha256": [event["model_sha256"] for event in trained],
                    "live_count": result["live_count"],
                    "live_sha256_u32le": result["live_sha256_u32le"],
                    "exact_top30": [row[0] for row in exact],
                    "named_plan": plan, "status": "PASS"}
        output.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
        return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.corpus, args.output)


if __name__ == "__main__":
    main()
