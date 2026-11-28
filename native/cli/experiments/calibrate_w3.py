"""Bounded W3 validation-only platform calibration. Does not compute recall."""

import argparse
import os
from pathlib import Path
import resource
from time import perf_counter

import numpy as np
import psycopg

from native.cli.experiments.replication_contract import GRID, EXHAUSTIVE, emit, live_digest, pinned_file, read_json, require
from native.cli.experiments.run_primary import TABLE, INDEX, approximate, create_index, maintain_index, oracle, vector_literal
from native.cli.tests.smoke import apply_batch, read_census
from native.cli.trainer import Settings, configure_runtime

PANELS = ("mq_val", "ids_val", "ood_val")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "corpus", "socket", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--plan-sha", required=True)
    p.add_argument("--corpus-sha", required=True)
    a = p.parse_args()
    runtime = configure_runtime(1)
    plan = read_json(pinned_file(a.plan, "plan.json", a.plan_sha))
    require(plan["scenario"] == "shift" and plan["seed"] == 20261202 and plan["rows"] == 1_000_000,
            "calibration accepts only the authorized W3 validation plan")
    corpus = np.memmap(pinned_file(a.corpus.parent, a.corpus.name, a.corpus_sha), dtype="<f2",
                       mode="r", shape=(1_000_000, 768))
    inputs = type("CalibrationInput", (), {"corpus": corpus, "job": {"b_max": 500, "arm": "CLI"}})
    settings = Settings()
    live = np.zeros(1_000_001, dtype=bool)
    notices = []
    with psycopg.connect(host=str(a.socket), dbname="cli_calibration") as conn, a.out.open("x") as stream:
        conn.add_notice_handler(lambda diag: notices.append(diag.message_primary))
        conn.execute("CREATE EXTENSION vector")
        conn.execute("CREATE EXTENSION lmi VERSION '0.4'")
        conn.execute("CREATE EXTENSION cli")
        conn.execute("CREATE TABLE cli_primary (id bigint PRIMARY KEY, embedding halfvec(768) NOT NULL) "
                     "WITH (autovacuum_enabled=off)")
        conn.commit()
        emit(stream, {"kind": "identity", "scope": "calibration_only", "plan_sha": a.plan_sha,
                      "corpus_sha": a.corpus_sha, "seed": 20261202, "b_max": 500, "arm": "CLI",
                      "panels": PANELS, "runtime": runtime, "server": conn.info.server_version,
                      "revision": os.environ["CLI_CALIBRATION_REVISION"]})
        for b, claim in enumerate(plan["batches"][:3]):
            mutation = []
            for tag in ("insert", "delete"):
                name = f"batch_{b:02d}/{tag}.u32"
                mutation.append(np.fromfile(pinned_file(a.plan, name, plan["files"][name]), dtype="<u4"))
            ins, dels = mutation
            live[ins], live[dels] = True, False
            ids = np.flatnonzero(live).astype(np.uint64)
            require(len(ids) == claim["live_count"] and live_digest(ids) == claim["live_sha256"], "live ledger mismatch")
            start = perf_counter()
            apply_batch(conn, TABLE, ins, dels, corpus)
            ingest = perf_counter() - start
            start = perf_counter()
            if b:
                trace, _, current = maintain_index(conn, inputs, ids, ins, b, settings)
            else:
                trace = create_index(conn, inputs, ids, settings)
                visible, _, current = read_census(conn, TABLE, INDEX)
                require(np.array_equal(ids, visible), "census mismatch")
            emit(stream, {"kind": "batch", "batch": b, "live": len(ids), "generation": current["generation"],
                          "publication": trace["publication"], "ingest_s": ingest,
                          "maintenance_inclusive_s": perf_counter() - start,
                          "trainer_wall_s": trace["training_wall_seconds"],
                          "trainer_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
            for name in PANELS:
                meta = claim["sets"][name]
                key = meta["queries"]
                require(meta["n"] == 64, "only the authorized validation panel is accepted")
                queries = np.fromfile(pinned_file(a.plan, key, plan["files"][key]), dtype="<f4").reshape(64, 768)
                for pos, q in enumerate(queries):
                    params = dict(q=vector_literal(q.astype("<f2")), k=30, offset=29, epsilon=768 * 2**-24)
                    total_start = perf_counter()
                    _, truth = oracle(conn, params)
                    emit(stream, dict(kind="query", batch=b, panel=name, position=pos, budget="exact",
                                      scored=len(ids), wall_s=perf_counter() - total_start))
                    prior = 0
                    for budget in (*GRID, EXHAUSTIVE):
                        start = perf_counter()
                        _, row = approximate(conn, params, budget, notices)
                        work = row["counters"]["scored"]
                        require(prior <= work and row["counters"]["generation"] == current["generation"],
                                "nonmonotone work or incorrect selected generation")
                        if budget == EXHAUSTIVE:
                            require(work == len(ids) and row["returned"] == truth["top"],
                                    "exhaustive CLI differs from exact canonical top-30")
                        prior = work
                        emit(stream, dict(kind="query", batch=b, panel=name, position=pos, budget=budget,
                                          scored=work, wall_s=perf_counter() - start))
        emit(stream, {"kind": "complete", "checked_queries": 576, "query_configurations": 576 * (len(GRID) + 2)})


if __name__ == "__main__":
    main()
