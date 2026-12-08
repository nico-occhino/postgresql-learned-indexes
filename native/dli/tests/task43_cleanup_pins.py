"""Task 4.3 delete cleanup under a held heap-buffer pin (port of R3's `dli_best_cleanup.py`, 8 December 2026).

    python -m native.dli.tests.task43_cleanup_pins WORK_DIR      (server on PGHOST; WORK_DIR/pin.so built)

A second session pins heap page 0 while the runner's ordinary VACUUM runs, so VACUUM cannot prune it and the
postings of deleted rows on that page survive: the condition behind the eight F-PG W2 gate failures. The pin is then
released and the runner's cleanup must reconcile with one recorded retry while every gate stays unchanged.
  1. DLI (E1 / DLI-best): `reconcile_dli` sees the surplus, retries once, and postings equal live rows; with the pin
     still held, the retry cannot help and the count stays above live (the gate would stop the job).
  2. CLI: the real `CliShard.advance` path. Without the fix (cleanup disabled) the batch fails with the cluster's
     error ("unexpected protected or unmatched posting in the clean smoke"); with it, the batch passes its gates.
"""
from concurrent.futures import ThreadPoolExecutor
import struct
import sys
import time
from pathlib import Path

import numpy as np
import psycopg
from psycopg import sql

from native.dli.experiments import task43_cleanup as C


def pin_ready(db, holder, task):
    for _ in range(250):
        row = db.execute("SELECT wait_event_type FROM pg_stat_activity WHERE pid=%s",
                         (holder.info.backend_pid,)).fetchone()
        if row and row[0] == "Extension":
            return
        if task.done():
            task.result()
        time.sleep(.02)
    raise AssertionError("heap pin did not become ready")


def release(db, holder, task):
    db.execute("SELECT pg_cancel_backend(%s)", (holder.info.backend_pid,))
    try:
        task.result(timeout=5)
    except psycopg.errors.QueryCanceled:
        pass


def install(db, work):
    for ext in ("vector", "lmi", "dli", "cli"):
        db.execute(sql.SQL("CREATE EXTENSION IF NOT EXISTS {}").format(sql.Identifier(ext)))
    db.execute(sql.SQL("CREATE OR REPLACE FUNCTION hold_heap_audit_pins(regclass,bigint[]) RETURNS void AS {}, "
                       "'hold_heap_audit_pins' LANGUAGE C STRICT").format(sql.Literal(str(work / "pin.so"))))


def dli_case(work):
    with psycopg.connect(autocommit=True) as db, psycopg.connect(autocommit=True) as holder, \
            ThreadPoolExecutor(max_workers=1) as pool:
        install(db, work)
        db.execute("CREATE SCHEMA d; SET search_path=d,public")
        db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(3) NOT NULL)")
        db.execute("CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) "
                   "WITH (temporal=true, recycle_postings=true, track_live=true)")
        db.execute("INSERT INTO live SELECT i, ARRAY[1.0, i/5000.0, (i%97)/100.0]::float8[]::halfvec "
                   "FROM generate_series(1,5000) i")
        model = struct.pack("<4s3I24f", b"LMI1", 3, 1, 10, *([0] * 24))
        assert db.execute("SELECT dli_research.compact_temporal('temporal_idx', %s)", (model,)).fetchone()[0]["published"]
        removed = [r[0] for r in db.execute("SELECT id FROM live WHERE ctid < '(1,0)'::tid ORDER BY id LIMIT 5")]
        db.execute("DELETE FROM live WHERE id=ANY(%s)", (removed,))
        db.execute("SET search_path=d,public")
        task = pool.submit(holder.execute, "SELECT hold_heap_audit_pins('d.live', ARRAY[0]::bigint[])")
        try:
            pin_ready(db, holder, task)
            db.execute("VACUUM (INDEX_CLEANUP ON) live")
            assert C.dli_posting_count(db) == 5000, "the pin should keep the five postings"
            held = C.reconcile_dli(db, 4995)
            assert held["vacuum_retries"] == 1 and held["postings_after_cleanup"] == 5000
        finally:
            release(db, holder, task)
        fixed = C.reconcile_dli(db, 4995)
        assert fixed["vacuum_retries"] == 1 and fixed["postings_after_first_vacuum"] == 5000
        assert fixed["postings_after_cleanup"] == 4995 and fixed["vacuum_reports"]
        print("PASS DLI: pinned VACUUM kept 5 postings; with the pin held the retry cannot help (gate would stop); "
              "after release one recorded retry reconciles 5000 -> 4995")


class View:
    """Minimal ShardView stand-in: planned batches with live membership."""

    def __init__(self, batches):
        self.batches, self.i, self.live = batches, 0, set()

    def advance(self):
        b = self.batches[self.i]
        self.i += 1
        self.live |= set(b["insert_ids"])
        self.live -= set(b["delete_ids"])
        return {**b, "live_sha256_u32le": "-"}


class PinDuringVacuum:
    """Connection proxy: pins heap page 0 while the next ordinary CLI VACUUM runs, then releases it."""

    def __init__(self, db, holder, pool):
        self.db, self.holder, self.pool, self.armed = db, holder, pool, False

    def __getattr__(self, name):
        return getattr(self.db, name)

    def execute(self, statement, *args, **kwargs):
        if self.armed and isinstance(statement, str) and statement.startswith("VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) live"):
            self.armed = False
            task = self.pool.submit(self.holder.execute, "SELECT hold_heap_audit_pins('c.live', ARRAY[0]::bigint[])")
            pin_ready(self.db, self.holder, task)
            try:
                return self.db.execute(statement, *args, **kwargs)
            finally:
                release(self.db, self.holder, task)
        return self.db.execute(statement, *args, **kwargs)


_CONFIGURED = False


def cli_case(work, fixed):
    from native.cli.trainer import Settings, configure_runtime
    from native.dli.experiments import task43_dpg
    global _CONFIGURED
    if not _CONFIGURED:  # torch threads can be set once per process
        configure_runtime(1)
        _CONFIGURED = True
    rng = np.random.default_rng(20261208)
    n = 3000
    vectors = np.zeros((n, 768), dtype="<f2")
    vectors[:, :32] = rng.normal(size=(n, 32)).astype("<f2")
    payload = np.zeros(n, dtype=np.int32)
    with psycopg.connect(autocommit=True) as db, psycopg.connect(autocommit=True) as holder, \
            ThreadPoolExecutor(max_workers=1) as pool:
        install(db, work)
        db.execute("DROP SCHEMA IF EXISTS c CASCADE")
        db.execute("CREATE SCHEMA c; SET search_path=c,public")
        db.execute("CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(768) NOT NULL,payload_r int NOT NULL,"
                   "payload_rc int NOT NULL)")
        batches = [{"batch": 0, "insert_ids": list(range(1, 2501)), "delete_ids": []},
                   {"batch": 1, "insert_ids": list(range(2501, 3001)), "delete_ids": [1, 2, 3, 1500, 2400]}]
        proxy = PinDuringVacuum(db, holder, pool)
        shard = task43_dpg.CliShard(View(batches), proxy, vectors, payload, payload, "cli", Settings())
        shard.advance()
        proxy.armed = True
        if fixed:
            ledger = shard.advance()
            c = ledger["cleanup"]
            assert c["surplus_after_first_vacuum"] > 0 and c["vacuum_retries"] == 1 and c["surplus_after_cleanup"] == 0
            print(f"PASS CLI (fixed): pinned VACUUM left {c['surplus_after_first_vacuum']} unmatched postings; one "
                  "recorded retry cleared them and every CLI gate passed")
        else:
            import native.dli.experiments.task43_cleanup as cleanup
            saved = cleanup.reconcile_cli
            cleanup.reconcile_cli = lambda *a, **k: None  # the runner as on the cluster (no retry)
            try:
                shard.advance()
            except AssertionError as exc:
                assert "unexpected protected or unmatched posting" in str(exc), exc
                print("PASS CLI (unfixed): the same pinned VACUUM reproduces the cluster error: " + str(exc))
            else:
                raise AssertionError("the unfixed path should have failed its gate")
            finally:
                cleanup.reconcile_cli = saved


if __name__ == "__main__":
    work = Path(sys.argv[1])
    dli_case(work)
    cli_case(work, fixed=False)
    cli_case(work, fixed=True)
