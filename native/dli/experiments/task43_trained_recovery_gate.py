"""Check a committed F-PG trained generation after immediate PostgreSQL restart."""

import argparse
import json
import os
from pathlib import Path

import psycopg

from native.dli.experiments.r3_validation import id_digest
from native.dli.experiments.run_native300k import scan_names
from native.dli.experiments.task43_temporal_batch import posting_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST", "")).is_absolute():
        parser.error("a private PostgreSQL socket is required")
    prior = json.loads(args.before.read_text())
    with psycopg.connect(autocommit=True, prepare_threshold=None) as db:
        status = db.execute("SELECT dli_research.temporal_status('temporal_idx')").fetchone()[0]
        if status != prior["after"]:
            raise ValueError("committed trained generation changed after recovery")
        ids = [row[0] for row in db.execute("SELECT id FROM live ORDER BY id")]
        census = db.execute("SELECT dli_research.temporal_bucket_census('temporal_idx')").fetchone()[0]
        if (len(ids) != prior["live_count"] or
            id_digest(ids) != prior["live_sha256_u32le"] or
            posting_count(census) != len(ids)):
            raise ValueError("heap/index membership changed after recovery")
        q = db.execute("SELECT embedding::text FROM live WHERE id=1").fetchone()[0]
        with db.transaction():
            db.execute("SET LOCAL enable_indexscan=off")
            db.execute("SET LOCAL enable_bitmapscan=off")
            exact = [row[0] for row in db.execute(
                "SELECT id FROM live ORDER BY embedding <=> %s::halfvec,id LIMIT 30", (q,)
            )]
        with db.transaction():
            db.execute("SET LOCAL enable_seqscan=off")
            db.execute("SET LOCAL enable_sort=off")
            db.execute("SET LOCAL dli.temporal_budget=6000")
            db.execute("SET LOCAL dli.temporal_allocation=proportional")
            stmt = "SELECT id FROM live ORDER BY embedding <=> %s::halfvec LIMIT 30"
            plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + stmt, (q,)).fetchone()[0]
            found = [row[0] for row in db.execute(stmt, (q,))]
        if scan_names(plan) != {("Index Scan", "temporal_idx")}:
            raise ValueError("recovered index plan was not the trained temporal index")
        if found != exact or found != prior["exact_top30"]:
            raise ValueError("recovered trained index disagrees with exact top 30")
        args.after.write_text(json.dumps({"status": "PASS", "generation": status["generation"],
                                          "live_count": len(ids), "live_sha256_u32le": id_digest(ids),
                                          "postings": posting_count(census), "exact_top30": exact,
                                          "named_plan": plan}, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
