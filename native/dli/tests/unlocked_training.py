"""Exercise the unlocked trainer against a disposable native PostgreSQL instance."""
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import psycopg

from native.dli.experiments.unlocked_training import compact_unlocked

INSERT = """INSERT INTO lock_fixture
SELECT i, (ARRAY[1.0,i/100000.0,mod(i,31)/100.0]::float8[]
       || array_fill(0.0::float8,ARRAY[125]))::halfvec
FROM generate_series(%s::int,%s::int) i ORDER BY i"""
INDEX = "public.temporal_idx"
ORDER = """SELECT id FROM lock_fixture ORDER BY v <=>
    (ARRAY[1.0,0.04,0.13]::float8[] || array_fill(0.0::float8,ARRAY[125]))::halfvec, id LIMIT 30"""


def status(db):
    return db.execute("SELECT dli_research.temporal_status(%s::regclass)", (INDEX,)).fetchone()[0]


def setup(db):
    db.execute("DROP TABLE IF EXISTS lock_fixture")
    db.execute("CREATE TABLE lock_fixture(id int PRIMARY KEY,v halfvec(128) NOT NULL)")
    db.execute("""CREATE INDEX temporal_idx ON lock_fixture USING dli (v dli_research.dli_halfvec_cosine_ops)
                  WITH (temporal=true,recycle_postings=true)""")
    db.execute(INSERT, (1, 5000))


def exact_gate(db):
    with db.transaction():
        db.execute("SET LOCAL enable_indexscan=off")
        db.execute("SET LOCAL enable_bitmapscan=off")
        expected = db.execute(ORDER).fetchall()
    with db.transaction():
        db.execute("SET LOCAL enable_seqscan=off")
        db.execute("SET LOCAL enable_sort=off")
        db.execute("SET LOCAL dli.temporal_budget=2147483647")
        assert "temporal_idx" in json.dumps(db.execute("EXPLAIN (FORMAT JSON) " + ORDER).fetchone()[0])
        assert db.execute(ORDER).fetchall() == expected


def vacuum(writer):
    writer.execute("DELETE FROM lock_fixture WHERE id = 9")
    writer.execute(INSERT, (6000, 6000))
    writer.execute("VACUUM (INDEX_CLEANUP ON) lock_fixture")


def check_stale(db, writer, label, mutate, *, ready_to_retry=True):
    setup(db)
    result = {}
    start = time.monotonic()

    def during_training(phase):
        if phase == "after_export_commit":
            mutate(writer)
            result["mutation_s"] = time.monotonic() - start
            result["generation_after_mutation"] = status(writer)["generation"]

    event = compact_unlocked(db, StringIO(), 1, False, 2, INDEX,
                             export_mode="sample", observe=during_training)
    assert event.get("stale_training_source") and not event["published"], event
    assert status(db)["generation"] == result["generation_after_mutation"]
    retry = compact_unlocked(db, StringIO(), 1, False, 2, INDEX, export_mode="sample")
    assert retry["published"] == ready_to_retry, retry
    exact_gate(db)
    print(json.dumps({"case":label, "stale_rejected":True, "retry_published":retry["published"],
                      "exact_top30":True, **result, "revalidation_s":event["revalidation_seconds"]}))


def main():
    socket = Path(os.environ["PGHOST"])
    if not socket.is_absolute():
        raise SystemExit("use a private Unix socket")
    with psycopg.connect(autocommit=True) as db, psycopg.connect(autocommit=True) as writer:
        writer.execute("SET lock_timeout = '500ms'")
        for extension in ("vector", "lmi", "dli"):
            db.execute("CREATE EXTENSION " + extension)
        check_stale(db, writer, "insert", lambda c: c.execute(INSERT, (5001, 5010)))
        check_stale(db, writer, "vacuum", vacuum)
        check_stale(db, writer, "reindex", lambda c: c.execute("REINDEX INDEX temporal_idx"))
        def competing_publication(connection):
            event = compact_unlocked(connection, StringIO(), 1, False, 2, INDEX, export_mode="sample")
            assert event["published"], event

        check_stale(db, writer, "second_publisher", competing_publication, ready_to_retry=False)
        setup(db)
        process = subprocess.run(
            [sys.executable, "-m", "native.dli.experiments.maintain_temporal", INDEX, "--once",
             "--unlocked-training", "--training-export", "sample", "--threads", "2"],
            capture_output=True, text=True, check=True, timeout=60,
        )
        cli = json.loads(process.stdout)
        assert cli["published"] and cli["unlocked_training"], cli
        exact_gate(db)
        print(json.dumps({"case":"worker_cli", "published":True, "exact_top30":True,
                          "trainer_s":cli["training"]["trainer_wall_seconds"],
                          "revalidation_s":cli["revalidation_seconds"]}))


if __name__ == "__main__":
    main()
