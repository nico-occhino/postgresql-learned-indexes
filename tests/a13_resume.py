"""Resume gate of the scale study: a run that is stopped, copied and resumed equals an uninterrupted one.

pgvector draws from an unseeded generator, so two IVF or HNSW builds always differ. Those arms compare tables, exact answers
and the driver's own check that ten queries answer the same before the stop and after the resume.

Usage: a13_resume.py RUNTIME CORPUS QUERIES WORKDIR [ARM ...]. One worker and one thread, so that every step repeats.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ARMS = ("e1", "dli_best", "hnsw", "ivf5", "cli", "ccli")
VOLATILE = {"shard_server_ns", "update_s", "check_s", "gold_s", "evaluate_s", "ingest_s", "insert_s", "build_s", "train_s",
            "export_s", "publish_s", "backend_peak_bytes", "slowest"}


def config(arm, low, high, **extra):
    grid = {"hnsw": [30, 100, 400], "ivf5": [1, 8, 32]}.get(arm, [1000, 4000, 20000])
    return dict(arm=arm, low=low, high=high, stream=dict(first=100000, step=30000), eval=[0, 5], queries=12, sql_checks=2,
                full_checks=2, grid=grid, workers=1, threads=1, buffer=10000, bucket_max=2000, lists=100, build_memory="1GB") | (dict(workers=8) if arm == "hnsw" else {}) | extra


def window(runtime, data, out, cfg, corpus, queries, state_in, state_out):
    out.mkdir(parents=True)
    (out / "config.json").write_text(json.dumps(cfg))
    sock = out / "s"
    sock.mkdir()
    ctl = [runtime / "bin/pg_ctl", "-D", data, "-l", out / "server.log"]
    subprocess.run([*ctl, "-o", f"-k {sock} -c listen_addresses='' -c autovacuum=off -c shared_buffers=1GB -c max_wal_size=8GB",
                    "-w", "start"], check=True, stdout=subprocess.DEVNULL)
    try:
        subprocess.run([sys.executable, "-B", ROOT / "tools/pg_a13.py", out / "config.json", corpus, queries, sock, out, state_in,
                        state_out], check=True, cwd=ROOT, env=os.environ | {"PYTHONPATH": str(ROOT), "OPENBLAS_NUM_THREADS": "1",
                                                               "OMP_NUM_THREADS": str(cfg["threads"])})
    finally:
        subprocess.run([*ctl, "-m", "fast", "-w", "stop"], check=True, stdout=subprocess.DEVNULL)


def initdb(runtime, data):
    subprocess.run([runtime / "bin/initdb", "-U", "task43", "-D", data, "-L", runtime / "share/postgresql" if
                    (runtime / "share/postgresql").is_dir() else runtime / "share", "--no-locale", "-E", "UTF8", "--no-sync",
                    "--auth-local=trust"], check=True, stdout=subprocess.DEVNULL)


def lines(out, name):
    return [{k: v for k, v in json.loads(x).items() if k not in VOLATILE} for x in (out / (name + ".jsonl")).open()]


def main(runtime, corpus, queries, work, arms):
    for arm in arms:
        base = work / arm
        base.mkdir(parents=True)
        initdb(runtime, base / "full")
        window(runtime, base / "full", base / "out-full", config(arm, 0, 6), corpus, queries, "-", base / "full.json")
        initdb(runtime, base / "first")
        window(runtime, base / "first", base / "out-a", config(arm, 0, 3), corpus, queries, "-", base / "a.json")
        shutil.copytree(base / "first", base / "second")
        shutil.rmtree(base / "first")
        window(runtime, base / "second", base / "out-b", config(arm, 3, 6), corpus, queries, base / "a.json", base / "b.json")
        same = {name: lines(base / "out-full", name) == lines(base / "out-a", name) + lines(base / "out-b", name)
                for name in ("batches", "rows", "gold")}
        state = [json.loads((base / name).read_text()) for name in ("full.json", "b.json")]
        if arm in ("hnsw", "ivf5"):
            same["rows"] = len(lines(base / "out-full", "rows")) == sum(len(lines(base / o, "rows")) for o in ("out-a", "out-b"))
            size = [[{k: v for k, v in x.items() if not k.endswith("_bytes")} for o in group for x in lines(base / o, "batches")]
                    for group in (("out-full",), ("out-a", "out-b"))]
            same["batches"] = size[0] == size[1]
            for s in state:
                s["probe"] = len(s["probe"])
        same["state"] = state[0] == state[1]
        print(arm, same, len(lines(base / "out-full", "rows")), "rows", flush=True)
        for name in ("full", "second"):
            shutil.rmtree(base / name)
        if not all(same.values()):
            raise SystemExit("a resumed run differs: " + arm)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:5]), sys.argv[5:] or ARMS)
