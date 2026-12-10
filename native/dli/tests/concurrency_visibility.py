"""MVCC visibility under concurrent writes and maintenance for the temporal DLI access method (local engineering test).

    python3 concurrency_visibility.py --bin BIN --socket DIR --db DB --seconds S --readers 1,4,8 --seed N --out OUT.json

Uses the table `t` and index `t_idx` left by crash_trials.py (temporal DLI with DLI-best's options). For each reader
count, for S seconds: one writer commits transactions that insert 200 new rows and delete 100 random rows; one
maintainer alternates a publication (`dli_research.compact_temporal` with a seeded router of the requested shape) and
VACUUM; R readers each repeat a REPEATABLE READ transaction that reads the full live set twice under one snapshot,
through the DLI index at the exhaustive budget and by sequential scan (the snapshot reference). A read is a
violation if the two differ (a lost, phantom or duplicated row: count, distinct count, id sum and id-list md5 are
compared). Reports reads, violations, writer commits and publications per configuration; exit 1 on any violation or
on a failed writer or maintainer step.
"""
import argparse
import json
import os
import random
import struct
import subprocess
import sys
import threading
import time

DIM, HIDDEN = 32, 4
SESSION = ("SET enable_seqscan=off; SET enable_bitmapscan=off; SET enable_indexonlyscan=off; "
           "SET dli.temporal_budget=2147483647;")
SEQ = "SET enable_indexscan=off; SET enable_bitmapscan=off; SET enable_seqscan=on;"
STATS = "SELECT count(*), count(DISTINCT id), coalesce(sum(id::bigint),0), md5(string_agg(id::text, ',' ORDER BY id))"


def psql(a, sql, app):
    r = subprocess.run([f"{a.bin}/psql", "-X", "-h", a.socket, "-d", a.db, "-Atq", "-v", "ON_ERROR_STOP=1", "-c", sql],
                       capture_output=True, text=True, env={**os.environ, "PGAPPNAME": app}, timeout=600)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[:300])
    return r.stdout.strip()


def model_hex(rng, buckets):
    floats = HIDDEN * (DIM + 1) + buckets * (HIDDEN + 1)
    return (b"LMI1" + struct.pack("<3I", DIM, HIDDEN, buckets)
            + struct.pack(f"<{floats}f", *[rng.uniform(-1, 1) for _ in range(floats)])).hex()


def run_config(a, readers, seed, next_id):
    stop = threading.Event()
    lock = threading.Lock()
    tally = {"reads": 0, "violations": 0, "writer_commits": 0, "publications": 0, "vacuums": 0, "shape_retries": 0, "errors": [],
             "examples": []}
    q = "[" + ",".join(f"{random.Random(seed).uniform(-0.5, 0.5):.3f}" for _ in range(DIM)) + "]"

    def reader(i):
        while not stop.is_set():
            out = psql(a, "BEGIN ISOLATION LEVEL REPEATABLE READ; " + SESSION +
                       f" {STATS} FROM (SELECT id FROM t ORDER BY v <=> '{q}') s; " + SEQ +
                       f" {STATS} FROM t; COMMIT", f"reader{i}")
            via_index, via_heap = out.splitlines()[-2:]
            with lock:
                tally["reads"] += 1
                if via_index != via_heap:
                    tally["violations"] += 1
                    if len(tally["examples"]) < 3:
                        tally["examples"].append({"index": via_index, "heap": via_heap})

    def writer():
        rng, nid = random.Random(seed + 1), next_id
        while not stop.is_set():
            try:
                psql(a, f"BEGIN; SELECT setseed({rng.random() * 2 - 1}); INSERT INTO t SELECT i, array(SELECT "
                        f"random() - 0.5 FROM generate_series(1,{DIM}) WHERE i > 0)::real[]::halfvec FROM "
                        f"generate_series({nid},{nid + 199}) i; DELETE FROM t WHERE id IN (SELECT id FROM t ORDER BY "
                        f"random() LIMIT 100); COMMIT", "writer")
                nid += 200
                with lock:
                    tally["writer_commits"] += 1
            except RuntimeError as e:
                with lock:
                    tally["errors"].append("writer: " + str(e))
                return

    def publish(rng):
        """Read the training header, then publish. The writer can change the required model shape between the two
        statements; the AM then refuses the model ("requires a trained model ..."), which is correct fail-closed
        behaviour; the maintainer re-reads the header and retries (at most 3 times, counted)."""
        for attempt in range(4):
            header = psql(a, "SELECT encode(dli_research.temporal_training_range('t_idx', false, 0, 0), 'hex')",
                          "maintainer")
            try:
                if header:
                    _, buckets, _ = struct.unpack(">III", bytes.fromhex(header)[:12])
                    psql(a, f"SELECT dli_research.compact_temporal('t_idx', decode('{model_hex(rng, buckets)}','hex'))",
                         "maintainer")
                else:
                    psql(a, "SELECT dli_research.compact_temporal('t_idx')", "maintainer")
                return
            except RuntimeError as e:
                if "requires a trained model" not in str(e) or attempt == 3:
                    raise
                with lock:
                    tally["shape_retries"] += 1

    def maintainer():
        rng = random.Random(seed + 2)
        while not stop.is_set():
            try:
                publish(rng)
                psql(a, "VACUUM t", "maintainer")
                with lock:
                    tally["publications"] += 1
                    tally["vacuums"] += 1
            except RuntimeError as e:
                with lock:
                    tally["errors"].append("maintainer: " + str(e))
                return

    threads = [threading.Thread(target=reader, args=(i,)) for i in range(readers)]
    threads += [threading.Thread(target=writer), threading.Thread(target=maintainer)]
    for t in threads:
        t.start()
    time.sleep(a.seconds)
    stop.set()
    for t in threads:
        t.join()
    return tally, next_id + 200 * (tally["writer_commits"] + 1)


def main():
    ap = argparse.ArgumentParser()
    for k in ("bin", "socket", "db", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--seconds", type=int, required=True)
    ap.add_argument("--readers", default="1,4,8")
    ap.add_argument("--seed", type=int, required=True)
    a = ap.parse_args()
    results, next_id, bad = [], 5_000_000, 0
    for n in map(int, a.readers.split(",")):
        tally, next_id = run_config(a, n, a.seed + n, next_id)
        tally.update(readers=n, seconds=a.seconds)
        results.append(tally)
        bad += tally["violations"] + len(tally["errors"])
        print(f"readers {n}: {tally['reads']} reads, {tally['violations']} violations, {tally['writer_commits']} "
              f"writer commits, {tally['publications']} publications+VACUUM, errors {len(tally['errors'])}", flush=True)
    with open(a.out, "x") as f:
        json.dump({"seed": a.seed, "configs": results}, f, indent=1)
    print(("PASS" if not bad else "FAIL") + ": DLI MVCC visibility under a writer and a publishing maintainer: "
          + "; ".join(f"{r['readers']} readers {r['violations']}/{r['reads']}" for r in results))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
