"""Model cache and streamed export. Usage: stream_cache.py SOCKET CORPUS (a disposable server, real Float16 rows)."""
import json
import sys

import numpy as np
import psycopg

from native.cli.trainer import CentroidRouter, Router, Settings, build, configure_runtime, maintain, RowsOnDemand
from native.dli.experiments.temporal_quality import literal
from tools.pg_a13 import Arm, copy_range

N, STEP, DIM = 6000, 1500, 768


def main(socket, corpus):
    configure_runtime(1)
    vectors = np.memmap(corpus, "<f2", "r", shape=(N + 4 * STEP, DIM))

    def connect(cache="on"):
        db = psycopg.connect(host=socket, user="task43", dbname="cliscale", autocommit=True, prepare_threshold=None)
        db.execute("LOAD 'vector'")
        db.execute("SET cli.cache_model=" + cache)
        for s in ("enable_seqscan=off", "cli.search_budget=300"):
            db.execute("SET " + s)
        return db
    for kind in ("cli", "ccli"):
        with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
            db.execute("DROP DATABASE IF EXISTS cliscale WITH (FORCE)")
            db.execute("CREATE DATABASE cliscale")
        arm = Arm(dict(arm=kind, workers=1, bucket_max=300), vectors, connect, None)
        arm.create()
        a, plain, checks = arm.db, connect("off"), 0

        def search(db, q):
            return [x[0] for x in db.execute("SELECT id FROM live ORDER BY embedding <=> %s::halfvec LIMIT 30", (literal(vectors[q].astype("f4")),))]

        def compare(label):
            nonlocal checks
            for q in range(0, N, N // 12):
                assert search(a, q) == search(plain, q), label
                checks += 1

        def export_equal():
            state, ids, bucket = arm.members()
            old = a.execute("SELECT cli_research.maintenance_export('cli_idx'::regclass)").fetchone()[0]
            tid = dict(a.execute("SELECT id, ctid::text FROM live").fetchall())
            assert [old["members"][tid[i]] for i in ids.tolist()] == bucket.tolist() and len(old["members"]) == len(ids)
            assert {k: v for k, v in old.items() if k not in ("members", "model")} == {k: v for k, v in state.items() if k != "model"}
            assert bytes.fromhex(old["model"]) == state["model"]
            return state, ids, bucket

        def publish(db, batch, high):
            state, ids, bucket = export_equal()
            state["batch"] = batch
            model, trace = maintain(ids.astype(np.uint64), RowsOnDemand(vectors, high), bucket,
                                    np.arange(high - STEP + 1, high + 1, dtype=np.uint64), state["model"], state, Settings())
            assert trace["path"] != "noop"
            assert db.execute("SELECT cli_research.maintenance_publish('cli_idx'::regclass,%s,%s,%s::bigint[],%s::bigint[],%s,true)",
                              (state["digest"], model, trace["bucket_ids"], trace["affected"], trace["recluster"])).fetchone()[0] == "published"

        def laps(name):
            pass
        arm.cli(0, 1, N + 1, {}, laps)
        compare("after build")
        high = N
        for batch in range(1, 4):
            copy_range(a, vectors, high + 1, high + STEP + 1)  # cached inserts
            high += STEP
            compare("after inserts")
            publish(plain, batch, high)  # another session publishes
            compare("after a publication by another session")
            copy_range(a, vectors, high + 1, high + 2)  # the cached session must route with the new model
            state, ids, bucket = export_equal()
            router = (CentroidRouter if kind == "ccli" else Router).decode(state["model"])
            row = RowsOnDemand(vectors, high + 1)[np.array([high])]
            if kind == "ccli":
                expected = int(np.argmin(((router.centers - row) ** 2).sum(axis=1)))
            else:
                import torch
                expected = int(router(torch.from_numpy(row)).argmax())
            assert state["bucket_ids"][expected] == bucket[high], "insert used an old model"
            a.execute("DELETE FROM live WHERE id=%s", (high + 1,))
            a.execute("VACUUM (INDEX_CLEANUP ON) live")
        a.execute("BEGIN")  # a publication that rolls back
        copy_range(a, vectors, high + 1, high + STEP + 1)
        publish(a, 4, high + STEP)
        search(a, 0)
        a.execute("ROLLBACK")
        compare("after a rolled-back publication")
        print(kind, "cached and uncached searches equal:", checks, flush=True)
        a.close()
        plain.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
