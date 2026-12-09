"""Paced mixed-load and recovery fixture for the temporal DLI worker."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Condition, Event, Thread
import time

import numpy as np
import psycopg

from native.dli.experiments.r3_validation import DIM, KNOWN_QUERY, configure, copy_rows, id_digest
from native.dli.experiments.run_native300k import FULL, INDEX, QUERY, scan_names
from native.dli.experiments.temporal_quality import literal, write

STATUS = "SELECT dli_research.temporal_status('temporal_idx')"
SETUP = (
    "CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)",
    """CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
       WITH (temporal=true,recycle_postings=true,recycle_drained_buffer=true,
             recycle_buffer_anchors=true,recycle_metadata=true)""",
    """CREATE TRIGGER temporal_wakeup AFTER INSERT OR UPDATE ON live FOR EACH STATEMENT
       EXECUTE FUNCTION dli_research.notify_temporal_maintenance()""",
)


def connect(schema, *, timeout="60s"):
    db = psycopg.connect(autocommit=True, prepare_threshold=None)
    db.execute(f"SET search_path={schema},public")
    db.execute("SELECT set_config('statement_timeout',%s,false)", (timeout,))
    return db


class PublicationLog:
    """Acknowledge an event only after its JSON record has been flushed."""

    def __init__(self):
        self.condition = Condition()
        self.generations = set()
        self.closed = False

    def record(self, generation):
        with self.condition:
            self.generations.add(generation)
            self.condition.notify_all()

    def close(self):
        with self.condition:
            self.closed = True
            self.condition.notify_all()

    def await_generation(self, generation, deadline):
        with self.condition:
            if not self.condition.wait_for(
                lambda: generation in self.generations or self.closed,
                timeout=max(0, deadline - time.monotonic()),
            ) or generation not in self.generations:
                raise RuntimeError(f"worker did not log committed generation {generation}")


@contextmanager
def worker(schema, mode, path, suffix):
    args = [sys.executable, "-m", "native.dli.experiments.maintain_temporal",
            f"{schema}.temporal_idx", "--listen", "--interval", "1", "--threads", "2",
            "--training-export", "sample"]
    if mode == "unlocked":
        args.append("--unlocked-training")
    with (path / f"maintenance-{suffix}.jsonl").open("x") as stdout, (path / f"maintenance-{suffix}.err").open("x") as stderr:
        process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=stderr, text=True)

        log = PublicationLog()

        def record():
            try:
                with process.stdout:
                    for line in process.stdout:
                        row = json.loads(line)
                        write(stdout, {"observed_at":time.monotonic(), **row})
                        if row["published"]:
                            log.record(row["generation"])
            finally:
                log.close()

        relay = Thread(target=record)
        relay.start()
        try:
            yield process, log
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            relay.join()


def drain(db, process, log, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("maintenance process exited")
        state = db.execute(STATUS).fetchone()[0]
        if not state["ready"]:
            if state["generation"] > 1:
                log.await_generation(state["generation"], deadline)
            return state
        time.sleep(.1)
    raise TimeoutError("ready backlog did not drain")


def schedule(db, path, start, jobs, operation):
    with (path).open("x") as results:
        for offset, argument in jobs:
            due = start + offset
            time.sleep(max(0, due - time.monotonic()))
            began = time.monotonic()
            extra = operation(db, argument)
            ended = time.monotonic()
            write(results, {"scheduled":due, "start":began, "end":ended, **extra})


def audit(db, queries, live):
    actual_live = {row[0] for row in db.execute("SELECT id FROM live")}
    if actual_live != live:
        raise ValueError("live-ID ledger mismatch")
    evidence = []
    for query in queries:
        with db.transaction():
            configure(db, exact=True)
            exact_plan = db.execute("EXPLAIN (FORMAT JSON) " + KNOWN_QUERY, (query,)).fetchone()[0]
            exact = db.execute(KNOWN_QUERY, (query,)).fetchone()[0]
        with db.transaction():
            configure(db)
            db.execute("SET LOCAL enable_sort=off")
            db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(FULL),))
            plan = db.execute("EXPLAIN (FORMAT JSON) " + KNOWN_QUERY, (query,)).fetchone()[0]
            ids = db.execute(KNOWN_QUERY, (query,)).fetchone()[0]
        if scan_names(exact_plan) != {("Seq Scan", None)} or scan_names(plan) != {("Index Scan", INDEX)} or ids != exact:
            raise ValueError("exhaustive DLI failed the exact query gate")
        evidence.append({"query":query,"ids":ids,"plan":plan,"exact_ids":exact,"exact_plan":exact_plan})
    return {"count":len(live), "live_sha256":id_digest(live), "queries":evidence,
            "census":db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0]}


def observe(db, path, process, complete):
    db.execute("SET lock_timeout='100ms'")
    with path.open("x") as out:
        while not complete.is_set():
            if process.poll() is not None:
                raise RuntimeError("maintenance worker exited during load")
            stamp = time.monotonic()
            try:
                state = db.execute(STATUS).fetchone()[0]
            except psycopg.errors.LockNotAvailable:
                state = None
            write(out, {"sample":stamp,"state":state})
            complete.wait(.2)


def run_mode(corpus, queries, live_start, writes, inserts, deletes, period, readers, rate, vacuum_interval,
             drain_seconds, mode, path):
    schema = f"load_{mode}"
    path.mkdir()
    def write_rows(db, batch):
        first = live_start + inserts * batch + 1
        with db.transaction():
            copy_rows(db, corpus, np.arange(first, first+inserts, dtype="<u4"))
            begin = deletes * batch + 1
            count = db.execute("DELETE FROM live WHERE id >= %s AND id < %s", (begin, begin+deletes)).rowcount
            if count != deletes:
                raise ValueError("write replay deleted unexpected IDs")
        return {"batch":batch,"inserted":inserts,"deleted":count}

    def query_rows(db, query_id):
        ids = db.execute(QUERY, (queries[query_id],)).fetchone()[0]
        if len(ids) != 30 or len(set(ids)) != 30:
            raise ValueError("mixed search returned invalid IDs")
        return {"query_id":query_id}

    def vacuum(db, _):
        db.execute("VACUUM (INDEX_CLEANUP ON) live")
        return {}

    def reader(number, start):
        with connect(schema) as db:
            db.execute("SET enable_seqscan=off")
            db.execute("SET dli.temporal_budget=50000")
            plan = db.execute("EXPLAIN (FORMAT JSON) " + QUERY, (queries[0],)).fetchone()[0]
            if scan_names(plan) != {("Index Scan", INDEX)}:
                raise ValueError("mixed reads used the wrong plan")
            jobs = ((i/rate, (i+number) % len(queries)) for i in range(int(writes * period * rate)))
            schedule(db, path / f"reader-{number}.jsonl", start, jobs, query_rows)

    def writer(start):
        with connect(schema) as db:
            schedule(db, path / "writes.jsonl", start, ((i*period,i) for i in range(writes)), write_rows)

    def vacuumer(start):
        with connect(schema) as db:
            jobs = ((i*vacuum_interval,None) for i in range(1, int(writes*period/vacuum_interval)+1))
            schedule(db, path / "vacuum.jsonl", start, jobs, vacuum)

    def monitor(process, complete):
        with connect(schema) as db:
            observe(db, path / "backlog.jsonl", process, complete)

    with psycopg.connect(autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
    with connect(schema) as db:
        for ddl in SETUP:
            db.execute(ddl)
        copy_rows(db, corpus, np.arange(1,live_start+1,dtype="<u4"))
        with worker(schema, mode, path, "load") as (process, log):
            initial = drain(db, process, log, drain_seconds)
            wal = db.execute("SELECT pg_current_wal_insert_lsn()").fetchone()[0]
            start = time.monotonic() + 1
            finished = Event()
            with ThreadPoolExecutor(readers + 3) as pool:
                sampler = pool.submit(monitor, process, finished)
                jobs = [pool.submit(reader, i, start) for i in range(readers)]
                jobs += [pool.submit(writer, start), pool.submit(vacuumer, start)]
                try:
                    for job in jobs:
                        job.result()
                    load_requests_finished = time.monotonic()
                    last = drain(db, process, log, drain_seconds)
                    load_drained = time.monotonic()
                finally:
                    finished.set()
                sampler.result()
            index_bytes, wal_bytes = db.execute(
                "SELECT pg_relation_size('temporal_idx'),pg_wal_lsn_diff(pg_current_wal_insert_lsn(),%s)", (wal,)
            ).fetchone()
        end_id = live_start + inserts * writes
        copy_rows(db, corpus, np.arange(end_id+1,end_id+5001,dtype="<u4"))
        restart_ready_at = time.monotonic()
        backlog = db.execute(STATUS).fetchone()[0]
        if not backlog["ready"] or backlog["generation"] != last["generation"]:
            raise ValueError("restart fixture did not establish a committed backlog")
        with worker(schema, mode, path, "restart") as (process, log):
            resumed = drain(db, process, log, drain_seconds)
            restart_observed_at = time.monotonic()
        if resumed["generation"] <= backlog["generation"]:
            raise ValueError("restarted worker failed to publish")
        live = set(range(deletes*writes+1,end_id+5001))
        result = audit(db, queries[:3], live)
        result.update(initial=initial, after_load=last, ready_before_restart=backlog, after_restart=resumed,
                      load_index_bytes=index_bytes, load_wal_bytes=int(wal_bytes),
                      drain_seconds=load_drained-load_requests_finished,
                      restart_ready_to_observed_s=restart_observed_at-restart_ready_at)
        (path / "quiescence.json").write_text(json.dumps(result, indent=2) + "\n")
        # The outer launcher restarts the disposable postmaster and reruns the
        # entire audit after this committed write.
        copy_rows(db, corpus, np.array([end_id+5001], dtype="<u4"))
        (path / "recovery-target.json").write_text(json.dumps({
            "first":deletes*writes+1, "last":end_id+5001, "queries":queries[:3],
        }) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--fixture",action="store_true")
    parser.add_argument("--recover",action="store_true")
    parser.add_argument("--order",choices=("locked-first","unlocked-first"),default="locked-first")
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST","")).is_absolute():
        parser.error("a private PostgreSQL Unix socket is required")
    modes = ("locked","unlocked") if args.order == "locked-first" else ("unlocked","locked")
    if args.recover:
        for mode in modes:
            path = args.out / mode
            target = json.loads((path/"recovery-target.json").read_text())
            with connect(f"load_{mode}") as db:
                result = audit(db,target["queries"],set(range(target["first"],target["last"]+1)))
            (path/"recovered.json").write_text(json.dumps(result,indent=2) + "\n")
        return
    args.out.mkdir()
    start = 2_100_000
    corpus = np.memmap(args.corpus,dtype="<f2",mode="r").reshape(-1,DIM)[start:start+500_000]
    if corpus.shape != (500_000,DIM):
        raise ValueError("independent engineering source slice is missing")
    queries = [literal(q) for q in corpus[-128:]]
    (args.out / "input.json").write_text(json.dumps({
        "slice_sha256": hashlib.sha256(corpus).hexdigest(), "query_source_ids":list(range(2_599_873,2_600_001)),
        "fixture":args.fixture, "order":modes,
    }) + "\n")
    with psycopg.connect(autocommit=True) as db:
        for ddl in ("CREATE EXTENSION vector","CREATE EXTENSION lmi","CREATE EXTENSION dli"):
            db.execute(ddl)
    load = (5000,12,500,10,.5,2,5,2,120) if args.fixture else (150_000,300,1000,100,1,4,20,30,300)
    for mode in modes:
        run_mode(corpus,queries,*load,mode,args.out/mode)


if __name__=="__main__":
    main()
