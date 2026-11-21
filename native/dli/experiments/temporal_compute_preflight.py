"""Exercise trained temporal publication, durable recovery, and SQL search."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess

import faiss
import numpy as np
import psycopg
import torch

from native.dli.experiments.run_native300k import FULL, INDEX, QUERY, compact, scan_names, write


def require(condition, message):
    if not condition:
        raise ValueError(message)


def insert_batch(db, rng, start):
    # Distinct, repeatable rows exercise the same halfvec page layout as SISAP23.
    vectors = rng.standard_normal((5000, 768), dtype=np.float32)
    with db.cursor().copy("COPY live FROM STDIN") as stream:
        for row_id, vector in enumerate(vectors, start):
            stream.write_row((row_id, "[" + ",".join(map(str, vector)) + "]"))


def status(db):
    return db.execute("SELECT dli_research.temporal_status(%s::regclass)", (INDEX,)).fetchone()[0]


def audit(db, phase, audits):
    query = db.execute("SELECT embedding::text FROM live WHERE id=7491").fetchone()[0]
    require(db.execute("SELECT count(*) FROM live").fetchone()[0] == 15000, "wrong heap population")
    with db.transaction():
        for method in ("indexscan", "indexonlyscan", "bitmapscan"):
            db.execute(f"SET LOCAL enable_{method}=off")
        statement = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + QUERY
        exact_plan = db.execute(statement, (query,)).fetchone()[0]
        require(scan_names(exact_plan) == {("Seq Scan", None)}, "exact plan is not sequential")
        exact = db.execute(QUERY, (query,)).fetchone()[0]
        db.execute("SET LOCAL enable_seqscan=off")
        db.execute("SET LOCAL enable_indexscan=on")
        db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(FULL),))
        plan = db.execute(statement, (query,)).fetchone()[0]
        require(scan_names(plan) == {("Index Scan", INDEX)}, "temporal plan is not the named index")
        actual = db.execute(QUERY, (query,)).fetchone()[0]
        require(len(set(actual)) == 30 and actual == exact, f"ordered top-30 mismatch at {phase}")
        write(audits, {"phase": phase, "query_id": 7491, "exact": exact, "actual": actual,
                       "exact_plan": exact_plan, "plan": plan})


def run(work, pg_ctl, threads):
    def connect():
        return psycopg.connect(host=work / "socket", dbname="postgres", autocommit=True)

    def control(*args):
        subprocess.run([pg_ctl, "-D", work / "db", "-w", *args], check=True)

    rng = np.random.default_rng(231121)
    with (work / "events.jsonl").open("x") as events, (work / "audits.jsonl").open("x") as audits:
        with connect() as db:
            for statement in (
                "CREATE EXTENSION vector",
                "CREATE EXTENSION lmi VERSION '0.4'",
                "CREATE EXTENSION dli VERSION '0.4'",
                "CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)",
                "CREATE TABLE flush_marker(id int)",
                "CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)"
                " WITH(temporal=true)",
            ):
                db.execute(statement)
            insert_batch(db, rng, 1)
            first = compact(db, events, 1, False, threads, 1024)
            require(first["generation"] == 2 and first["assigned"] == 5000 and first["training"],
                    "initial bounded training publication failed")
            router = (first["model_root"], first["model_sha256"])

            insert_batch(db, rng, 5001)
            second = compact(db, events, 2, False, threads, 1024)
            require(second["generation"] == 3 and second["entries"] == 10000
                    and second["assigned"] == 5000 and second["model_reused"]
                    and (second["model_root"], second["model_sha256"]) == router,
                    "occupied-level publication did not reuse its pinned router")
            insert_batch(db, rng, 10001)
            before = status(db)
            require(before["generation"] == 3 and before["buffer_entries"] == 5000 and before["ready"],
                    "incorrect buffer status before recovery")
            audit(db, "before_crash", audits)
            db.execute("CHECKPOINT")

        # A separate synchronous commit flushes the staged WAL while the
        # publication transaction remains open. Stop only this private server.
        with closing(connect()) as staged, closing(connect()) as marker:
            staged.execute("BEGIN")
            interrupted = staged.execute("SELECT dli_research.compact_temporal(%s::regclass)", (INDEX,)).fetchone()[0]
            require(interrupted["generation"] == 4 and interrupted["model_reused"],
                    "the interrupted transaction did not stage the intended generation")
            lsn = staged.execute("SELECT pg_current_wal_insert_lsn()").fetchone()[0]
            marker.execute("SET synchronous_commit=on")
            marker.execute("INSERT INTO flush_marker VALUES (1)")
            flushed = marker.execute("SELECT pg_current_wal_flush_lsn() >= %s::pg_lsn", (lsn,)).fetchone()[0]
            require(flushed, "staged WAL was not flushed")
            control("-m", "immediate", "stop")

        control("-l", work / "server.log", "-o",
                f"-h '' -k {work / 'socket'} -c dynamic_shared_memory_type=mmap -c autovacuum=off", "start")
        with connect() as db:
            require(status(db) == before, "recovery exposed the interrupted selector")
            require(db.execute("SELECT count(*) FROM flush_marker").fetchone()[0] == 1,
                    "the committed marker did not survive")
            audit(db, "after_recovery", audits)
            retry = compact(db, events, 3, False, threads, 1024)
            require(retry["generation"] == 4 and retry["entries"] == 15000 and retry["assigned"] == 5000
                    and retry["model_reused"] and (retry["model_root"], retry["model_sha256"]) == router
                    and status(db)["buffer_entries"] == 0, "recovered publication failed on retry")
            audit(db, "after_retry", audits)
            observed = {"postgresql": db.execute("SHOW server_version").fetchone()[0],
                        "extensions": dict(db.execute(
                            "SELECT extname, extversion FROM pg_extension "
                            "WHERE extname IN ('vector','lmi','dli')").fetchall())}

    return {"status": "passed", "rows": 15000, "dimension": 768, "final_generation": 4,
            "ordered_audits": 3, "committed_publications": 3, "interrupted_publication_wal_flushed": True,
            "observed": observed, "versions": {"numpy": np.__version__, "torch": torch.__version__,
                                              "faiss": faiss.__version__, "psycopg": psycopg.__version__}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("pg_ctl", type=Path)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("threads must be positive")
    # An inherited connection service could redirect a local run.
    for key in ("PGSERVICE", "PGHOSTADDR"):
        os.environ.pop(key, None)
    result = run(args.directory.resolve(), args.pg_ctl.resolve(), args.threads)
    with (args.directory / "validation.json").open("x") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
