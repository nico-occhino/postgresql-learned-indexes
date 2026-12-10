"""Seeded crash-recovery trials for the temporal DLI access method (PostgreSQL counterpart of Qdrant A15).

    python3 crash_trials.py --bin BIN --socket DIR --data DATA --db DB --trials N --seed S --out OUT.jsonl

Local engineering test on a disposable cluster (run by native/lmi/tests/run_wsl.sh with CRASH_TRIALS=N), not a
benchmark. Fixture: table `t(id int, v halfvec(32))`, 60,000 seeded rows, a temporal DLI index (temporal, recycled
postings, track_live; DLI-best's options) published once with a seeded shape-correct router. Each trial draws from
the seed: an operation (bulk insert, bulk delete, insert+delete transaction, VACUUM, or a publication through
`dli_research.compact_temporal`), a kill mode (SIGKILL of the operation's backend, which makes the postmaster reset
every backend and replay WAL; or an immediate server stop followed by a restart) and a kill delay. After recovery:
  1. the server accepts connections and `temporal_page_census` completes (its counts are recorded; the Task 4.3
     build's known page leak shows as `unclassified_unreachable_pages` and is not a failure);
  2. the live set: an index scan at the exhaustive budget returns exactly the heap's ids, each once;
  3. exhaustive answers: for 5 fixed queries the index's 30 best scores equal a sequential scan's;
  4. a normal maintenance step (VACUUM, then a publication) completes and checks 2–3 pass again.
One JSON line per trial; exit 1 if any trial fails a check.
"""
import argparse
import json
import os
import random
import struct
import subprocess
import sys
import time

DIM, HIDDEN = 32, 4


def model_hex(rng, buckets):
    floats = HIDDEN * (DIM + 1) + buckets * (HIDDEN + 1)
    head = b"LMI1" + struct.pack("<3I", DIM, HIDDEN, buckets)
    return (head + struct.pack(f"<{floats}f", *[rng.uniform(-1, 1) for _ in range(floats)])).hex()


def publish_sql(c, rng):
    """compact_temporal with a seeded shape-correct router for the bucket count the index asks for (its training
    header), or without a model when the index has nothing to train."""
    header = c.psql("SELECT encode(dli_research.temporal_training_range('t_idx', false, 0, 0), 'hex')")
    if not header:
        return "SELECT dli_research.compact_temporal('t_idx')"
    dims, buckets, _ = struct.unpack(">III", bytes.fromhex(header)[:12])
    if dims != DIM:
        raise RuntimeError(f"training header dimension {dims} != {DIM}")
    return f"SELECT dli_research.compact_temporal('t_idx', decode('{model_hex(rng, buckets)}','hex'))"


class Cluster:
    def __init__(self, a):
        self.a = a

    def psql(self, sql, app="crash_check", check=True, timeout=600):
        r = subprocess.run([f"{self.a.bin}/psql", "-X", "-h", self.a.socket, "-d", self.a.db, "-Atq",
                            "-v", "ON_ERROR_STOP=1", "-c", sql], capture_output=True, text=True, timeout=timeout,
                           env={**os.environ, "PGAPPNAME": app})
        if check and r.returncode:
            raise RuntimeError(r.stderr.strip())
        return r.stdout.strip()

    def background(self, sql):
        return subprocess.Popen([f"{self.a.bin}/psql", "-X", "-h", self.a.socket, "-d", self.a.db, "-Atq",
                                 "-v", "ON_ERROR_STOP=1", "-c", sql], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env={**os.environ, "PGAPPNAME": "crash_op"})

    def ready(self, timeout=120):
        deadline = time.time() + timeout
        while time.time() < deadline:
            r = subprocess.run([f"{self.a.bin}/psql", "-X", "-h", self.a.socket, "-d", self.a.db, "-Atqc",
                                "SELECT 1"], capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.strip() == "1":
                return True
            time.sleep(0.2)
        return False

    def ctl(self, *args):
        subprocess.run([f"{self.a.bin}/pg_ctl", "-D", self.a.data, *args], check=True, capture_output=True)


def setup(c, rng):
    c.psql("DROP TABLE IF EXISTS t; CREATE TABLE t(id int PRIMARY KEY, v halfvec(%d) NOT NULL) "
           "WITH (autovacuum_enabled=off)" % DIM)
    c.psql(f"SELECT setseed({rng.random() * 2 - 1}); INSERT INTO t SELECT i, "
           f"array(SELECT random() - 0.5 FROM generate_series(1,{DIM}) WHERE i > 0)::real[]::halfvec "
           f"FROM generate_series(1,60000) i")
    c.psql("CREATE INDEX t_idx ON t USING dli(v dli_research.dli_halfvec_cosine_ops) "
           "WITH (temporal=true, recycle_postings=true, track_live=true)")
    c.psql(publish_sql(c, rng))
    queries = [[round(rng.uniform(-0.5, 0.5), 3) for _ in range(DIM)] for _ in range(5)]
    return queries


def operation(c, kind, rng, next_id):
    seed = rng.random() * 2 - 1
    vec = f"array(SELECT random() - 0.5 FROM generate_series(1,{DIM}) WHERE i > 0)::real[]::halfvec"
    n = rng.choice((2000, 5000, 10000))
    if kind == "insert":
        return f"SELECT setseed({seed}); INSERT INTO t SELECT i, {vec} FROM generate_series({next_id},{next_id + n - 1}) i", n
    if kind == "delete":
        return f"SELECT setseed({seed}); DELETE FROM t WHERE id IN (SELECT id FROM t ORDER BY random() LIMIT {n})", 0
    if kind == "insert+delete":
        return (f"BEGIN; SELECT setseed({seed}); INSERT INTO t SELECT i, {vec} FROM generate_series({next_id},"
                f"{next_id + n - 1}) i; DELETE FROM t WHERE id IN (SELECT id FROM t ORDER BY random() LIMIT {n // 2}); "
                f"COMMIT"), n
    if kind == "vacuum":
        return "VACUUM t", 0
    return publish_sql(c, rng), 0


def checks(c, queries):
    out = {}
    census = json.loads(c.psql("SELECT dli_research.temporal_page_census('t_idx')"))
    out["census"] = census
    session = ("SET enable_seqscan=off; SET enable_bitmapscan=off; SET enable_indexonlyscan=off; "
               "SET dli.temporal_budget=2147483647; ")
    q0 = "[" + ",".join(map(str, queries[0])) + "]"
    plan = c.psql(session + f"EXPLAIN (FORMAT JSON) SELECT id FROM t ORDER BY v <=> '{q0}'")
    out["index_plan"] = "t_idx" in plan
    via_index = c.psql(session + f"SELECT count(*), count(DISTINCT id), coalesce(sum(id::bigint),0) FROM "
                                 f"(SELECT id FROM t ORDER BY v <=> '{q0}') s")
    heap = c.psql("SET enable_indexscan=off; SET enable_bitmapscan=off; "
                  "SELECT count(*), count(DISTINCT id), coalesce(sum(id::bigint),0) FROM t")
    out["live_set_equal"] = via_index == heap
    out["live_rows"] = int(heap.split("|")[0])
    equal = 0
    for q in queries:
        qs = "[" + ",".join(map(str, q)) + "]"
        idx = c.psql(session + f"SELECT string_agg(to_char(s, 'FM0.000000'), ',') FROM (SELECT v <=> '{qs}' AS s "
                               f"FROM t ORDER BY v <=> '{qs}' LIMIT 30) x")
        seq = c.psql("SET enable_indexscan=off; SET enable_bitmapscan=off; "
                     f"SELECT string_agg(to_char(s, 'FM0.000000'), ',') FROM (SELECT v <=> '{qs}' AS s FROM t "
                     f"ORDER BY v <=> '{qs}' LIMIT 30) x")
        equal += idx == seq
    out["exhaustive_equal"] = f"{equal}/{len(queries)}"
    out["pass"] = out["index_plan"] and out["live_set_equal"] and equal == len(queries)
    return out


def main():
    ap = argparse.ArgumentParser()
    for k in ("bin", "socket", "data", "db", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--trials", type=int, required=True)
    ap.add_argument("--seed", type=int, required=True)
    a = ap.parse_args()
    c = Cluster(a)
    rng = random.Random(a.seed)
    queries = setup(c, rng)
    base = checks(c, queries)
    if not base["pass"]:
        sys.exit(f"baseline checks failed before any crash: {base}")
    next_id, failures = 1_000_000, 0
    # Time each operation kind once without a crash, so that kill delays fall inside the operation.
    durations = {}
    for kind in ("insert", "delete", "insert+delete", "vacuum", "publish"):
        sql, inserted = operation(c, kind, rng, next_id)
        next_id += inserted
        t0 = time.time()
        c.psql(sql, app="crash_op")
        durations[kind] = round(time.time() - t0, 3)
    print("uncrashed operation durations (s):", durations, flush=True)
    with open(a.out, "x") as log:
        for trial in range(1, a.trials + 1):
            kind = rng.choice(("insert", "delete", "insert+delete", "vacuum", "publish"))
            mode = rng.choice(("sigkill-backend", "sigkill-backend", "immediate-stop"))
            delay = round(rng.uniform(0.0, 1.0) * durations[kind], 3)
            sql, inserted = operation(c, kind, rng, next_id)
            next_id += inserted
            started = time.time()
            proc = c.background(sql)
            time.sleep(delay)
            finished_before_kill = proc.poll() is not None
            if mode == "sigkill-backend":
                pid = c.psql("SELECT pid FROM pg_stat_activity WHERE application_name='crash_op'", check=False)
                if pid:
                    subprocess.run(["kill", "-9", pid.splitlines()[0]])
                else:
                    finished_before_kill = True
            else:
                c.ctl("-m", "immediate", "-w", "stop")
                c.ctl("-l", f"{a.data}/../server.log", "-o", f"-h '' -k {a.socket}", "-w", "start")
            proc.wait(timeout=120)
            record = {"trial": trial, "seed": a.seed, "operation": kind, "kill": mode, "delay_s": delay,
                      "uncrashed_duration_s": durations[kind],
                      "operation_exit": proc.returncode, "finished_before_kill": finished_before_kill}
            record["recovered"] = c.ready()
            record["recovery_s"] = round(time.time() - started - delay, 2)
            try:
                record["after_crash"] = checks(c, queries)
                c.psql("VACUUM t")
                c.psql(publish_sql(c, rng))
                record["after_maintenance"] = checks(c, queries)
                record["pass"] = record["recovered"] and record["after_crash"]["pass"] and \
                    record["after_maintenance"]["pass"]
            except Exception as e:  # a failed check is a finding, recorded with its message
                record["error"] = str(e)[:500]
                record["pass"] = False
            failures += not record["pass"]
            log.write(json.dumps(record) + "\n")
            log.flush()
            print(f"trial {trial}: {kind} {mode} delay {delay}s interrupted={not finished_before_kill} "
                  f"pass={record['pass']}", flush=True)
    print(f"{'PASS' if not failures else 'FAIL'}: DLI crash trials seed {a.seed}: {a.trials - failures}/{a.trials} "
          f"recovered with live set = heap, exhaustive answers = brute force, maintenance completing")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
