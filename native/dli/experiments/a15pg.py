"""A15-PG crash-injection driver (frozen protocol of 11 December 2026: architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md).

    python -m native.dli.experiments.a15pg prepare --config CONFIG.json --output OUT
    python -m native.dli.experiments.a15pg trials  --config CONFIG.json --output OUT --kill-points P[,P...]

The caller provides the sealed runtime (`--bin`, in the config), an initialised and stopped data directory, and the
trainer environment (this module imports the Task 4.3 controllers). One arm per config.

prepare: start the server, create the extensions and the arm's schema exactly as the F-PG single-server driver does,
replay the plan's batches 0 .. base_batch through the real Task 4.3 controller (TemporalBatch for E1 / DLI-best,
CliShard for CLI / C-CLI, BatchApply for the HNSW control), record the controller state, stop the server and keep a
cold copy of the data directory (the trial base).

trials: for each kill point and each of its 8 trials (seed = config seed, kill point, trial): restore the base copy,
start the server, restore the controller at base_batch, run batch base_batch + 1 through the real controller while a
watcher kills at the drawn point, recover, check, complete the interrupted batch, apply batch base_batch + 2 (with its
publications), check again. Any failed trial stops the arm (exit 1) with its trial record.

Kill points (frozen): insert (during a COPY group), delete (during the DELETE), vacuum (during VACUUM, the cleanup
reconcile or DLI-best's vacuum publication), publication (DLI: after the training export, after training, or inside
the native `compact_temporal` call; CLI: inside `maintenance_publish`), checkpoint (during a CHECKPOINT issued while the
batch runs). Kill modes: SIGKILL of the working backend (the postmaster resets every backend and replays WAL; for the
checkpoint point, SIGKILL of the checkpointer) or an immediate stop and restart; 4 trials of each per kill point.

Checks after the crash and again after maintenance: the server accepts connections; the arm's census completes; the
live set read through the index at the exhaustive knob equals the heap's (count, distinct count, id sum); for the
query panel the index's 30 best distances equal a brute-force computation over the heap's live ids (|Δ| <= 1e-4).
HNSW is not exhaustive: its control check is that every returned id is a live heap row; recall is recorded.
"""
import argparse
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import psycopg

from native.dli.experiments.task43_plan_io import CheckedPlan
from native.dli.experiments.task43_plan_replay import PlanReplay
from native.dli.experiments.temporal_quality import literal

ARMS = ("e1", "dli_best", "cli", "ccli", "hnsw")   # arm index for the frozen seeds 20261215 + index
INDEX = {"e1": "temporal_idx", "dli_best": "temporal_idx", "cli": "cli_idx", "ccli": "cli_idx", "hnsw": "control_idx"}
KILL_POINTS = ("insert", "delete", "vacuum", "publication", "checkpoint")
PATTERN = {"insert": r"^\s*COPY ", "delete": r"^\s*DELETE FROM live", "vacuum": r"VACUUM|vacuum_temporal",
           "native_call": r"compact_temporal", "cli_publish": r"maintenance_publish", "checkpoint": r"^\s*CHECKPOINT"}
MAX_DELAY = {"insert": 1.0, "delete": 0.02, "vacuum": 0.05, "native_call": 0.3, "cli_publish": 0.02, "checkpoint": 0.01}
TRIALS = int(os.environ.get("A15_TRIALS_REHEARSAL", 8))  # 8 in every job (frozen); lower only in local rehearsals
K = 30
EXHAUSTIVE = {"e1": ("dli.temporal_budget", "2147483647"), "dli_best": ("dli.temporal_budget", "2147483647"),
              "cli": ("cli.search_budget", "2147483647"), "ccli": ("cli.search_budget", "2147483647")}


class Server:
    def __init__(self, c):
        self.bin, self.data, self.socket, self.log = c["bin"], c["data"], c["socket"], c["server_log"]
        self.port = str(c.get("port", 5432))
        self.extra = c.get("server_options", "")

    def ctl(self, *args):
        return subprocess.run([f"{self.bin}/pg_ctl", "-D", self.data, *args], capture_output=True, text=True)

    def start(self):
        opts = f"-h '' -k {self.socket} -p {self.port} -c autovacuum=off {self.extra}".strip()
        r = self.ctl("-l", self.log, "-o", opts, "-w", "start")
        if r.returncode:
            raise RuntimeError("server start failed: " + r.stderr[-500:])

    def stop(self, mode="fast"):
        if Path(self.data, "postmaster.pid").exists():
            self.ctl("-m", mode, "-w", "stop")

    def conninfo(self, db="postgres"):
        return dict(host=self.socket, port=self.port, dbname=db)

    def ready(self, timeout=300):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with psycopg.connect(**self.conninfo(), autocommit=True, connect_timeout=5) as c:
                    if c.execute("SELECT NOT pg_is_in_recovery()").fetchone()[0]:
                        return True
            except psycopg.OperationalError:
                pass
            time.sleep(0.2)
        return False


def connect(server, schema):
    db = psycopg.connect(**server.conninfo(), autocommit=True, prepare_threshold=None)
    db.execute("SET search_path=" + schema + ",public")
    db.execute("SET jit=off")
    db.execute("SET max_parallel_workers_per_gather=0")
    return db


def controller(arm, replay, db, vectors, r, rc, state, compact_fn=None):
    """The Task 4.3 controller for one arm, positioned after `replay` (restored from `state` when given)."""
    if arm in ("e1", "dli_best"):
        from native.dli.experiments.run_native300k import compact
        from native.dli.experiments.task43_temporal_batch import TemporalBatch
        db.execute("SET dli.temporal_consolidate=" + ("on" if arm == "dli_best" else "off"))
        ctl = TemporalBatch(replay, db, vectors, r, rc, arm, threads=4, compact_fn=compact_fn or compact)
        if state:
            ctl.iteration, ctl.trained_publications = state["iteration"], state["trained_publications"]
        return ctl
    if arm in ("cli", "ccli"):
        from native.cli.trainer import Settings
        from native.dli.experiments.task43_dpg import CliShard, ShardView
        view = ShardView(0, 1)
        view.live = set(replay.live)
        cli = CliShard(view, db, vectors, r, rc, arm, Settings())
        cli.built = bool(state and state["built"])

        class Single:  # the F-PG CliSingle shape around a restored shard
            def __init__(self):
                self.cli, self.view = cli, view

            def advance(self, override=None):
                self.view.feed(replay.advance())
                if override is not None:
                    self.view.advance()
                    self.view.pending = override
                return self.cli.advance()
        return Single()
    from native.dli.experiments.task43_batch_apply import BatchApply
    ctl = BatchApply(replay, [db], vectors, r, rc, arm)

    class WithVacuum:  # dated note of 12 December 2026: the batch's VACUUM, as the DLI arms' controller runs it
        def advance(self, *a, **k):
            ledger = ctl.advance(*a, **k)
            db.execute("VACUUM (INDEX_CLEANUP ON) live")
            return ledger
    return WithVacuum()


def checked_plan(c):
    return CheckedPlan(Path(c["plan"]), c["plan_sha256"])


def corpus(c, rows):
    return np.memmap(c["corpus"], dtype="<f2", mode="r").reshape(-1, 768)[:rows]


def replay_to(checked, batch):
    """A PlanReplay advanced through batches 0 .. batch (Python only; validates the ledger)."""
    replay = PlanReplay(checked, 1)
    for _ in range(batch + 1):
        replay.advance()
    return replay


def prepare(c, out):
    arm, base = c["arm"], c["base_batch"]
    server = Server(c)
    server.start()
    with psycopg.connect(**server.conninfo(), autocommit=True) as admin:
        for ext in ("vector", "lmi", "dli", "cli"):
            admin.execute("CREATE EXTENSION " + ext)
    checked = checked_plan(c)
    vectors = corpus(c, checked.plan["rows"])
    r, rc = checked.payload("r"), checked.payload("rc")
    schema = "a15_" + arm
    db = connect(server, "public")
    db.execute("CREATE SCHEMA " + schema)
    db.execute("SET search_path=" + schema + ",public")
    db.execute("CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(768) NOT NULL,payload_r int NOT NULL,"
               "payload_rc int NOT NULL)")
    if arm in ("e1", "dli_best"):
        flags = ",track_live=true" if arm == "dli_best" else ""
        db.execute("CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) "
                   "WITH (temporal=true,recycle_postings=true" + flags + ")")
    replay = PlanReplay(checked, 1)
    ctl = controller(arm, replay, db, vectors, r, rc, None)
    ledgers = []
    for batch in range(base + 1):
        started = time.perf_counter()
        db.execute("SET dli.temporal_allocation=mdn_code")
        ledger = ctl.advance()
        if batch == 0 and arm == "hnsw":
            db.execute("CREATE INDEX control_idx ON live USING hnsw(embedding halfvec_cosine_ops)")
        db.execute("ANALYZE live")
        ledgers.append({"batch": batch, "seconds": round(time.perf_counter() - started, 1),
                        "live_count": ledger.get("live_count")})
        print(f"prepare {arm} batch {batch} {ledgers[-1]['seconds']} s", flush=True)
    state = {"arm": arm, "base_batch": base, "schema": schema,
             "iteration": getattr(ctl, "iteration", 0), "trained_publications": getattr(ctl, "trained_publications", 0),
             "built": bool(getattr(getattr(ctl, "cli", None), "built", False)), "ledgers": ledgers}
    db.close()
    server.stop("fast")
    shutil.copytree(c["data"], c["base_copy"], symlinks=True)
    (out / "state.json").write_text(json.dumps(state, indent=1) + "\n")
    print("prepared", json.dumps({k: state[k] for k in ("arm", "base_batch", "iteration", "built")}), flush=True)


def restore(c):
    shutil.rmtree(c["data"])
    shutil.copytree(c["base_copy"], c["data"], symlinks=True)


XID_SQL = ("SELECT a.backend_xid::text, pg_current_wal_insert_lsn()::text, "
           "(pg_snapshot_xmax(pg_current_snapshot())::text::bigint >> 32) FROM pg_stat_activity a WHERE a.pid=%s")


def full_xid(xid, epoch):
    return None if xid is None else (int(epoch) << 32) | int(xid)


class Killer:
    """Kills at the drawn point: a watcher thread for statement-timed points, a hook for DLI publication phases."""

    def __init__(self, server, target_pid, point, sub, mode, delay):
        self.server, self.pid, self.point, self.sub, self.mode, self.delay = server, target_pid, point, sub, mode, delay
        self.done = threading.Event()
        self.fired = None          # description of what was killed
        self.occurrences = 0       # occurrences of the point that ended before the drawn delay
        self.checkpoints = 0       # CHECKPOINTs issued during the batch (checkpoint point)
        self.evidence = {}         # xid and WAL positions at detection and at the kill
        self.mid_statement = False
        self.stop_watch = threading.Event()

    def kill(self, pid=None):
        if self.done.is_set():
            return
        if self.mode == "sigkill":
            os.kill(pid or self.pid, signal.SIGKILL)
        else:
            self.server.stop("immediate")
        self.done.set()

    def hook(self, phase):
        if self.sub == phase and not self.done.is_set():
            self.fired = "hook " + phase
            self.mid_statement = True   # between two statements of the publication transaction
            with psycopg.connect(**self.server.conninfo(), autocommit=True) as mon:
                xid, lsn, epoch = mon.execute(XID_SQL, (self.pid,)).fetchone()
            self.evidence.update(xid=full_xid(xid, epoch), lsn_detect=lsn, lsn_kill=lsn)
            self.kill()

    def watch(self):
        pattern = re.compile(PATTERN[self.sub], re.I)
        try:
            with psycopg.connect(**self.server.conninfo(), autocommit=True) as mon:
                issuer = None
                while not self.stop_watch.is_set() and not self.done.is_set():
                    if self.point == "checkpoint" and (issuer is None or not issuer.is_alive()):
                        # Keep a CHECKPOINT running while the batch is active (a fresh one whenever the previous
                        # completes), so the kill can land inside one even where a checkpoint is short.
                        active = mon.execute("SELECT state='active' FROM pg_stat_activity WHERE pid=%s",
                                             (self.pid,)).fetchone()
                        if active and active[0]:
                            issuer = threading.Thread(target=self._checkpoint, daemon=True)
                            issuer.start()
                            self.checkpoints += 1
                    if self.point == "checkpoint":
                        row = mon.execute("SELECT pid FROM pg_stat_activity WHERE state='active' AND query ~* %s "
                                          "AND pid<>pg_backend_pid()", (PATTERN["checkpoint"],)).fetchone()
                    else:
                        row = mon.execute("SELECT pid FROM pg_stat_activity WHERE pid=%s AND state='active' AND "
                                          "query ~* %s", (self.pid, pattern.pattern)).fetchone()
                    if row:
                        detect = mon.execute(XID_SQL, (row[0],)).fetchone()
                        time.sleep(self.delay)
                        still = mon.execute("SELECT count(*) FROM pg_stat_activity WHERE pid=%s AND state='active' "
                                            "AND query ~* %s", (row[0], pattern.pattern if self.point != "checkpoint"
                                                                else PATTERN["checkpoint"])).fetchone()[0]
                        if not still:
                            # The statement ended before the drawn delay: wait for its next occurrence (a later
                            # COPY group, publication, ...) with a smaller delay; never kill outside the point.
                            self.occurrences += 1
                            self.delay = round(self.delay / 2, 4)
                            continue
                        self.mid_statement = True
                        at_kill = mon.execute(XID_SQL, (row[0],)).fetchone()
                        self.evidence.update(xid=full_xid(at_kill[0] or detect[0], at_kill[2]),
                                             lsn_detect=detect[1], lsn_kill=at_kill[1])
                        target = self.pid
                        if self.point == "checkpoint" and self.mode == "sigkill":
                            target = mon.execute("SELECT pid FROM pg_stat_activity WHERE backend_type="
                                                 "'checkpointer'").fetchone()[0]
                        self.fired = f"{self.sub} after {self.delay:.3f} s"
                        self.kill(target)
                        return
                    time.sleep(0.005)
        except psycopg.Error:
            pass  # the server went away (the controller failed or another kill): nothing left to watch

    def _checkpoint(self):
        try:
            with psycopg.connect(**self.server.conninfo(), autocommit=True) as c:
                c.execute("CHECKPOINT")
        except psycopg.Error:
            pass


def evidence(server, killer, log_offset):
    """Proof that the kill landed inside the point: the working transaction aborted (pg_xact_status after recovery),
    WAL written between detection and kill, or (checkpoint) a checkpoint started but never completed before the crash."""
    ev = dict(killer.evidence)
    if not killer.done.is_set():
        return ev
    try:
        with psycopg.connect(**server.conninfo(), autocommit=True) as db:
            if ev.get("xid") is not None:
                try:
                    ev["xid_status"] = db.execute("SELECT pg_xact_status(%s::text::xid8)",
                                                  (str(ev["xid"]),)).fetchone()[0]
                except psycopg.errors.InvalidParameterValue as e:
                    if "in the future" not in str(e):
                        raise
                    # The transaction had its xid and was writing WAL, but none of that WAL was durable before the
                    # crash: after recovery the xid was never issued, so the transaction cannot have committed.
                    ev["xid_status"] = "absent after recovery (never durable)"
            if ev.get("lsn_detect") and ev.get("lsn_kill"):
                ev["wal_bytes_in_statement"] = int(db.execute("SELECT pg_wal_lsn_diff(%s::pg_lsn, %s::pg_lsn)",
                                                              (ev["lsn_kill"], ev["lsn_detect"])).fetchone()[0])
    except psycopg.Error as e:
        ev["evidence_error"] = str(e)[:200]
    if killer.point == "checkpoint":
        text = Path(server.log).read_text(errors="replace")[log_offset:]
        crash = re.search(r"terminated by signal 9|received immediate shutdown request", text)
        before = text[:crash.start()] if crash else text
        ev["checkpoints_started"] = before.count("checkpoint starting")
        ev["checkpoints_completed"] = before.count("checkpoint complete")
    return ev


def classify(record):
    """mid-statement proven / kill after completion / killed, not proven / not reached."""
    if not record["killed"]:
        return "not reached"
    ev = record["evidence"]
    if record["kill_point"] == "checkpoint":
        return ("mid-statement proven" if ev.get("checkpoints_started", 0) > ev.get("checkpoints_completed", 0)
                else "killed, not proven")
    status = ev.get("xid_status")
    if status == "committed":
        return "kill after completion"
    if status == "aborted" or status == "absent after recovery (never durable)" or \
            "is in the future" in str(ev.get("evidence_error", "")):
        return "mid-statement proven"
    if record["mid_statement"] and ev.get("wal_bytes_in_statement", 0) > 0:
        return "mid-statement proven"       # no xid (VACUUM): WAL written inside the active statement
    return "killed, not proven"


def heap_ids(db):
    return np.array([r[0] for r in db.execute("SELECT id FROM live ORDER BY id")], dtype=np.int64)


def census(arm, db):
    if arm in ("e1", "dli_best"):
        page = db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0]
        return {"unclassified_unreachable_pages": page.get("unclassified_unreachable_pages"),
                "generation": page.get("generation")}
    if arm in ("cli", "ccli"):
        from psycopg import sql
        from native.cli.tests.smoke import read_census
        visible, _, current = read_census(db, sql.Identifier("live"), "cli_idx")
        return {"generation": current["generation"], "census_rows": int(len(visible))}
    return {}


def checks(arm, db, vectors, queries, strict_census=True):
    """strict_census=False right after the crash: aborted-insert postings stay in the index until VACUUM (invisible
    to queries), so a census that requires a clean index may refuse; the refusal is recorded, the live-set and
    exhaustive checks decide. After maintenance (which vacuums) the census must complete."""
    try:
        out = {"census": census(arm, db)}
    except (AssertionError, psycopg.Error) as e:
        if strict_census:
            raise
        out = {"census": None, "census_refused": type(e).__name__ + ": " + str(e)[:200]}
    ids = heap_ids(db)
    out["heap_rows"] = int(len(ids))
    q0 = literal(queries[0])
    if arm in EXHAUSTIVE:
        guc, value = EXHAUSTIVE[arm]
        with db.transaction():
            for stmt in ("SET LOCAL enable_seqscan=off", "SET LOCAL enable_bitmapscan=off",
                         "SET LOCAL enable_indexonlyscan=off", f"SET LOCAL {guc}={value}"):
                db.execute(stmt)
            plan = json.dumps(db.execute("EXPLAIN (FORMAT JSON) SELECT id FROM live ORDER BY embedding <=> "
                                         "%s::halfvec", (q0,)).fetchone()[0])
            got = db.execute("SELECT count(*), count(DISTINCT id), coalesce(sum(id::bigint),0) FROM "
                             "(SELECT id FROM live ORDER BY embedding <=> %s::halfvec) s", (q0,)).fetchone()
            out["index_plan"] = INDEX[arm] in plan
            out["live_set_equal"] = tuple(got) == (len(ids), len(ids), int(ids.sum()))
            x = vectors[ids - 1].astype(np.float32)
            x /= np.linalg.norm(x, axis=1, keepdims=True)
            bad = 0
            for start in range(0, len(queries), 100):
                qs = queries[start:start + 100].astype(np.float32)
                qs /= np.linalg.norm(qs, axis=1, keepdims=True)
                dist = 1.0 - qs @ x.T
                truth = np.sort(np.partition(dist, K, axis=1)[:, :K], axis=1)
                for qi, q in enumerate(queries[start:start + 100]):
                    lit = literal(q)
                    d = [row[0] for row in db.execute("SELECT embedding <=> %s::halfvec AS d FROM live ORDER BY d "
                                                      "LIMIT %s", (lit, K))]
                    bad += not (len(d) == K and np.max(np.abs(np.array(d) - truth[qi])) <= 1e-4)
            out["exhaustive_equal"] = f"{len(queries) - bad}/{len(queries)}"
        out["pass"] = out["index_plan"] and out["live_set_equal"] and bad == 0
        return out
    # HNSW control: no phantom ids; recall recorded (descriptive)
    live = set(ids.tolist())
    phantom, hits = 0, 0
    x = vectors[ids - 1].astype(np.float32)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    qs = queries.astype(np.float32)
    qs /= np.linalg.norm(qs, axis=1, keepdims=True)
    tops = []
    for start in range(0, len(qs), 100):  # one matrix product per 100 queries
        dist = 1.0 - qs[start:start + 100] @ x.T
        tops += [set(ids[row].tolist()) for row in np.argpartition(dist, K, axis=1)[:, :K]]
    with db.transaction():
        db.execute("SET LOCAL enable_seqscan=off")
        db.execute("SET LOCAL hnsw.ef_search=1000")
        for q, top in zip(queries, tops):
            got = [row[0] for row in db.execute("SELECT id FROM live ORDER BY embedding <=> %s::halfvec LIMIT %s",
                                                (literal(q), K))]
            phantom += sum(g not in live for g in got)
            hits += len(top.intersection(got))
    out["phantom_ids"] = phantom
    out["recall_at_30"] = hits / (K * len(queries))
    out["pass"] = phantom == 0
    return out


def complete_batch(arm, db, ctl_factory, checked, base, vectors, r, rc):
    """Finish the interrupted batch base+1 idempotently, then apply batch base+2 normally."""
    plan_batch = replay_to(checked, base + 1)
    after = plan_batch.live
    prior = replay_to(checked, base)
    heap = set(heap_ids(db).tolist())
    first = PlanReplay(checked, 1)
    for _ in range(base + 1):
        first.advance()
    real = first.advance()
    # Complete toward the plan's live set after the batch. A batch may delete rows it inserts itself (the 1M W2 plan
    # deletes about 14,000 of the 45,000 rows each batch inserts): those are absent from the heap whether or not the
    # crash came before them and must not be re-inserted. Insert what the batch leaves live and the heap lacks;
    # delete what the batch deletes and the heap still holds.
    missing = [i for i in real["insert_ids"] if i in after and i not in heap]
    present = [i for i in real["delete_ids"] if i in heap]
    override = dict(real, insert_ids=missing, delete_ids=present)
    # Normal post-crash maintenance: VACUUM removes the postings of aborted inserts before the controller's gates.
    db.execute("VACUUM (INDEX_CLEANUP ON) live")
    if arm in ("cli", "ccli"):
        from native.dli.experiments.task43_cleanup import reconcile_cli
        reconcile_cli(db, "cli_idx")
    if real["delete_ids"] and not [i for i in real["delete_ids"] if i in heap]:
        # The crash may have interrupted the batch's VACUUM after its DELETE committed; normal maintenance redoes the
        # batch's cleanup (VACUUM, the bounded reconcile, DLI-best's vacuum publication) before continuing.
        db.execute("VACUUM (INDEX_CLEANUP ON) live")
        if arm in ("e1", "dli_best"):
            from native.dli.experiments.task43_cleanup import reconcile_dli
            reconcile_dli(db, real["live_count"])
            if arm == "dli_best":
                for _ in range(128):
                    if not db.execute("SELECT dli_research.vacuum_temporal('temporal_idx')").fetchone()[0]["published"]:
                        break
        elif arm in ("cli", "ccli"):
            from native.dli.experiments.task43_cleanup import reconcile_cli
            reconcile_cli(db, "cli_idx")
    if arm in ("e1", "dli_best"):
        status = db.execute("SELECT dli_research.temporal_status('temporal_idx')").fetchone()[0]
        if status["buffer_capacity"] - status["buffer_entries"] <= 0:
            from native.dli.experiments.run_native300k import compact
            from io import StringIO
            compact(db, StringIO(), 10_000, False, 4, export_mode="sample")

    class Stub:  # a replay that returns the completion batch once, then continues with the real plan
        shards = 1

        def __init__(self):
            self.live, self.sent = set(prior.live), False
            self.rest = first

        def advance(self):
            if not self.sent:
                self.sent = True
                self.live = set(after)
                return override
            batch = self.rest.advance()
            self.live = set(self.rest.live)
            return batch
    stub = Stub()
    ctl = ctl_factory(stub)
    if arm in ("cli", "ccli"):
        # CLI: copy and delete here; the shard's maintenance sees the batch's full insert list (visible_insertions)
        from native.dli.experiments.task43_copy import copy_to_live
        with db.transaction():
            if missing:
                copy_to_live(db, missing, vectors, r, rc)
        cli_override = dict(real, insert_ids=[], delete_ids=present, maintain_insert_ids=real["insert_ids"])
        ctl.view.live = set(prior.live)
        ctl.view.feed(real)
        ctl.view.advance()
        ctl.view.pending = cli_override
        ctl.cli.advance()
        ctl.view.feed(stub.rest.advance())
        ledger = ctl.cli.advance()
    else:
        ctl.advance()
        ledger = ctl.advance()
    return {"completed_inserts": len(missing), "completed_deletes": len(present),
            "next_batch": base + 2, "next_live_count": ledger.get("live_count")}


def applicable_trials(counts):
    return sum(n for group in counts.values() for label, n in group.items() if label != "not applicable")


def trials(c, out, points):
    arm, base = c["arm"], c["base_batch"]
    state = json.loads((out / "state.json").read_text())
    checked = checked_plan(c)
    vectors = corpus(c, checked.plan["rows"])
    r, rc = checked.payload("r"), checked.payload("rc")
    queries = np.frombuffer(checked.read(c["queries_file"]), dtype="<f4").reshape(-1, 768)[:c["queries"]]
    server = Server(c)
    seed = c["seed"]
    log = (out / "trials.jsonl").open("a")
    for point in points:
        if arm == "hnsw" and point == "publication":
            # dated note of 12 December 2026: HNSW has no learned model; publication is "not applicable"
            log.write(json.dumps({"arm": arm, "kill_point": point, "classification": "not applicable",
                                  "trial": None, "pass": True}) + "\n")
            log.flush()
            print(f"{arm} publication: not applicable (dated note of 12 December)", flush=True)
            continue
        for trial in range(TRIALS):
            rng = random.Random(f"{seed}:{arm}:{point}:{trial}")
            mode = "sigkill" if trial % 2 == 0 else "immediate"
            if point == "publication":
                sub = (("after_export", "native_call", "after_training")[trial % 3] if arm in ("e1", "dli_best")
                       else "cli_publish")
            else:
                sub = point
            delay = round(rng.uniform(0, MAX_DELAY.get(sub, 0.0)), 3)
            phase = {}
            t_phase = time.time()
            restore(c)
            phase["restore_s"] = round(time.time() - t_phase, 1)
            log_offset = Path(c["server_log"]).stat().st_size if Path(c["server_log"]).exists() else 0
            server.start()
            schema = state["schema"]
            db = connect(server, schema)
            replay = replay_to(checked, base)
            killer = Killer(server, db.info.backend_pid, point, sub, mode, delay)
            from functools import partial
            from native.dli.experiments.run_native300k import compact
            hooked = partial(compact, observe=killer.hook) if sub in ("after_export", "after_training") else None
            ctl = controller(arm, replay, db, vectors, r, rc, state, compact_fn=hooked)
            watcher = None
            if sub not in ("after_export", "after_training"):
                watcher = threading.Thread(target=killer.watch, daemon=True)
                watcher.start()
            started = time.time()
            error = None
            try:
                db.execute("SET dli.temporal_allocation=mdn_code")
                ctl.advance()
            except Exception as e:  # the controller fails once its backend or server is killed
                error = type(e).__name__ + ": " + str(e)[:200]
            killer.stop_watch.set()
            if watcher:
                watcher.join(timeout=10)
            record = {"arm": arm, "seed": seed, "kill_point": point, "sub_point": sub, "trial": trial, "mode": mode,
                      "delay_s": delay, "killed": killer.done.is_set(), "fired": killer.fired,
                      "mid_statement": killer.mid_statement, "missed_occurrences": killer.occurrences, "checkpoints_issued": killer.checkpoints,
                      "batch_interrupted": error is not None, "controller_error": error,
                      "batch_seconds": round(time.time() - started, 1)}
            try:
                db.close()
            except Exception:
                pass
            if mode == "immediate" and killer.done.is_set():
                server.start()
            record["recovered"] = server.ready()
            record["evidence"] = evidence(server, killer, log_offset)
            record["classification"] = classify(record)
            try:
                db = connect(server, schema)
                t_phase = time.time()
                record["after_crash"] = checks(arm, db, vectors, queries, strict_census=False)
                phase["checks_after_crash_s"] = round(time.time() - t_phase, 1)
                t_phase = time.time()
                factory = (lambda rp: controller(arm, rp, db, vectors, r, rc, state))
                record["maintenance"] = complete_batch(arm, db, factory, checked, base, vectors, r, rc)
                phase["completion_and_next_batch_s"] = round(time.time() - t_phase, 1)
                t_phase = time.time()
                record["after_maintenance"] = checks(arm, db, vectors, queries)
                phase["checks_after_maintenance_s"] = round(time.time() - t_phase, 1)
                record["phase_seconds"] = phase
                record["pass"] = bool(record["recovered"] and record["after_crash"]["pass"]
                                      and record["after_maintenance"]["pass"])
                db.close()
            except Exception as e:
                record["error"] = type(e).__name__ + ": " + str(e)[:500]
                record["pass"] = False
            server.stop("fast")
            log.write(json.dumps(record) + "\n")
            log.flush()
            print(f"{arm} {point}/{sub} trial {trial} {mode} {record['classification']} "
                  f"interrupted={record['batch_interrupted']} pass={record['pass']}", flush=True)
            if not record["pass"]:
                print("STOP: failed trial; the arm stops and goes to the author (frozen pass rule)", flush=True)
                sys.exit(1)
    counts = {}
    for line in (out / "trials.jsonl").read_text().splitlines():
        r = json.loads(line)
        counts.setdefault(r["kill_point"], {}).setdefault(r["classification"], 0)
        counts[r["kill_point"]][r["classification"]] += 1
    (out / "classification.json").write_text(json.dumps(counts, indent=1) + "\n")
    print(f"PASS: {arm} {','.join(points)}: {applicable_trials(counts)} trials; by kill point: {json.dumps(counts)}",
          flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("phase", choices=("prepare", "trials"))
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--kill-points", default=",".join(KILL_POINTS))
    a = ap.parse_args()
    c = json.loads(a.config.read_text())
    if c["arm"] not in ARMS:
        raise SystemExit("unknown arm")
    if c["seed"] != 20261215 + ARMS.index(c["arm"]):
        raise SystemExit("seed must be 20261215 + arm index (frozen)")
    a.output.mkdir(parents=True, exist_ok=True)
    if a.phase == "prepare":
        prepare(c, a.output)
    else:
        points = a.kill_points.split(",")
        if not set(points) <= set(KILL_POINTS):
            raise SystemExit("unknown kill point")
        trials(c, a.output, points)


if __name__ == "__main__":
    main()
