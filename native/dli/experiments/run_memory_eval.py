"""M-PG evaluation on a restored snapshot (A10.2 design): three passes at the arm's frozen knob, one server, one client.

    run_memory_eval.py --build BUILD_ARM_DIR --config BUILD_CONFIG --knob K --output DIR

Run inside the job after the snapshot was restored to node-local scratch, evicted from the page cache and the server
started with the registered settings (PGHOST = its private socket directory). Writes:
  rows.jsonl     pass, query, recall (G1 against the build's PostgreSQL oracle), work, client/server latency;
  passes.json    per pass: mean recall, p50/p95 client latency, server-process major faults and read bytes, and the
                 job cgroup's peak memory (sampled at 10 Hz): charged, anonymous + shared (B's quantity), page cache;
  gate.json      the consistency gate: every query's hits in every pass equal the build's at the same knob.
Major faults are events, never bytes read. Pass 1 is cold (after eviction), pass 3 warm.
"""
import argparse
import json
from pathlib import Path
import statistics
import threading
import time

import numpy as np
import psycopg

from native.dli.experiments.task43_cgroup_probe import memory_cgroup
from native.dli.experiments.task43_mpg_cgroup import verify_binding
from native.dli.experiments.task43_dpg import INDEX, METHOD
from native.dli.experiments.task43_g1 import recall_g1
from native.dli.experiments.task43_memory_snapshot import snapshot as cgroup_snapshot
from native.dli.experiments.task43_plan_io import CheckedPlan
from native.dli.experiments.task43_process_io import delta, snapshot as io_snapshot
from native.dli.experiments.task43_shard_query import prepare, request
from native.dli.experiments.temporal_quality import literal, write

K = 30


def knob_at(rows, grid, batch):
    """Smallest grid knob whose mean G1 recall at `batch` is >= 0.90 (exact integer comparison, C1)."""
    hits, n = {}, {}
    for r in rows:
        if r["batch"] == batch:
            hits[r["budget"]] = hits.get(r["budget"], 0) + r["recall30_g1"]
            n[r["budget"]] = n.get(r["budget"], 0) + r["k_eff"]
    for knob in grid:
        if knob in n and 10 * hits[knob] >= 9 * n[knob]:
            return knob
    return None


def server_pids(data_dir, proc=Path("/proc")):
    """The postmaster and every process whose parent is the postmaster (backends and auxiliary processes)."""
    postmaster = int((Path(data_dir) / "postmaster.pid").read_text().split()[0])
    pids = [postmaster]
    for d in proc.iterdir():
        if d.name.isdigit():
            try:
                raw = (d / "stat").read_text()
            except OSError:
                continue
            if int(raw[raw.rfind(")") + 2:].split()[1]) == postmaster:
                pids.append(int(d.name))
    return sorted(pids)


class Sampler(threading.Thread):
    """Peak job-cgroup memory, sampled every 0.1 s (cgroup v1 or v2 counters)."""

    def __init__(self, cgroup):
        super().__init__(daemon=True)
        self.cgroup, self.stop, self.lock = cgroup, threading.Event(), threading.Lock()
        self.error = None
        self.reset()

    def reset(self):
        with getattr(self, "lock", threading.Lock()):
            # anonymous and shared memory are also kept apart (author decision of 7 December 2026: B is re-measured
            # as peak anonymous memory plus the configured shared_buffers).
            self.peak = {"charged": 0, "anon_plus_shmem": 0, "anonymous": 0, "shared": 0, "page_cache": 0, "samples": 0}

    @staticmethod
    def read(cgroup):
        o = cgroup_snapshot(cgroup)
        st = o["stats"]
        shmem_key = "total_shmem" if "total_shmem" in st else ("shmem" if "shmem" in st else None)
        shmem = st[shmem_key] if shmem_key else 0
        anon = o["anonymous_bytes"] or 0
        return {"charged": o["charged_bytes"] or 0, "anon_plus_shmem": anon + shmem, "anonymous": anon, "shared": shmem,
                "page_cache": max(0, (o["file_cache_bytes"] or 0) - shmem), "limit": o["memory_limit_bytes"],
                "shmem_reported": shmem_key is not None}

    def run(self):
        while not self.stop.is_set():
            try:
                s = self.read(self.cgroup)
                with self.lock:
                    for k in ("charged", "anon_plus_shmem", "anonymous", "shared", "page_cache"):
                        self.peak[k] = max(self.peak[k], s[k])
                    self.peak["samples"] += 1
            except Exception as exc:
                # A dead sampling thread must not produce accepted zero peaks.
                with self.lock:
                    self.error = str(exc)
                self.stop.set()
                return
            time.sleep(0.1)

    def take(self):
        with self.lock:
            if self.error is not None:
                raise RuntimeError("memory sampler failed: " + self.error)
            out = dict(self.peak)
        self.reset()
        return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build", type=Path, required=True, help="the build job's arm directory (rows/oracle.jsonl)")
    p.add_argument("--config", type=Path, required=True, help="the build job's config for this arm")
    p.add_argument("--knob", type=int, required=True)
    p.add_argument("--data-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--passes", type=int, default=3)
    p.add_argument("--expect-limit", type=int, help="capped run: the job cgroup's limit must equal this budget")
    p.add_argument("--cgroup-directory", type=Path, help="read-only host-resolved job cgroup bind")
    p.add_argument("--cgroup-proof", type=Path, help="host identity/limit proof")
    a = p.parse_args()
    config = json.loads(a.config.read_text())
    arm, batch = config["arm"], config["eval_batches"][-1]
    build_rows = [json.loads(l) for l in (a.build / "rows.jsonl").open()]
    if a.knob not in config["grid"] or not any(r["budget"] == a.knob and r["batch"] == batch for r in build_rows):
        raise SystemExit("the knob must be a grid point the build evaluated at its last batch")
    expected = {r["query"]: r["recall30_g1"] for r in build_rows if r["budget"] == a.knob and r["batch"] == batch}
    ties = {o["query"]: o["ties"] for o in map(json.loads, (a.build / "oracle.jsonl").open()) if o["batch"] == batch}
    checked = CheckedPlan(config["plan"]["path"], config["plan"]["sha256"])
    meta = checked.plan["batches"][batch]["sets"][config["set"]]
    queries = np.frombuffer(checked.read(meta["queries"]), dtype="<f4").reshape(meta["n"], 768)
    queries = queries[:config.get("queries", meta["n"])]
    if set(expected) != set(range(len(queries))):
        raise SystemExit("build rows do not cover the evaluated queries")
    a.output.mkdir()
    if a.cgroup_directory is not None:
        if a.cgroup_proof is None or a.expect_limit is None:
            raise SystemExit("bound cgroup requires host proof and exact requested limit")
        verify_binding(a.cgroup_directory, json.loads(a.cgroup_proof.read_text()), a.expect_limit)
    cgroup = a.cgroup_directory if a.cgroup_directory is not None else memory_cgroup()
    first = Sampler.read(cgroup)
    if a.expect_limit is not None and first["limit"] != a.expect_limit:
        raise SystemExit(f"cgroup limit {first['limit']} differs from the budget {a.expect_limit}")
    if not first["shmem_reported"]:
        raise SystemExit("the cgroup does not report shared memory; B would omit shared_buffers")
    sampler = Sampler(cgroup)
    sampler.start()
    method, gate_failures, passes = METHOD[arm], 0, []
    with psycopg.connect(dbname="dpg_" + arm, user="task43", autocommit=True, prepare_threshold=None) as db, \
            (a.output / "rows.jsonl").open("x") as rows:
        db.execute("SET jit=off")
        db.execute("SET max_parallel_workers_per_gather=0")
        if arm == "dli_best":  # the build's evaluation-time session settings
            db.execute("SET dli.temporal_consolidate=on")
            db.execute("SET dli.temporal_allocation=proportional")
        elif arm == "e1":
            db.execute("SET dli.temporal_allocation=mdn_code")
        prepare(db)
        settings = {k: db.execute("SHOW " + k).fetchone()[0] for k in
                    ("shared_buffers", "work_mem", "maintenance_work_mem", "effective_cache_size", "jit")}
        pids = server_pids(a.data_dir)
        for pass_no in range(1, a.passes + 1):
            sampler.take()
            io_before = io_snapshot(pids)
            started = time.perf_counter()
            latencies, hits = [], 0
            for qi, vector in enumerate(queries):
                reply = request(db, 0, method, a.knob, literal(vector))
                ids = [r[0] for r in reply.reply.rows]
                got = recall_g1(ids, ties[qi], K)["hits"]
                ok = got == expected[qi]
                gate_failures += not ok
                hits += got
                latencies.append(reply.client_elapsed_ns)
                write(rows, {"arm": arm, "pass": pass_no, "query": qi, "knob": a.knob, "recall30_g1": got,
                             "build_recall30_g1": expected[qi], "consistent": ok, "scored": reply.reply.scored,
                             "client_ns": reply.client_elapsed_ns, "server_ns": reply.reply.server_ns})
            io = delta(io_before, io_snapshot(pids))
            lat = sorted(latencies)
            passes.append({"pass": pass_no, "queries": len(queries), "mean_recall": hits / (K * len(queries)),
                           "p50_client_ms": statistics.median(lat) / 1e6,
                           "p95_client_ms": lat[min(len(lat) - 1, int(0.95 * len(lat)))] / 1e6,
                           "wall_seconds": time.perf_counter() - started,
                           "server_major_faults": io["major_faults"], "server_read_bytes": io["read_bytes"],
                           "cgroup_peak": sampler.take()})
    sampler.stop.set()
    limit = Sampler.read(cgroup)["limit"]
    (a.output / "passes.json").write_text(json.dumps({"arm": arm, "knob": a.knob, "batch": batch, "set": config["set"],
                                                       "cgroup": str(cgroup), "cgroup_limit_bytes": limit,
                                                       "settings": settings,
                                                       "passes": passes}, indent=2) + "\n")
    (a.output / "gate.json").write_text(json.dumps({"pass": gate_failures == 0, "inconsistent_rows": gate_failures},
                                                   indent=2) + "\n")
    if gate_failures:
        raise SystemExit(f"consistency gate failed on {gate_failures} rows")


if __name__ == "__main__":
    main()
