"""A16-PG physical replication and restore (frozen protocol of 11 December 2026: A15_PG_A16_PG_PROPOSAL_2026-12-11.md).

    python -m native.dli.experiments.a16pg replica --config CONFIG.json --output OUT
    python -m native.dli.experiments.a16pg pitr    --config CONFIG.json --output OUT

One arm per config (the config of a15pg.py plus "standby_data", "standby_socket", "archive", "knob"); the plan is the
1M W1 primary plan (frozen common setting). Every batch is applied by the real Task 4.3 controller (a15pg.controller).

replica: a primary with wal_level = replica and wal_consistency_checking = 'all' streams, through a physical
replication slot (max_slot_wal_keep_size bounded), to a standby made by pg_basebackup -R before batch 0. After batches
0 .. last_batch: (1) the standby replayed everything with no inconsistent page or PANIC in its log; (2) on the hot
standby, the test panel's 30 ids and distances at the arm's fixed knob equal the primary's; (3) after a clean shutdown
of both, every index page is identical (native/lmi/tests/wal_check_compare.py: free-space hole masked, trailing
never-initialised pages counted). The WAL volume is recorded.

pitr: a primary with WAL archiving; base backup after batch 0. After batch `pitr_batch` (a batch with publications)
the LSN and the test panel's answers at the knob are recorded; replay continues to `last_batch`. The base backup is
then restored with recovery_target_lsn = that LSN and promoted; its answers must equal the recorded ones. Finally, on
the primary, pg_dump / pg_restore into a new database; the learned state after restore (generation, model) and the
answers' overlap with the primary's are recorded (descriptive; the restored index is rebuilt by CREATE INDEX).
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import psycopg

from native.dli.experiments.a15pg import Server, checked_plan, connect, controller, corpus
from native.dli.experiments.task43_plan_replay import PlanReplay
from native.dli.experiments.temporal_quality import literal

KNOB_GUC = {"e1": "dli.temporal_budget", "dli_best": "dli.temporal_budget", "cli": "cli.search_budget",
            "ccli": "cli.search_budget", "hnsw": "hnsw.ef_search"}


def conf(data, lines):
    with open(Path(data) / "postgresql.conf", "a") as f:
        f.write("\n".join(lines) + "\n")


def answers(db, arm, knob, queries):
    """The test panel's 30 ids and distances at the fixed knob (index plan forced)."""
    out = []
    with db.transaction():
        db.execute("SET LOCAL enable_seqscan=off")
        db.execute("SET LOCAL enable_bitmapscan=off")
        db.execute(f"SET LOCAL {KNOB_GUC[arm]}={int(knob)}")
        if arm in ("e1", "dli_best"):
            db.execute("SET LOCAL dli.temporal_allocation=" + ("proportional" if arm == "dli_best" else "mdn_code"))
        for q in queries:
            rows = db.execute("SELECT id, embedding <=> %s::halfvec AS d FROM live ORDER BY d LIMIT 30",
                              (literal(q),)).fetchall()
            out.append([[int(i), round(float(d), 6)] for i, d in rows])
    return out


def replay(c, db, upto, after_batch=None):
    checked = checked_plan(c)
    vectors = corpus(c, checked.plan["rows"])
    r, rc = checked.payload("r"), checked.payload("rc")
    ctl = controller(c["arm"], PlanReplay(checked, 1), db, vectors, r, rc, None)
    for batch in range(upto + 1):
        started = time.perf_counter()
        db.execute("SET dli.temporal_allocation=mdn_code")
        ctl.advance()
        if batch == 0 and c["arm"] == "hnsw":
            db.execute("CREATE INDEX control_idx ON live USING hnsw(embedding halfvec_cosine_ops)")
        db.execute("ANALYZE live")
        print(f"batch {batch} {time.perf_counter() - started:.1f} s", flush=True)
        if after_batch:
            after_batch(batch)
    return checked


def queries_of(c, checked):
    return np.frombuffer(checked.read(c["queries_file"]), dtype="<f4").reshape(-1, 768)[:c["queries"]]


def replica(c, out):
    primary = Server(c)
    conf(c["data"], ["wal_level = replica", "max_wal_senders = 4", "max_slot_wal_keep_size = "
                     + str(c.get("max_slot_wal_keep_mb", 40960)), "wal_consistency_checking = 'all'",
                     "wal_compression = on"])
    primary.start()
    bb = subprocess.run([f"{c['bin']}/pg_basebackup", "-h", c["socket"], "-p", str(c.get("port", 5432)), "-D",
                         c["standby_data"], "-R", "-X", "stream", "-c", "fast", "-C", "-S", "a16_standby"],
                        capture_output=True, text=True)
    if bb.returncode:
        raise RuntimeError("pg_basebackup failed: " + bb.stderr[-500:])
    # The standby connects to the primary by the primary_conninfo pg_basebackup wrote (socket and port).
    standby = Server({**c, "data": c["standby_data"], "socket": c["standby_socket"],
                      "server_log": c["standby_log"], "port": c.get("port", 5432) + 1})
    standby.start()
    db, schema = setup_after_start(primary, c)
    wal0 = db.execute("SELECT pg_current_wal_lsn()::text").fetchone()[0]
    checked = replay(c, db, c["last_batch"])
    wal1 = db.execute("SELECT pg_current_wal_lsn()::text").fetchone()[0]
    queries = queries_of(c, checked)
    got_primary = answers(db, c["arm"], c["knob"], queries)
    db.execute("CHECKPOINT")
    target = db.execute("SELECT pg_current_wal_lsn()::text").fetchone()[0]
    wal_bytes = int(db.execute("SELECT pg_wal_lsn_diff(%s::pg_lsn, %s::pg_lsn)", (wal1, wal0)).fetchone()[0])
    with psycopg.connect(**standby.conninfo(), autocommit=True) as s:
        deadline = time.time() + 3600
        while time.time() < deadline:
            done = s.execute("SELECT pg_last_wal_replay_lsn() >= %s::pg_lsn", (target,)).fetchone()[0]
            if done:
                break
            time.sleep(2)
        sdb = psycopg.connect(**standby.conninfo(), autocommit=True, prepare_threshold=None)
        sdb.execute("SET search_path=" + schema + ",public")
        got_standby = answers(sdb, c["arm"], c["knob"], queries)
        sdb.close()
    equal = sum(a == b for a, b in zip(got_primary, got_standby))
    db.close()
    log = Path(c["standby_log"]).read_text(errors="replace")
    inconsistent = [line for line in log.splitlines() if "inconsistent page" in line or "PANIC" in line]
    pages = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[2] / "lmi/tests/wal_check_compare.py"),
                            "--bin", c["bin"], "--primary-socket", c["socket"], "--standby-socket",
                            c["standby_socket"], "--primary-data", c["data"], "--standby-data", c["standby_data"],
                            "--standby-log", c["standby_log"], "--primary-port", str(c.get("port", 5432)),
                            "--standby-port", str(c.get("port", 5432) + 1)], capture_output=True, text=True)
    record = {"arm": c["arm"], "plan": c["plan"], "last_batch": c["last_batch"], "knob": c["knob"],
              "wal_bytes": wal_bytes, "replay_inconsistencies": len(inconsistent), "inconsistent_examples": inconsistent[:5],
              "answers_equal": f"{equal}/{len(queries)}", "page_compare_rc": pages.returncode,
              "page_compare": (pages.stdout + pages.stderr)[-2000:]}
    record["pass"] = not inconsistent and equal == len(queries) and pages.returncode == 0
    (out / "replica.json").write_text(json.dumps(record, indent=1) + "\n")
    print(("PASS" if record["pass"] else "FAIL") + ": A16-PG replica " + json.dumps(
        {k: record[k] for k in ("arm", "answers_equal", "replay_inconsistencies", "page_compare_rc", "wal_bytes")}))
    sys.exit(0 if record["pass"] else 1)


def setup_after_start(server, c):
    """setup() for a server that is already running."""
    with psycopg.connect(**server.conninfo(), autocommit=True) as admin:
        for ext in ("vector", "lmi", "dli", "cli"):
            admin.execute("CREATE EXTENSION " + ext)
    db = connect(server, "public")
    schema = "a16_" + c["arm"]
    db.execute("CREATE SCHEMA " + schema)
    db.execute("SET search_path=" + schema + ",public")
    db.execute("CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(768) NOT NULL,payload_r int NOT NULL,"
               "payload_rc int NOT NULL)")
    if c["arm"] in ("e1", "dli_best"):
        flags = ",track_live=true" if c["arm"] == "dli_best" else ""
        db.execute("CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) "
                   "WITH (temporal=true,recycle_postings=true" + flags + ")")
    return db, schema


def pitr(c, out):
    archive = Path(c["archive"])
    archive.mkdir(parents=True)
    # wal_compression and a large max_wal_size keep the archive small (fewer checkpoints, compressed full-page images);
    # neither changes what the index writes or what recovery replays.
    conf(c["data"], ["wal_level = replica", "archive_mode = on",
                     f"archive_command = 'test ! -f {archive}/%f && cp %p {archive}/%f'", "max_wal_senders = 4",
                     "wal_compression = on", "max_wal_size = 16GB", "checkpoint_timeout = 30min"])
    primary = Server(c)
    primary.start()
    db, schema = setup_after_start(primary, c)
    state = {}

    def after(batch):
        if batch == 0:
            bb = subprocess.run([f"{c['bin']}/pg_basebackup", "-h", c["socket"], "-p", str(c.get("port", 5432)),
                                 "-D", c["standby_data"], "-X", "none", "-c", "fast"], capture_output=True, text=True)
            if bb.returncode:
                raise RuntimeError("pg_basebackup failed: " + bb.stderr[-500:])
        if batch == c["pitr_batch"]:
            # Commit-consistent point: every batch transaction is committed; switch the WAL file so it is archived.
            state["lsn"] = db.execute("SELECT pg_current_wal_lsn()::text").fetchone()[0]
            state["answers"] = answers(db, c["arm"], c["knob"], queries_of(c, checked_plan(c)))
            state["live"] = db.execute("SELECT count(*) FROM live").fetchone()[0]
    checked = replay(c, db, c["last_batch"], after)
    queries = queries_of(c, checked)
    before_dump = answers(db, c["arm"], c["knob"], queries)
    db.execute("SELECT pg_switch_wal()")
    time.sleep(5)
    # Logical dump and restore (descriptive).
    dump = Path(c["archive"]).parent / "dump.fc"
    port = str(c.get("port", 5432))
    subprocess.run([f"{c['bin']}/pg_dump", "-h", c["socket"], "-p", port, "-Fc", "-n", schema, "-f", str(dump),
                    "postgres"], check=True)
    with psycopg.connect(**primary.conninfo(), autocommit=True) as admin:
        admin.execute("CREATE DATABASE restored")
        rdb = psycopg.connect(**primary.conninfo("restored"), autocommit=True)
        for ext in ("vector", "lmi", "dli", "cli"):
            rdb.execute("CREATE EXTENSION " + ext)
        rdb.close()
    started = time.perf_counter()
    # Descriptive: pg_restore may refuse to rebuild an index (a CLI build needs cli.build_model and
    # cli.build_heap_digest in the session); the error and whether the index came back are recorded.
    restored_run = subprocess.run([f"{c['bin']}/pg_restore", "-h", c["socket"], "-p", port, "-d", "restored",
                                   str(dump)], capture_output=True, text=True)
    restore_s = time.perf_counter() - started
    rdb = psycopg.connect(**primary.conninfo("restored"), autocommit=True, prepare_threshold=None)
    rdb.execute("SET search_path=" + schema + ",public")
    index_name = {"e1": "temporal_idx", "dli_best": "temporal_idx", "cli": "cli_idx", "ccli": "cli_idx",
                  "hnsw": "control_idx"}[c["arm"]]
    index_restored = rdb.execute("SELECT to_regclass(%s) IS NOT NULL", (schema + "." + index_name,)).fetchone()[0]
    learned = None
    if index_restored and c["arm"] in ("e1", "dli_best"):
        learned = rdb.execute("SELECT dli_research.temporal_status('temporal_idx')").fetchone()[0]
    overlap = None
    if index_restored:
        after_dump = answers(rdb, c["arm"], c["knob"], queries)
        overlap = float(np.mean([len({a[0] for a in x} & {b[0] for b in y}) / 30
                                 for x, y in zip(before_dump, after_dump)]))
    rows_restored = rdb.execute("SELECT count(*) FROM live").fetchone()[0]
    rdb.close()
    db.close()
    primary.stop("fast")
    # Point-in-time recovery to the recorded LSN.
    with open(Path(c["standby_data"]) / "postgresql.conf", "a") as f:
        f.write(f"restore_command = 'cp {archive}/%f %p'\nrecovery_target_lsn = '{state['lsn']}'\n"
                "recovery_target_action = 'promote'\narchive_mode = off\n")
    (Path(c["standby_data"]) / "recovery.signal").write_text("")
    restored = Server({**c, "data": c["standby_data"], "socket": c["standby_socket"], "server_log": c["standby_log"],
                       "port": c.get("port", 5432) + 1})
    restored.start()
    if not restored.ready(timeout=7200):
        raise RuntimeError("PITR server did not finish recovery")
    rdb = psycopg.connect(**restored.conninfo(), autocommit=True, prepare_threshold=None)
    rdb.execute("SET search_path=" + schema + ",public")
    live = rdb.execute("SELECT count(*) FROM live").fetchone()[0]
    got = answers(rdb, c["arm"], c["knob"], queries)
    rdb.close()
    restored.stop("fast")
    equal = sum(a == b for a, b in zip(state["answers"], got))
    record = {"arm": c["arm"], "pitr_batch": c["pitr_batch"], "target_lsn": state["lsn"], "live_at_target": state["live"],
              "live_restored": live, "answers_equal": f"{equal}/{len(queries)}",
              "dump": {"restore_seconds": round(restore_s, 1), "pg_restore_rc": restored_run.returncode,
                       "pg_restore_errors": [l for l in restored_run.stderr.splitlines() if "error" in l.lower()][:5],
                       "index_restored": bool(index_restored), "rows_restored": rows_restored,
                       "learned_state_after_restore": learned,
                       "top30_overlap_with_primary": None if overlap is None else round(overlap, 4)}}
    record["pass"] = equal == len(queries) and live == state["live"]
    (out / "pitr.json").write_text(json.dumps(record, indent=1) + "\n")
    print(("PASS" if record["pass"] else "FAIL") + ": A16-PG PITR " + json.dumps(
        {k: record[k] for k in ("arm", "answers_equal", "live_at_target", "live_restored")}))
    sys.exit(0 if record["pass"] else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("phase", choices=("replica", "pitr"))
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    c = json.loads(a.config.read_text())
    a.output.mkdir(parents=True, exist_ok=True)
    (replica if a.phase == "replica" else pitr)(c, a.output)


if __name__ == "__main__":
    main()
