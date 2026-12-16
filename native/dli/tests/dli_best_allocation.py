"""Check allocation on a private cluster with an independent posting census."""
import argparse
import json
import os
from pathlib import Path
import struct

import psycopg

from native.dli.experiments.dli_best_allocation import compare_native
from native.dli.experiments.r3_validation import configure
from native.dli.experiments.run_native300k import scan_names
from native.dli.experiments.temporal_quality import traced

PARAMETER_QUERY = "SELECT ARRAY(SELECT id FROM live ORDER BY embedding <=> %s::halfvec LIMIT 30)"
TEST_QUERIES = ("[1,0.123,0.21]", "[1,0.7,0.042]", "[1,0.92,0.311]", "[1,0.014,0.151]")


def router(buckets):
    # Three small linear regions create several genuinely occupied
    # buckets. Other classes are kept in the softmax at low probability.
    hidden = (0., 1., 0., 0., 0., 1., 0., 0.)
    output = [0., 0., 2., 0., 0., 3.] + [0.] * (2 * (buckets - 3))
    bias = [0.45, -0.1, 0.] + [-10.] * (buckets - 3)
    return struct.pack(f"<4s3I{8 + 3 * buckets}f", b"LMI1", 3, 2, buckets, *hidden, *output, *bias)


def setup(db, tracking):
    for ext in ("vector", "lmi", "dli"):
        db.execute(f"CREATE EXTENSION {ext}")
    db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(3) NOT NULL)")
    flags = "temporal=true,recycle_postings=true"
    if tracking:
        flags += ",track_live=true"
    db.execute(f"CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH ({flags})")
    for first in range(1, 65_002, 5000):
        end = min(first + 4999, 66517)
        db.execute("""INSERT INTO live SELECT i,
                      ARRAY[1.0,i/100000.0,mod(i,311)/1000.0]::float8[]::halfvec
                      FROM generate_series(%s::int,%s::int) i""", (first, end))
        model = {1: 10, 50001: 100, 55001: 10}.get(first)
        if end - first == 4999:
            db.execute("SELECT dli_research.compact_temporal('temporal_idx',%s)",
                       (router(model) if model else None,))
    db.execute("DELETE FROM live WHERE id % 4 = 0")
    db.execute("CREATE TABLE allocation_flush(id int)")


def check(db, proportional):
    census = db.execute("SELECT dli_research.temporal_bucket_census('temporal_idx')").fetchone()[0]
    if len(census["levels"]) != 2 or sum(b["live"] > 0 for l in census["levels"] for b in l["buckets"]) < 3:
        raise ValueError("fixture failed to create a nontrivial multi-level topology")
    results = []
    for query in TEST_QUERIES:
        for budget in (1, 1000, 8000, 25_000, 2_000_000):
            with db.transaction():
                configure(db)
                db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))
                if proportional:
                    db.execute("SET LOCAL dli.temporal_allocation=proportional")
                plan = db.execute("EXPLAIN (FORMAT JSON) " + PARAMETER_QUERY, (query,)).fetchone()[0]
                if scan_names(plan) != {("Index Scan", "temporal_idx")}:
                    raise ValueError("allocation fixture missed the named index")
                if proportional:
                    row, work, _ = compare_native(db, PARAMETER_QUERY, (query,), budget, census)
                else:
                    row, (slots, scored, _) = traced(db, PARAMETER_QUERY, (query,))
                    work = {"scored": scored, "slots": slots}
                ids, = row
                results.append({"budget": budget, "query": query, "ids": ids, **work})
    return {"census": {k: v for k, v in census.items() if k != "levels"},
            "level_work": [{"level": l["level"], "bucket_counts": [(b["slots"], b["live"]) for b in l["buckets"]]}
                           for l in census["levels"]], "rows": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("setup-control", "setup-tracked", "check-control", "check-proportional"))
    mode = parser.parse_args().operation
    if not Path(os.environ.get("PGHOST", "")).is_absolute():
        parser.error("a private PostgreSQL socket is required")
    with psycopg.connect(autocommit=True, prepare_threshold=None) as db:
        if mode.startswith("setup"):
            setup(db, mode.endswith("tracked"))
        else:
            print(json.dumps(check(db, mode.endswith("proportional")), sort_keys=True))


if __name__ == "__main__":
    main()
