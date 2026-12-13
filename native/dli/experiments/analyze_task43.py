"""Task 4.3 PostgreSQL analysis (first analyzer): F-PG families, D-PG family, M-PG descriptive tables.

    python3 -I analyze_task43.py fpg --root ROOT --inputs fpg_inputs.json --output FPG.json [--resamples N]
    python3 -I analyze_task43.py dpg --root ROOT --inputs dpg_inputs.json --output DPG.json [--resamples N]
    python3 -I analyze_task43.py mpg --root ROOT --inputs mpg_inputs.json --output MPG.json

Protocol: docs/research/task43/PREREGISTRATION_TASK43_DRAFT.md ("Shared inputs and estimators", F-PG, M-PG, D-PG and
the dated notes of 7 December 2026). No result is reported before an independent analyzer agrees (1e-9 relative,
identical decisions; TASK43_CROSS_CHECK_REQUEST.md).

Inputs (paths may start with $ROOT; each run directory holds SHA256SUMS listing every file read):
  fpg: {"runs": [{"workload": "W1", "arm": "dli_best", "dir": ".../fpg-primary-...-<job>"}]}   windows and parts
       of one (workload, arm) are merged per (set, batch); a (set, batch, budget, query) row appears once.
  dpg: {"runs": [{"arm": "dli_best", "S": 2, "dir": ".../dpg-main-S2-dli_best-q0-125-<job>"}]}   parts merged per
       batch.
  mpg: {"builds": [{"arm": ..., "dir": ...}], "evals": [{"arm": ..., "f": 1, "dir": ...}]}.

Estimator. Per (set, batch): k = the rows' k_eff (constant; k = 0 batches excluded and listed), per-query hits.
W@0.90 under C1 (first grid point with 10*S >= 9*n*k, S = summed hits; linear interpolation of mean work from the
previous point, fraction clamped at 1; a first-point crossing is an upper bound; no crossing = not attained).
Latency: s[floor(n/2)] of the timed field at the first grid point reaching 0.90, held fixed within resamples.
R = sum_b X / sum_b Y over batches 1-20 attained by both. Paired batch-stratified query bootstrap, 10,000
resamples, seed 20261204, a new generator per comparison; a resample in which a used batch is not attained by either
arm is discarded. Decisions from the ordinary 95% percentile interval: rule A (supported if R <= 0.90 and upper < 1,
else not supported) or rule B (better < 0.95, worse > 1.05, equivalent inside [0.95, 1.05], else inconclusive);
Bonferroni interval at 0.05 / family size reported; A2 bound rule; attainment below 80% -> descriptive.
"""
import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

SEED, RESAMPLES = 20261204, 10000
BATCHES = list(range(1, 21))
CELLS = [("W1", s) for s in ("1", "0.3", "0.1", "0.03", "0.01", "0.003")] + \
        [("W2", s) for s in ("1", "0.3", "0.1", "0.03", "0.01")]
CORRELATED = [("W1", "0.1"), ("W1", "0.01")]


# ---------------------------------------------------------------- shared estimator

def w090(hits_sum, work_mean, n, k):
    """C1 crossing on summed integer hits: (W, index, upper_bound) or (None, None, False)."""
    target = 9 * n * k
    for i in range(len(hits_sum)):
        if 10 * int(hits_sum[i]) >= target:
            if i == 0:
                return float(work_mean[0]), 0, True
            s0, s1 = int(hits_sum[i - 1]), int(hits_sum[i])
            t = min(1.0, (0.9 * n * k - s0) / (s1 - s0))
            return float(work_mean[i - 1] + t * (work_mean[i] - work_mean[i - 1])), i, False
    return None, None, False


def order_stat(values, p):
    """s[floor(p * n)] of the sorted values (author decision of 7 December 2026, Qdrant A14.5)."""
    s = np.sort(np.asarray(values, dtype=np.float64))
    return float(s[int(math.floor(p * len(s)))])


def decide(rule, R, ci):
    if rule == "A":
        return "supported" if R <= 0.90 and ci[1] < 1 else "not supported"
    lo, hi = ci
    return ("better" if hi < 0.95 else "worse" if lo > 1.05 else
            "equivalent" if lo >= 0.95 and hi <= 1.05 else "inconclusive")


def bound_rule(decision, ux, uy):
    if (ux and uy) or (ux and decision not in ("better", "supported")) or \
            (uy and decision not in ("worse", "not supported")):
        return "not decidable (upper bound)"
    return decision


def observe(grid, timed_field, work_field="scored_total"):
    """grid: {budget: {query: row}} for one batch -> matrices and W, or None for an excluded (k = 0) batch."""
    knobs = sorted(grid)
    ids = sorted(grid[knobs[0]])
    if any(sorted(grid[kn]) != ids for kn in knobs):
        raise ValueError("unpaired query grid")
    ks = {int(grid[kn][q]["k_eff"]) for kn in knobs for q in ids}
    if len(ks) != 1:
        raise ValueError("k_eff varies within a set and batch")
    k = ks.pop()
    if k == 0:
        return None
    hits = np.array([[int(grid[kn][q]["recall30_g1"]) for q in ids] for kn in knobs], dtype=np.int64)
    work = np.array([[float(grid[kn][q][work_field]) for q in ids] for kn in knobs])
    num = lambda v: float(sum(v)) if isinstance(v, list) else float(v)  # noqa: E731  (D-PG: one value per shard)
    index = np.array([[num(grid[kn][q].get("index_scored", grid[kn][q][work_field])) for q in ids] for kn in knobs])
    rerank = np.array([[num(grid[kn][q].get("rerank_scored", 0)) for q in ids] for kn in knobs])
    lat = np.array([[float(grid[kn][q][timed_field]) for q in ids] for kn in knobs])
    n = len(ids)
    W, idx, upper = w090(hits.sum(axis=1), work.mean(axis=1), n, k)
    Wi = w090(hits.sum(axis=1), index.mean(axis=1), n, k)[0]
    return {"ids": ids, "k": k, "knobs": knobs, "hits": hits, "work": work, "index": index, "lat": lat,
            "W": W, "W_index": Wi, "idx": idx, "upper": upper,
            "L": None if idx is None else order_stat(lat[idx], 0.5),
            "rerank_mean": None if idx is None else float(rerank[idx].mean())}


def compare(x, y, metric, resamples, family_size, rule):
    """x, y: {batch: observation or None}. metric: work | latency | index."""
    eligible = [b for b in BATCHES if x.get(b) is not None and y.get(b) is not None]
    used = [b for b in eligible if x[b]["W"] is not None and y[b]["W"] is not None]
    if not used:
        return {"R": None, "decision": "not attained", "attained": 0, "eligible": len(eligible)}
    for b in used:
        if x[b]["ids"] != y[b]["ids"] or x[b]["k"] != y[b]["k"]:
            raise ValueError("query pairing or k_eff differs between arms")
    key = {"work": "W", "latency": "L", "index": "W_index"}[metric]
    R = sum(x[b][key] for b in used) / sum(y[b][key] for b in used)
    rng = np.random.default_rng(SEED)
    vals, rejected = [], 0
    for _ in range(resamples):
        nx = ny = 0.0
        for b in used:
            n = len(x[b]["ids"])
            z = rng.integers(0, n, n)
            if metric == "latency":
                vx, vy = order_stat(x[b]["lat"][x[b]["idx"]][z], 0.5), order_stat(y[b]["lat"][y[b]["idx"]][z], 0.5)
            else:
                field = "work" if metric == "work" else "index"
                vx = w090(x[b]["hits"][:, z].sum(axis=1), x[b][field][:, z].mean(axis=1), n, x[b]["k"])[0]
                vy = w090(y[b]["hits"][:, z].sum(axis=1), y[b][field][:, z].mean(axis=1), n, y[b]["k"])[0]
                if vx is None or vy is None:
                    rejected += 1
                    break
            nx += vx
            ny += vy
        else:
            vals.append(nx / ny)
    ci = np.percentile(vals, [2.5, 97.5]).tolist()
    level = 0.05 / family_size
    out = {"R": R, "ci95": ci, "ci_bonferroni": np.percentile(vals, [100 * level / 2, 100 * (1 - level / 2)]).tolist(),
           "attained": len(used), "eligible": len(eligible), "batches": used, "resamples_rejected": rejected,
           "upper_bound_x": [b for b in used if x[b]["upper"]], "upper_bound_y": [b for b in used if y[b]["upper"]],
           "per_batch": {str(b): {"X": x[b][key], "Y": y[b][key]} for b in used}}
    if rule is None:
        out["decision"] = "descriptive"
        return out
    before = decide(rule, R, ci)
    decision = bound_rule(before, out["upper_bound_x"], out["upper_bound_y"])
    if len(used) / len(eligible) < 0.8:
        decision = "descriptive (attainment below 80%)"
    out.update(decision=decision, decision_before_bound_rule=before)
    return out


# ---------------------------------------------------------------- checked inputs

def sums(archive):
    out = {}
    for line in (archive / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        out[name.strip().lstrip("*").removeprefix("./")] = digest
    return out


def checked_jsonl(archive, path, table):
    name = str(path.relative_to(archive))
    if name not in table:
        raise ValueError("not checksummed: " + name)
    h, rows = hashlib.sha256(), []
    with path.open("rb") as f:
        for line in f:
            h.update(line)
            rows.append(json.loads(line))
    if h.hexdigest() != table[name]:
        raise ValueError("checksum mismatch: " + name)
    return rows


def resolve(raw, root):
    return Path(raw.replace("$ROOT", str(root)))


def put(cells, key, budget, q, row, what):
    if q in cells[key][budget]:
        raise ValueError(f"duplicate {what} row {key} {budget} {q}")
    cells[key][budget][q] = row


# ---------------------------------------------------------------- F-PG

FPG_FAMILIES = [  # (family, size, rule, X, Y, metrics)
    ("F-PG-A", 11, "A", "dli_best", "e1", ("work",)),
    ("F-PG-B", 22, "B", "dli_best", "hnsw", ("work", "latency")),
    ("F-PG-IVF", 22, "B", "dli_best", "ivfflat", ("work", "latency")),
    ("F-PG-CLI", 22, "B", "cli", "dli_best", ("work",)),
    ("F-PG-CLI", 22, "B", "ccli", "dli_best", ("work",)),
]


SENS_N = 1000
SENS_GRIDS = {
    "dli_best": {1000, 2000, 3500, 5000, 7000, 10000, 14000, 20000, 28000, 40000,
                 50000, 56000, 80000, 113000, 160000, 226000, 320000, 2000000},
    "hnsw": {30, 45, 64, 90, 128, 181, 256, 362, 512, 724, 1000},
    "ivfflat": {1, 2, 4, 8, 16, 32, 64, 128, 256, 316},
}


def load_fpg(runs, root, sensitivity=False):
    data = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))  # (W, arm) -> (set, batch) -> budget -> q
    for run in runs:
        d = resolve(run["dir"], root)
        table = sums(d)
        # Execution-only note of 8 December 2026: a window contributes only its admitted batch range ("lo:hi",
        # half-open): batches completed before a walltime cut or a gate stop; a half-written batch is never read.
        lo, hi = (int(x) for x in run.get("batches", "0:21").split(":"))
        if sensitivity:
            if hashlib.sha256((d / "SHA256SUMS").read_bytes()).hexdigest() != run["sha256sums_sha256"]:
                raise ValueError("untrusted checksum manifest")
            if not 0 <= lo < hi <= 21:
                raise ValueError("bad batch range")
        if sensitivity and run["arm"] != "dli_best":
            if (d / "run/FAILED.json").exists():
                raise ValueError("failed control")
            cleanup = [r["batch"] for r in checked_jsonl(d, d / "run/W2/batches.jsonl", table)
                       if "control_vacuum_s" in r and r["arm"] == run["arm"] and r["workload"] == "W2"]
            if [b for b in cleanup if b < hi] != list(range(1, hi)):
                raise ValueError("missing or duplicate control VACUUM in replay or evaluation")
        qlo, qhi = (int(x) for x in run["queries"].split(":")) if run.get("queries", "all") != "all" else (0, 10 ** 9)
        for r in checked_jsonl(d, d / "run" / run["workload"] / "rows.jsonl", table):
            if not lo <= int(r["batch"]) < hi:
                continue
            if sensitivity and (r["arm"] != run["arm"] or r["workload"] != "W2" or r["set"] not in run["sets"]):
                raise ValueError("mixed sensitivity row")
            if not qlo <= int(r["query"]) < qhi:
                raise ValueError("row outside the window's query range")
            put(data[(run["workload"], run["arm"])], (r["set"], int(r["batch"])), int(r["budget"]), int(r["query"]),
                r, "F-PG")
    return data


def fpg(inputs, root, resamples, sensitivity=False):
    if sensitivity:
        if inputs.get("study") != "fpg-sens" or inputs.get("complete") is not True:
            raise ValueError("incomplete or incorrect sensitivity inputs")
        for run in inputs["runs"]:
            prefix = "fpg-primary" if run["arm"] == "dli_best" else "fpg-sens-vacuum"
            part = "" if run["queries"] == "all" else "-q" + run["queries"].replace(":", "-")
            expected_dir = (f"{prefix}-W2-{run['arm']}-{'+'.join(run['sets'])}-"
                            f"b{run['first']}-{run['last']}{part}-{run['job']}")
            if run["workload"] != "W2" or Path(run["dir"]).name != expected_dir:
                raise ValueError("incorrect sensitivity source")
    data = load_fpg(inputs["runs"], root, sensitivity)
    if sensitivity:
        expected = {("test_ind_" + s, b) for w, s in CELLS if w == "W2" for b in range(21)}
        if set(data) != {("W2", a) for a in ("dli_best", "ivfflat", "hnsw")} or any(
                set(cells) != expected for cells in data.values()):
            raise ValueError("missing sensitivity cells")
        for (_, arm), cells in data.items():
            for grid in cells.values():
                if set(grid) != SENS_GRIDS[arm] or any(len(q) != SENS_N or min(q) != 0 or max(q) != SENS_N-1
                                                      for q in grid.values()):
                    raise ValueError("missing budget or query")
    obs, excluded = {}, defaultdict(list)
    for (W, arm), cells in data.items():
        for (name, b), grid in cells.items():
            o = observe(grid, "elapsed_ns")
            obs[(W, arm, name, b)] = o
            if o is None:
                excluded[f"{W}/{arm}/{name}"].append(b)
    view = lambda W, arm, name: {b: obs.get((W, arm, name, b)) for b in BATCHES}  # noqa: E731
    rows = []
    for family, size, rule, X, Y, metrics in FPG_FAMILIES:
        if sensitivity and Y not in ("hnsw", "ivfflat"):
            continue
        for W, s in CELLS:
            if sensitivity and W != "W2":
                continue
            name = "test_ind_" + s
            for metric in metrics:
                r = compare(view(W, X, name), view(W, Y, name), metric, resamples, size, rule)
                if metric == "work":
                    r["index_only"] = compare(view(W, X, name), view(W, Y, name), "index", resamples, size, None)
                rows.append({"family": family, "family_size": size, "X": X, "Y": Y, "workload": W, "set": name,
                             "metric": metric, **r})
    for X, Y in (("dli_best", "e1"), ("dli_best", "hnsw"), ("dli_best", "ivfflat"), ("cli", "dli_best"),
                 ("ccli", "dli_best")):
        for W, s in ([] if sensitivity else CORRELATED):
            name = "test_cor_" + s
            r = compare(view(W, X, name), view(W, Y, name), "work", resamples, 1, None)
            # Dated note of 11 December 2026: index-only ratio beside every correlated total-work row, and latency
            # rows for the pairs whose families compare latency (DLI-best vs HNSW and vs IVFFlat); descriptive.
            r["index_only"] = compare(view(W, X, name), view(W, Y, name), "index", resamples, 1, None)
            rows.append({"family": "correlated (descriptive)", "X": X, "Y": Y, "workload": W, "set": name,
                         "metric": "work", **r})
            if (X, Y) in (("dli_best", "hnsw"), ("dli_best", "ivfflat")):
                r = compare(view(W, X, name), view(W, Y, name), "latency", resamples, 1, None)
                rows.append({"family": "correlated (descriptive)", "X": X, "Y": Y, "workload": W, "set": name,
                             "metric": "latency", **r})
    per_arm = defaultdict(dict)
    for (W, arm, name, b), o in sorted(obs.items()):
        per_arm[f"{W}/{arm}/{name}"][str(b)] = None if o is None else {
            "W": o["W"], "upper": o["upper"], "W_index": o["W_index"], "L_ns": o["L"],
            "rerank_mean": o["rerank_mean"], "grid_point": None if o["idx"] is None else o["knobs"][o["idx"]]}
    return {"study": "F-PG", "comparisons": rows, "per_arm": per_arm, "excluded_k0": dict(excluded)}


# ---------------------------------------------------------------- D-PG

def load_dpg(runs, root):
    data = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))  # (arm, S) -> ("test", batch) -> budget -> q
    for run in runs:
        d = resolve(run["dir"], root)
        table = sums(d)
        for r in checked_jsonl(d, d / run["arm"] / "rows.jsonl", table):
            put(data[(run["arm"], int(run["S"]))], ("test", int(r["batch"])), int(r["budget"]), int(r["query"]), r,
                "D-PG")
    return data


def dpg(inputs, root, resamples):
    data = load_dpg(inputs["runs"], root)
    obs = {key: {b: observe(cells[("test", b)], "client_elapsed_ns") if ("test", b) in cells else None
                 for b in BATCHES} for key, cells in data.items()}
    rows = []
    for S in (2, 4, 8):
        for X, Y in ((("dli_best", S), ("dli_best", 1)), (("hnsw", S), ("hnsw", 1)), (("dli_best", S), ("hnsw", S))):
            for metric in ("work", "latency"):
                base = {"family": "D-PG", "family_size": 18, "X": f"{X[0]}(S={X[1]})", "Y": f"{Y[0]}(S={Y[1]})",
                        "metric": metric}
                if X not in obs or Y not in obs:
                    rows.append({**base, "decision": "not run"})
                    continue
                rows.append({**base, **compare(obs[X], obs[Y], metric, resamples, 18, "B")})
    per_arm = {f"{a}/S={S}": {str(b): None if o is None else {"W": o["W"], "upper": o["upper"], "L_ns": o["L"],
                                                               "grid_point": None if o["idx"] is None
                                                               else o["knobs"][o["idx"]]}
                              for b, o in v.items()} for (a, S), v in sorted(obs.items())}
    return {"study": "D-PG", "comparisons": rows, "per_arm": per_arm}


# ---------------------------------------------------------------- M-PG (descriptive)

MIB = 1 << 20


def mpg(inputs, root):
    """M-PG descriptive tables. B (final, amendment of 8 December 2026) = max over the six full-memory runs of the peak
    anonymous memory + max of the peak shared memory, recomputed from each run's passes.json (cgroup samples)."""
    base = {}
    for e in inputs["base"]:
        d = resolve(e["dir"], root)
        sums(d)  # the run's manifest must exist; its files were verified when the input list was built
        passes = json.loads((d / "eval" / "passes.json").read_text())["passes"]
        base[e["arm"]] = {"anonymous_peak": max(p["cgroup_peak"]["anonymous"] for p in passes),
                          "shared_peak": max(p["cgroup_peak"]["shared"] for p in passes)}
    B_BYTES = max(v["anonymous_peak"] for v in base.values()) + max(v["shared_peak"] for v in base.values())
    builds, evals = {}, []
    for b in inputs["builds"]:
        d = resolve(b["dir"], root)
        table = sums(d)
        rows = checked_jsonl(d, d / b["arm"] / "rows.jsonl", table)
        F = int(next((d / "nodes").glob("*.F-bytes.txt")).read_text())
        grid = defaultdict(dict)
        for r in rows:
            if int(r["batch"]) == 20:
                grid[int(r["budget"])][int(r["query"])] = r
        o = observe(grid, "client_elapsed_ns")
        builds[b["arm"]] = {"F_bytes": F, "knob": None if o["idx"] is None else o["knobs"][o["idx"]],
                            "knob_recall": None if o["idx"] is None else
                            int(o["hits"][o["idx"]].sum()) / (len(o["ids"]) * o["k"]),
                            "budgets_mib": {str(f): math.ceil((B_BYTES + f * F) / MIB) for f in (1, 0.5, 0.25)}}
    for e in inputs.get("evals", []):
        d = resolve(e["dir"], root)
        expected = math.ceil((B_BYTES + e["f"] * builds[e["arm"]]["F_bytes"]) / MIB)
        if e.get("budget_mib") is not None and e["budget_mib"] != expected:
            raise ValueError(f"budget of {e['job']} differs from ceil_MiB(B + f*F) = {expected}")
        table = sums(d)
        rows = checked_jsonl(d, d / "eval" / "rows.jsonl", table)
        passes = json.loads((d / "eval" / "passes.json").read_text())
        limit = json.loads((d / "eval" / "passes.json").read_text()).get("cgroup_limit_bytes")
        for p in passes["passes"]:
            pr = [r for r in rows if int(r["pass"]) == p["pass"]]
            evals.append({"arm": e["arm"], "f": e["f"], "pass": p["pass"], "queries": len(pr),
                          "recall": sum(int(r["recall30_g1"]) for r in pr) / (30 * len(pr)),
                          "p50_ms": order_stat([r["client_ns"] for r in pr], 0.5) / 1e6,
                          "p95_ms": order_stat([r["client_ns"] for r in pr], 0.95) / 1e6,
                          "consistent": all(r["consistent"] for r in pr), "budget_mib": e.get("budget_mib"),
                          "major_faults": p.get("server_major_faults"), "read_bytes": p.get("server_read_bytes"),
                          "cgroup_peak": p.get("cgroup_peak"), "limit": limit})
    return {"study": "M-PG", "B_bytes": B_BYTES, "base_runs": base, "builds": builds, "evaluations": evals}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("study", choices=("fpg", "fpg-sens", "dpg", "dpg-rerun", "mpg"))
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--resamples", type=int, default=RESAMPLES)
    a = ap.parse_args()
    inputs, root = json.loads(a.inputs.read_text()), a.root.resolve()
    if a.study == "fpg" and (inputs.get("study") == "fpg-sens" or any(
            Path(r["dir"]).name.startswith("fpg-sens-") for r in inputs["runs"])):
        raise ValueError("sensitivity rows cannot enter confirmatory analysis")
    out = (fpg(inputs, root, a.resamples, a.study == "fpg-sens") if a.study in ("fpg", "fpg-sens") else
           dpg(inputs, root, a.resamples) if a.study in ("dpg", "dpg-rerun") else mpg(inputs, root))
    if a.study in ("dpg-rerun", "fpg-sens"):
        # Dated note of 11 December 2026: the single-cluster rerun is a descriptive sensitivity analysis; same
        # estimator, no decisions (the confirmatory cells come from the original runs).
        out["study"] = ("F-PG W2 VACUUM (descriptive sensitivity)" if a.study == "fpg-sens" else "D-PG rerun (descriptive sensitivity)")
        for r in out["comparisons"]:
            if r.get("decision") != "not run":
                r.pop("decision_before_bound_rule", None)
                r["decision"] = "descriptive"
    out.update(seed=SEED, resamples=a.resamples, inputs_sha256=hashlib.sha256(a.inputs.read_bytes()).hexdigest())
    with a.output.open("x") as f:
        json.dump(out, f, indent=1, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
