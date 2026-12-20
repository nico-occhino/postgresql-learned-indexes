"""Concurrent inserts that nearly all add a page to the CLI index.

Usage: parallel_insert.py SOCKET [WORKERS ROWS]. Disposable server. The first rows all share one direction, so almost every bucket
starts without a page and its first insert extends the index. Two backends that receive the same new block would damage a chain; the final export must hold every row exactly once.
"""
import struct
import sys
import threading

import numpy as np
import psycopg

socket = sys.argv[1]
workers, rows = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 2 else (16, 2000)
DIM, BUCKETS, FIRST, ROUNDS = 8, 4000, 20000, 10


def insert(db, low, high, spread=1.0):
    with db.cursor().copy("COPY live (id, embedding) FROM STDIN") as out:
        for i, v in zip(range(low, high), 1 + spread * np.random.default_rng(low).normal(size=(high - low, DIM))):
            out.write(f"{i}\t[{','.join(f'{x:.4f}' for x in v)}]\n")


for round_ in range(ROUNDS):
    name = f"parallel_{round_}"
    with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
        db.execute(f"DROP DATABASE IF EXISTS {name}")
        db.execute("CREATE DATABASE " + name)

    def connect():
        return psycopg.connect(host=socket, user="task43", dbname=name, autocommit=True)
    with connect() as db:
        for extension in ("vector", "lmi VERSION '0.4'", "cli"):
            db.execute("CREATE EXTENSION " + extension)
        db.execute(f"CREATE TABLE live(id int, embedding halfvec({DIM}) NOT NULL) WITH (autovacuum_enabled=off)")
        insert(db, 0, FIRST, 0.001)
        c = np.random.default_rng(round_).normal(size=(BUCKETS, DIM))
        c = (c / np.linalg.norm(c, axis=1)[:, None]).astype("<f4")
        seal = db.execute("SELECT cli_research.heap_digest('live','embedding')").fetchone()[0]
        with db.transaction():
            for key, value in (("model", (struct.pack("<4s3I", b"CLC1", DIM, 0, BUCKETS) + c.tobytes()).hex()), ("heap_digest", seal),
                               ("entropy", "0"), ("bucket_max", str(2 * FIRST // BUCKETS)), ("imbalance", "off")):
                db.execute("SELECT set_config(%s,%s,true)", ("cli.build_" + key, value))
            db.execute("CREATE INDEX cli_idx ON live USING cli (embedding cli_research.halfvec_cosine_ops)")
        before = db.execute("SELECT pg_relation_size('cli_idx')/8192").fetchone()[0]
    errors, gate = [], threading.Barrier(workers)

    def work(w):
        try:
            with connect() as db:
                db.execute("LOAD 'vector'")
                db.execute("SET cli.cache_model=on")
                gate.wait()
                insert(db, FIRST + w * rows, FIRST + (w + 1) * rows, 1000.0)
        except Exception as error:  # noqa: BLE001 - reported below
            errors.append(str(error).splitlines()[0])
    threads = [threading.Thread(target=work, args=(w,)) for w in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors, f"round {round_}: {len(errors)} of {workers} writers failed: {errors[0]}"
    with connect() as db:
        pages = db.execute("SELECT pg_relation_size('cli_idx')/8192").fetchone()[0] - before
        frames = db.execute("SELECT * FROM cli_research.maintenance_stream('cli_idx'::regclass)", binary=True).fetchall()
        m = np.frombuffer(b"".join(bytes(f[0]) for f in frames[1:]), dtype=[("block", ">u4"), ("offset", ">u2"), ("bucket", ">i8")])
        tids = {(int(b), int(o)) for b, o in zip(m["block"], m["offset"])}
        heap = {tuple(map(int, r[0].strip("()").split(","))) for r in db.execute("SELECT ctid::text FROM live")}
        assert len(m) == len(heap) == FIRST + workers * rows and tids == heap, "postings differ from the table"
    with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
        db.execute("DROP DATABASE " + name)
    print(f"round {round_}: {workers} writers, {workers * rows} rows, {pages} new pages, all rows present once", flush=True)
