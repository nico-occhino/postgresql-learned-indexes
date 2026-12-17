"""Page-reuse check, parts B1 and B2. Rules: docs/research/task43/metrics/ANALYSIS_B_2026-12-17.md.

inputs OUT INPUTS.json   writes the input list from the verified ledger and the cap-run receipts
analyze OUT INPUTS.json RESULT.json
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

SEED, RESAMPLES, N = 20261204, 10_000, 250
BATCHES, BUDGETS, FULL = (5, 10, 15, 20), (5000, 10000, 20000, 40000, 80000), 2_000_000
ORDERS, SETTINGS = ("off-on", "on-off"), ("off", "on")
CELLS = [(w, a) for w in ("W1", "W2") for a in ("e1", "dli_best")]
FRACTIONS = ("1/1", "1/2", "1/4")


def require(condition, label):
    if not condition:
        raise ValueError(label)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def archive(folder, pin):
    """Contents of a pinned archive, each file checked against its SHA256SUMS."""
    require(digest(folder / "SHA256SUMS") == pin, "archive " + folder.name)
    sums = {name.removeprefix("./"): h for h, name in
            (line.split(maxsplit=1) for line in (folder / "SHA256SUMS").read_text().splitlines())}

    def read(name):
        data = (folder / name).read_bytes()
        require(sha256(data).hexdigest() == sums[name], name)
        return data.decode()
    return read


def lines(text):
    return [json.loads(line) for line in text.splitlines()]


def middle(values):
    """Order statistic s[floor(n/2)] along the last axis."""
    return np.sort(values, axis=-1)[..., values.shape[-1] // 2]


def window(read, arm):
    """Both settings of one job: server times [batch, budget, query], recall, work, size and census."""
    require(json.loads(read("driver_complete.json"))["complete"] is True, "incomplete")
    out = {}
    for setting in SETTINGS:
        require(json.loads(read(f"{setting}/gates.json"))["pass"] is True, "gate")
        rows = {}
        for r in lines(read(f"{setting}/rows.jsonl")):
            key = r["batch"], r["budget"], r["query"]
            require(key not in rows and r["arm"] == arm and len(r["shard_server_ns"]) == 1, "row")
            rows[key] = r
        grid = BUDGETS + (FULL,)
        require(set(rows) == {(b, k, q) for b in BATCHES for k in grid for q in range(N)}, "coverage")
        record = json.loads(read(f"{setting}/census.json"))
        require(("recycle_drained_buffer=true" in record["options"]) == (setting == "on"), "setting")
        models, generations, vacuums = [], 0, 0
        for b in lines(read(f"{setting}/batches.jsonl")):
            shard = b["shards"][0]
            generations += len(shard["publications"])
            vacuums += len(shard["vacuum"])
            models += [p["model_sha256"] for p in shard["publications"]]
        c = record["census"]
        out[setting] = dict(
            time=np.array([[[rows[b, k, q]["shard_server_ns"][0] for q in range(N)] for k in BUDGETS] for b in BATCHES],
                          dtype=np.float64),
            answers=[(key, r["ids"], r["recall30_g1"], r["scored_total"]) for key, r in sorted(rows.items())],
            recall={f"{b}/{k}": sum(rows[b, k, q]["recall30_g1"] for q in range(N)) / (30 * N) for b in BATCHES for k in grid},
            work={f"{b}/{k}": sum(rows[b, k, q]["scored_total"] for q in range(N)) / N for b in BATCHES for k in grid},
            index_bytes=record["index_bytes"], pages=c["main_pages"], reusable=c["reusable_pages"],
            unreachable=c["unclassified_unreachable_pages"], models=models, publications=generations, vacuums=vacuums)
    return out


def log_ratio(on, off):
    """Mean over orders, batches and budgets of log(median on / median off)."""
    return float(np.mean(np.log(middle(on) / middle(off))))


def ratio(jobs):
    """jobs: {order: {setting: array[batch, budget, query]}}. One query draw per batch, shared by all its medians."""
    on = np.stack([jobs[o]["on"] for o in ORDERS])
    off = np.stack([jobs[o]["off"] for o in ORDERS])
    rng = np.random.default_rng(SEED)
    draws = np.empty(RESAMPLES)
    for i in range(RESAMPLES):
        total = 0.0
        for b in range(len(BATCHES)):
            z = rng.integers(0, N, N)
            total += log_ratio(on[:, b][..., z], off[:, b][..., z])
        draws[i] = total / len(BATCHES)
    low, high = np.percentile(np.exp(draws), [2.5, 97.5]).tolist()
    return dict(ratio=float(np.exp(log_ratio(on, off))), ci95=[low, high],
                per_order={o: float(np.exp(log_ratio(on[i], off[i]))) for i, o in enumerate(ORDERS)},
                decision="within tolerance" if 0.95 <= low and high <= 1.05 else "author decides")


def paired(out, inputs):
    result = []
    for workload, arm in CELLS:
        jobs, hosts, cpus = {}, {}, {}
        for order in ORDERS:
            e, = [x for x in inputs["b1"] if (x["workload"], x["arm"], x["order"]) == (workload, arm, order)]
            read = archive(out / e["dir"], e["sha256sums_sha256"])
            jobs[order], hosts[order] = window(read, arm), e["host"]
            cpus[order] = read("cpu.txt").split(":", 1)[1].strip()
        cell = dict(workload=workload, arm=arm, hosts=hosts, cpu=cpus, orders={})
        for order in ORDERS:
            off, on = (jobs[order][s] for s in SETTINGS)
            same = sum(a == b for a, b in zip(off["answers"], on["answers"]))
            cell["orders"][order] = dict(
                rows=len(on["answers"]), rows_identical=same,
                publications=len(on["models"]), models_different=sum(a != b for a, b in zip(off["models"], on["models"])),
                same_publications=len(off["models"]) == len(on["models"]),
                size_ratio=on["index_bytes"] / off["index_bytes"],
                **{s: {k: v for k, v in jobs[order][s].items() if k not in ("time", "answers", "models")} for s in SETTINGS})
        cell["latency"] = ratio({o: {s: jobs[o][s]["time"] for s in SETTINGS} for o in ORDERS})
        result.append(cell)
    return result


def capped(out, inputs):
    result = []
    for e in inputs["b2"]:
        read = archive(out / e["dir"], e["sha256sums_sha256"])
        require(json.loads(read("eval/gate.json")) == {"pass": True, "inconsistent_rows": 0}, "cap gate")
        meta = json.loads(read("eval/passes.json"))
        require((meta["arm"], meta["knob"], meta["cgroup_limit_bytes"], meta["batch"]) ==
                (e["arm"], e["knob"], e["limit"], 20), "cap run")
        rows = {}
        for r in lines(read("eval/rows.jsonl")):
            require((r["pass"], r["query"]) not in rows and r["consistent"] is True, "cap row")
            rows[r["pass"], r["query"]] = r
        require(set(rows) == {(p, q) for p in (1, 2, 3) for q in range(1000)}, "cap coverage")
        for m in meta["passes"]:
            mine = [rows[m["pass"], q] for q in range(1000)]
            ns = sorted(r["client_ns"] for r in mine)
            result.append({"arm": e["arm"], "f": e["f"], "pass": m["pass"], "F_bytes": e["F"], "limit": e["limit"],
                           "recall": sum(r["recall30_g1"] for r in mine) / 30000, "p50_ms": ns[500] / 1e6,
                           "p95_ms": ns[950] / 1e6, "scored": sum(r["scored"] for r in mine) / 1000,
                           "read_bytes": m["server_read_bytes"], "major_faults": m["server_major_faults"],
                           "cgroup_peak": m["cgroup_peak"], "cpu": read("cpu.txt").split(":", 1)[1].strip()})
    return result


def make_inputs(out):
    last = {}
    for e in lines((out / "ledger.jsonl").read_text()):
        last[e["id"]] = e
    b1 = []
    for name, e in sorted(last.items()):
        if not name.startswith("reuse-"):
            continue
        require(e["status"] == "passed", name)
        head, order = name.split("-b0-21-")
        workload, arm = head.split("-")[-2:]
        folder = f"pg-metrics-{name}-{e['job']}"
        require(digest(out / folder / "SHA256SUMS") == e["detail"], "ledger hash")
        b1.append(dict(workload=workload, arm=arm, order=order, job=e["job"], attempt=e["attempt"], dir=folder,
                       sha256sums_sha256=e["detail"], host=e["host"]))
    b2 = []
    for line in (out / "mpg-submissions.tsv").read_text().splitlines():
        f = line.split("\t")
        if f[1] != "mpg-eval":
            continue
        folder, = out.glob(f"mpg-eval-{f[2]}-*-{f[0]}")
        b2.append(dict(arm=f[2], f=f[3], limit=int(f[4]), F=int(f[5][2:]), job=f[0], dir=folder.name,
                       knob=int(folder.name.split("-k")[1].split("-")[0]), sha256sums_sha256=digest(folder / "SHA256SUMS")))
    require({(x["workload"], x["arm"], x["order"]) for x in b1} == {(w, a, o) for w, a in CELLS for o in ORDERS}
            and len(b1) == 8, "B1 list")
    require({(x["arm"], x["f"]) for x in b2} == {(a, f) for a in ("e1", "dli_best") for f in FRACTIONS}
            and len(b2) == 6, "B2 list")
    return dict(study="page-reuse", complete=True, b1=b1, b2=b2)


def write(path, data):
    with path.open("x") as f:
        f.write(json.dumps(data, indent=1, sort_keys=True, allow_nan=False) + "\n")
    print(digest(path), path.name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    i = sub.add_parser("inputs")
    i.add_argument("out", type=Path)
    i.add_argument("target", type=Path)
    a = sub.add_parser("analyze")
    for name in ("out", "inputs", "target"):
        a.add_argument(name, type=Path)
    args = p.parse_args()
    if args.action == "inputs":
        write(args.target, make_inputs(args.out))
        return
    inputs = json.loads(args.inputs.read_text())
    write(args.target, dict(study="page-reuse", inputs_sha256=digest(args.inputs), seed=SEED, resamples=RESAMPLES,
                            b1=paired(args.out, inputs), b2=capped(args.out, inputs)))


if __name__ == "__main__":
    main()
