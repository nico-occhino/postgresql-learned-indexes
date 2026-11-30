"""Compare all three training transports on a fixed, real halfvec hierarchy."""
import argparse
import io
import json
from pathlib import Path

import psycopg

from native.dli.experiments.run_native300k import INDEX, compact, copy_into, train_locked, train_stream


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(db, corpus, threads, chunk_rows):
    for statement in (
        "CREATE EXTENSION vector", "CREATE EXTENSION lmi VERSION '0.4'",
        "CREATE EXTENSION dli VERSION '0.4'", "ALTER EXTENSION dli UPDATE TO '0.5'",
        "CREATE TABLE incoming(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)",
        "CREATE TABLE live(LIKE incoming INCLUDING ALL)",
        "CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH(temporal=true)",
    ):
        db.execute(statement)
    copy_into(db, "incoming", corpus)
    db.execute("INSERT INTO live SELECT * FROM incoming WHERE id<=50000 ORDER BY id")
    compact(db, io.StringIO(), 1, False, threads, export_mode="sample")
    db.execute("INSERT INTO live SELECT * FROM incoming WHERE id>50000 AND id<=120000 ORDER BY id")
    sql = "SELECT dli_research.temporal_training_stream('temporal_idx',false,%s::bigint[])"
    plan = db.execute("EXPLAIN (FORMAT JSON) " + sql, (None,)).fetchone()[0]
    require(plan[0]["Plan"]["Node Type"] == "ProjectSet", "the executor did not use ProjectSet")
    # A LIMIT may stop the SRF before any data frames are read. Close that
    # statement and verify a new command in the same backend still succeeds.
    with db.transaction():
        header = db.execute(sql + " LIMIT 1", ([0, 15],)).fetchone()[0]
        require(len(header) == 12, "partial consumption did not return the header")
    for bad in ([0, 0], [120000], [-1], [5, 2], [None]):
        try:
            with db.transaction():
                db.execute(sql, (bad,)).fetchall()
        except psycopg.DatabaseError as error:
            require("unique, sorted, and in range" in str(error), "unexpected ordinal error")
        else:
            raise ValueError("accepted an invalid ordinal list")

    profiles = []
    first = None
    # Reverse the sequence for a second pass to expose cache/order effects.
    for mode in ("range", "full", "sample", "sample", "full", "range"):
        with db.transaction():
            if mode == "range":
                model, record = train_locked(db, 2, False, threads, chunk_rows, INDEX)
            else:
                model, record = train_stream(db, 2, False, threads, INDEX, mode)
        require(record["population"] == 120000 and record["sample_count"] == 100000,
                "fixture did not use a strict subset")
        evidence = (model, *(record[key] for key in ("export_sha256", "sample_order_sha256", "sample_sha256")))
        if first is None:
            first = evidence
        require(evidence == first, "transport changed source hash, sample order, sample bytes or model bytes")
        profiles.append(record)
    return {"status": "passed", "source_rows": 120000, "chunk_rows": chunk_rows,
            "range_and_stream_equivalence": True, "sample_bytes_and_order_equivalence": True,
            "models_byte_identical": True, "partial_consumption_and_invalid_ordinals": "passed",
            "server_plan": plan, "profiles": profiles}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus_copy", type=Path)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--chunk-rows", type=int, default=10000)
    args = parser.parse_args()
    with psycopg.connect("", autocommit=True) as db:
        print(json.dumps(check(db, args.corpus_copy, args.threads, args.chunk_rows), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
