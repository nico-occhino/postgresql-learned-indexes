"""Independent A14.2 (A10.2 design for CLI and C-CLI) from the jobs' raw files; never reads the peer analysis.

    a14_2_independent.py --root ROOT --output OUT.json

Per arm: the knob recomputed from the build's batch-20 rows (first grid point whose 1,000-query G1 hits satisfy C1);
F recomputed from the kept snapshot (every file byte outside directories named `wal`), beside the build's footprint.
Per evaluation job (f = 1, 0.5, 0.25): the expected limit ceil((B + f*F) / MiB) MiB with the frozen
B = 314,380,288 bytes, against the job's recorded cgroup limit; per pass mean G1 recall, p50 and p95 latency (the order statistic s[floor(p*n)], author decision of 7 December 2026), major faults; peak RSS from its two records (memory_passes.json and
/usr/bin/time); consistency = every pass's per-query recall30_g1 equals the build's timed replay at the knob.
Every consumed file is checked against its archive's SHA256SUMS.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path

B = 314380288
MIB = 1 << 20
BUILDS = {"CLI": "build-CLI-26334071", "C-CLI": "build-C-CLI-26334072"}
EVALS = {("CLI", 1.0): 26347795, ("CLI", 0.5): 26347796, ("CLI", 0.25): 26347797,
         ("C-CLI", 1.0): 26347798, ("C-CLI", 0.5): 26347799, ("C-CLI", 0.25): 26347800}
TAG = {1.0: "b100", 0.5: "b050", 0.25: "b025"}


def sums(archive):
    out = {}
    for line in (archive / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        out[name.strip().removeprefix("./")] = digest
    return out


def checked_bytes(archive, path, table):
    name = str(path.relative_to(archive))
    data = path.read_bytes()
    if table.get(name) != hashlib.sha256(data).hexdigest():
        raise ValueError("missing or mismatched checksum: " + name)
    return data


def jsonl(archive, path, table):
    return [json.loads(l) for l in checked_bytes(archive, path, table).splitlines() if l.strip()]


def percentile(values, p):
    """The order statistic s[floor(p*n)] of the n sorted values (p50 = s[500], p95 = s[950] for n = 1,000).

    Author decision of 7 December 2026: the A10.2/A14.2 latency percentiles use this convention (Qdrant's). Before
    it, no frozen clause defined the estimator and this analyzer used linear interpolation (attempt 1).
    """
    s = sorted(values)
    return s[min(len(s) - 1, int(p * len(s)))]


def c1(hits, n):
    return 10 * hits >= 9 * 30 * n


def one(root, pattern):
    hits = sorted(root.glob(pattern))
    if len(hits) != 1:
        raise ValueError(f"expected one match for {pattern}, found {len(hits)}")
    return hits[0]


def build_info(a10_2, arm):
    d = one(a10_2, BUILDS[arm] + "*")
    t = sums(d)
    rows = jsonl(d, d / "run/batch_20/rows.jsonl", t)
    acc = {}
    for r in rows:
        if r["set"] == "test" and int(r["budget"]) > 0:
            a = acc.setdefault(int(r["budget"]), [0, set()])
            if r["query"] in a[1]:
                raise ValueError("duplicate build row")
            a[1].add(r["query"])
            a[0] += int(r["recall30_g1"])
    knob = None
    for k in sorted(acc):
        if acc[k][1] != set(range(1000)):
            raise ValueError("incomplete build panel")
        if c1(acc[k][0], 1000):
            knob = k
            break
    timed = {r["query"]: int(r["recall30_g1"]) for r in jsonl(d, d / "run/batch_20/timed_rows.jsonl", t)
             if r["set"] == "test" and int(r["budget"]) == knob}
    if set(timed) != set(range(1000)):
        raise ValueError("build timed replay incomplete at the knob")
    footprint = json.loads(checked_bytes(d, d / "footprint.json", t))
    knob_file = json.loads(checked_bytes(d, d / "run/knob.json", t))
    snap = Path(footprint["snapshot"])
    F = 0
    for dirpath, dirnames, filenames in os.walk(snap):
        dirnames[:] = [x for x in dirnames if x != "wal"]
        for f in filenames:
            p = Path(dirpath) / f
            if p.is_file() and not p.is_symlink():
                F += p.stat().st_size
    return {"build": d.name, "knob": knob, "knob_file": knob_file["knob"], "knob_mean_recall": acc[knob][0] / 30000,
            "F_recomputed": F, "F_footprint": footprint["F_bytes"], "timed": timed}


def eval_info(a10_2, arm, f, info):
    d = one(a10_2, f"eval-{arm}-{TAG[f]}-{EVALS[(arm, f)]}*")
    t = sums(d)
    F = info["F_recomputed"]
    expected_mib = -(-(B * 4 + int(f * 4) * F) // (4 * MIB))  # ceil((B + f*F)/MiB), exact for f in {1, 1/2, 1/4}
    limit_lines = checked_bytes(d, d / "memory-limit.txt", t).decode().split()
    recorded = int(limit_lines[-1])
    rows = jsonl(d, d / "eval/memory_rows.jsonl", t)
    passes_file = json.loads(checked_bytes(d, d / "eval/memory_passes.json", t))
    maxrss_txt = checked_bytes(d, d / "eval.maxrss.txt", t).decode()
    m = re.findall(r"\d+", maxrss_txt)
    passes, consistent = [], 0
    for pn in (1, 2, 3):
        pr = [r for r in rows if r["pass"] == pn and r["set"] == "test"]
        if sorted(r["query"] for r in pr) != list(range(1000)) or any(int(r["budget"]) != info["knob"] for r in pr):
            raise ValueError("pass incomplete or at another budget")
        lat = [int(r["elapsed_ns"]) for r in pr]
        consistent += sum(int(r["recall30_g1"]) == info["timed"][r["query"]] for r in pr)
        faults = next(x["major_faults"] for x in passes_file["passes"] if x["pass"] == pn)
        passes.append({"pass": pn, "mean_recall_g1": sum(int(r["recall30_g1"]) for r in pr) / 30000,
                       "p50_ms": percentile(lat, 0.5) / 1e6, "p95_ms": percentile(lat, 0.95) / 1e6,
                       "major_faults": faults, "major_faults_per_query": faults / 1000})
    hw = checked_bytes(d, d / "hardware.txt", t).decode()
    model = next((l.split(":", 1)[1].strip() for l in hw.splitlines() if l.startswith("Model name")), None)
    return {"job": d.name, "f": f, "expected_limit_bytes": expected_mib * MIB, "recorded_limit_bytes": recorded,
            "limit_ok": expected_mib * MIB == recorded, "peak_rss_kib": passes_file["peak_rss_kib"],
            "maxrss_txt_kib": int(m[-1]) if m else None, "consistent_rows": consistent, "rows": 3000,
            "cpu": model, "passes": passes}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    a10_2 = a.root.resolve() / "a10-20261202/a10_2"
    out = {"B": B, "arms": {}}
    for arm in ("CLI", "C-CLI"):
        info = build_info(a10_2, arm)
        evals = [eval_info(a10_2, arm, f, info) for f in (1.0, 0.5, 0.25)]
        info.pop("timed")
        out["arms"][arm] = {**info, "evaluations": evals}
        print(arm, info["knob"], info["F_recomputed"], [e["limit_ok"] for e in evals], flush=True)
    with a.output.open("x") as f:
        json.dump(out, f, indent=1, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
