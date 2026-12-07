"""Independent A13 (100M) analysis from checksummed rows; written from PREREGISTRATION.md A13-A13.10 (with §4-§6, A2,
A3.3, A14.5 and C1), never from the peer analysis code.

    a13_independent.py --root ROOT --inputs INPUTS.json --output OUT.json [--resamples N] [--batches 5,10,15,20]

INPUTS: {"runs": [{"arm": "E1"|"DLI-best"|"HNSW"|"IVF/5"|"CLI"|"C-CLI", "dirs": ["$ROOT/.../run", ...],
          ["policy": override], ["set": "test"]}]}. An arm may span several window directories (E-2); every evaluated
batch must come from exactly one of them. A run directory's archive is its parent, whose SHA256SUMS must list each
rows file read (path relative to the archive).

Estimands (frozen). Per (arm, batch): per-query G1 recall = recall30_g1 / k (k = 30, or k_eff if present). W@0.90
under C1: first grid point with 10*S >= 9*n*k (S = summed hits); W interpolates the mean work linearly from the
previous point with fraction (0.9*n*k - S0) / (S1 - S0) clamped at 1; a crossing at the first point is an upper bound
(A2); no crossing = not attained. Latency per batch: the order statistic s[floor(0.5*n)] (A14.5 convention) of the
timed rows' elapsed_ns at the first grid point reaching 0.90, held fixed within resamples. R(X, Y) = sum_b W_X /
sum_b W_Y (= ratio of batch means) over the estimand batches {5, 10, 15, 20} attained by both (batch 0 descriptive).
Bootstrap: paired, batch-stratified query bootstrap, 10,000 resamples, seed 20261204, a new generator per comparison,
the same query draw for both arms; a resample in which a used batch is not attained by either arm is discarded whole.
95% interval: percentiles 2.5 / 97.5; Bonferroni interval at 0.05 / family size, reported.
Decisions. Family A-100M (size 1): R(DLI-best, E1) on work, "supported" if R <= 0.90 and the upper 95% bound < 1, else
"not supported" (§5.1). Family B-100M (size 4): R(DLI-best, HNSW) and R(DLI-best, IVF/5) on work and latency, §5.2:
better (CI < 0.95), worse (CI > 1.05), equivalent (CI inside [0.95, 1.05]), else inconclusive. Family CLI-100M
(size 4): R(CLI, Y) on work for Y in E1, DLI-best, IVF/5, HNSW, verdicts as Family B. A2: an upper bound on X only
keeps only "better"/"supported", on Y only keeps only "worse"/"not supported", on both keeps none; otherwise "not
decidable (upper bound)". §5.3: attainment share below 80% of eligible batches gives "descriptive". Exploratory:
R(C-CLI, CLI) on work, interval only, no decision.
Gates re-checked from the rows (§6, A13.6): completeness (every grid point x query, one grid and query set per batch,
timed rows matching work rows in recall), known answer at the exhaustive grid point (mean G1 recall >= 0.999; HNSW via
its exact rows), native equals control for DLI-best (proportional_native work == proportional work, where present),
monotone work in the knob with the A3.3 widening restart for IVF (step n -> min(2n, B), each falling query < 30).
"""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

SEED = 20261204
POLICY = {"E1": "mdn_code", "DLI-best": "proportional_native", "HNSW": "hnsw_ef", "IVF/5": "static_nprobe",
          "CLI": "cli_budget", "C-CLI": "cli_budget"}
EVALUATED = (0, 5, 10, 15, 20)
ESTIMAND = [5, 10, 15, 20]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def manifest(archive):
    out = {}
    for line in (archive / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        out[name.strip().lstrip("*").removeprefix("./")] = digest
    return out


def checked_rows(archive, path, sums):
    name = str(path.relative_to(archive))
    if name not in sums:
        raise ValueError("not checksummed: " + name)
    h = hashlib.sha256()
    out = []
    with path.open("rb") as f:
        for line in f:
            h.update(line)
            out.append(json.loads(line))
    if h.hexdigest() != sums[name]:
        raise ValueError("checksum mismatch: " + name)
    return out


def load_arm(entry, root, batches=EVALUATED):
    """{batch: {"work": {policy: {budget: {q: row}}}, "timed": {budget: {q: ns}}}}; each batch from one directory."""
    policy, panel = entry.get("policy", POLICY[entry["arm"]]), entry.get("set", "test")
    data, source = {}, {}
    for raw in entry["dirs"]:
        d = Path(raw.replace("$ROOT", str(root)))
        archive = d.parent
        sums = manifest(archive)
        for b in batches:
            rows_path = d / f"batch_{b:02d}" / "rows.jsonl"
            if not rows_path.exists():
                continue
            if b in source:
                raise ValueError(f"batch {b} of {entry['arm']} in two directories")
            source[b] = str(d)
            work = defaultdict(lambda: defaultdict(dict))
            for r in checked_rows(archive, rows_path, sums):
                if r.get("set", panel) != panel:
                    continue
                cell = work[r["policy"]][int(r["budget"])]
                q = int(r["query"])
                if q in cell:
                    raise ValueError(f"duplicate row: {entry['arm']} batch {b} {r['policy']} {r['budget']} {q}")
                cell[q] = r
            timed = defaultdict(dict)
            timed_path = d / f"batch_{b:02d}" / "timed_rows.jsonl"
            if timed_path.exists():
                for r in checked_rows(archive, timed_path, sums):
                    if r.get("set", panel) != panel or r["policy"] != policy:
                        continue
                    q = int(r["query"])
                    if q in timed[int(r["budget"])]:
                        raise ValueError("duplicate timed row")
                    timed[int(r["budget"])][q] = r
            data[b] = {"work": work, "timed": timed}
    return data, source, policy


def observe(arm, data, policy):
    """Per batch: matrices and W@0.90; plus the gate findings."""
    out, gates = {}, {"completeness": [], "known_answer": [], "native_control": [], "monotone": [],
                      "timed_equals_work": [], "widening_restarts": []}
    for b, d in sorted(data.items()):
        grid = d["work"].get(policy)
        if not grid:
            gates["completeness"].append([b, "no rows for policy " + policy])
            out[b] = None
            continue
        knobs = sorted(grid)
        ids = sorted(grid[knobs[0]])
        if any(sorted(grid[k]) != ids for k in knobs):
            gates["completeness"].append([b, "unpaired query grid"])
            out[b] = None
            continue
        ks = {int(grid[k][q].get("k_eff", 30)) for k in knobs for q in ids}
        if len(ks) != 1:
            raise ValueError("k varies within a batch")
        k = ks.pop()
        hits = np.array([[int(grid[kn][q]["recall30_g1"]) for q in ids] for kn in knobs], dtype=np.int64)
        work = np.array([[float(grid[kn][q]["scored_total"]) for q in ids] for kn in knobs], dtype=np.float64)
        n = len(ids)
        # Known answer (§6.4): the exhaustive grid point, or HNSW's exact rows.
        if arm == "HNSW":
            exact = d["work"].get("hnsw_exact")
            if not exact:
                gates["known_answer"].append([b, "no hnsw_exact rows"])
            else:
                ex = [int(r["recall30_g1"]) for rows in exact.values() for r in rows.values()]
                if len(ex) != n or 1000 * sum(ex) < 999 * n * k:
                    gates["known_answer"].append([b, "exact search below 0.999", sum(ex) / (len(ex) * k)])
        elif 1000 * int(hits[-1].sum()) < 999 * n * k:
            gates["known_answer"].append([b, knobs[-1], int(hits[-1].sum()) / (n * k)])
        # Native equals control (§6.5), where the control rows exist.
        if arm == "DLI-best" and "proportional" in d["work"]:
            ctrl = d["work"]["proportional"]
            for kn in knobs:
                for q in ids:
                    if int(ctrl[kn][q]["scored_total"]) != int(grid[kn][q]["scored_total"]):
                        gates["native_control"].append([b, kn, q])
        # Monotone work (§6.6, A3.3).
        means = work.mean(axis=1)
        for i in range(len(knobs) - 1):
            if means[i + 1] >= means[i]:
                continue
            falling = work[i] - work[i + 1]
            restart = (arm == "IVF/5" and knobs[i + 1] == min(2 * knobs[i], knobs[-1])
                       and bool(np.all(falling[falling > 0] < 30)))
            (gates["widening_restarts"] if restart else gates["monotone"]).append([b, knobs[i], knobs[i + 1]])
        # Timed rows match the work rows (A13.6 "timed = work rows").
        timed = d["timed"]
        if timed:
            for kn in knobs:
                if sorted(timed.get(kn, {})) != ids:
                    gates["timed_equals_work"].append([b, kn, "query set"])
                    break
                if any(int(timed[kn][q]["recall30_g1"]) != int(grid[kn][q]["recall30_g1"]) for q in ids):
                    gates["timed_equals_work"].append([b, kn, "recall"])
            lat = np.array([[float(timed[kn][q]["elapsed_ns"]) for q in ids] for kn in knobs])
        else:
            gates["timed_equals_work"].append([b, "no timed rows"])
            lat = None
        W, idx, upper = w090(hits.sum(axis=1), means, n, k)
        L = percentile(lat[idx], 0.5) if (lat is not None and idx is not None) else None
        out[b] = {"ids": ids, "k": k, "knobs": knobs, "hits": hits, "work": work, "lat": lat, "W": W, "idx": idx,
                  "upper": upper, "L": L}
    passed = not any(gates[g] for g in ("completeness", "known_answer", "native_control", "monotone",
                                        "timed_equals_work"))
    return out, {"pass": passed, **{g: v[:50] for g, v in gates.items()},
                 "counts": {g: len(v) for g, v in gates.items()}}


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


def percentile(values, p):
    """Order statistic s[floor(p * n)] of the sorted values (A14.5)."""
    s = np.sort(np.asarray(values, dtype=np.float64))
    return float(s[int(np.floor(p * len(s)))])


def decide(rule, ci):
    if rule == "A":
        return "supported" if ci["point"] <= 0.90 and ci["ci95"][1] < 1 else "not supported"
    lo, hi = ci["ci95"]
    return ("better" if hi < 0.95 else "worse" if lo > 1.05 else
            "equivalent" if lo >= 0.95 and hi <= 1.05 else "inconclusive")


def bound_rule(decision, ux, uy):
    if ux and uy:
        return "not decidable (upper bound)"
    if ux and decision not in ("better", "supported"):
        return "not decidable (upper bound)"
    if uy and decision not in ("worse", "not supported"):
        return "not decidable (upper bound)"
    return decision


def compare(x, y, metric, resamples, family_size, rule, batches=ESTIMAND):
    eligible = [b for b in batches if x.get(b) is not None and y.get(b) is not None]
    used = [b for b in eligible if x[b]["W"] is not None and y[b]["W"] is not None]
    if not used:
        return {"R": None, "decision": "not attained", "attained": 0, "eligible": len(eligible)}
    for b in used:
        if x[b]["ids"] != y[b]["ids"]:
            raise ValueError("query pairing differs between arms")
        if metric == "latency" and (x[b]["L"] is None or y[b]["L"] is None):
            raise ValueError("latency missing at an attained batch")
    key = "W" if metric == "work" else "L"
    R = sum(x[b][key] for b in used) / sum(y[b][key] for b in used)
    rng = np.random.default_rng(SEED)
    vals, rejected = [], 0
    for _ in range(resamples):
        nx = ny = 0.0
        for b in used:
            n = len(x[b]["ids"])
            z = rng.integers(0, n, n)
            if metric == "work":
                vx = w090(x[b]["hits"][:, z].sum(axis=1), x[b]["work"][:, z].mean(axis=1), n, x[b]["k"])[0]
                vy = w090(y[b]["hits"][:, z].sum(axis=1), y[b]["work"][:, z].mean(axis=1), n, y[b]["k"])[0]
                if vx is None or vy is None:
                    rejected += 1
                    break
            else:  # the latency grid point is held fixed within resamples
                vx = percentile(x[b]["lat"][x[b]["idx"]][z], 0.5)
                vy = percentile(y[b]["lat"][y[b]["idx"]][z], 0.5)
            nx += vx
            ny += vy
        else:
            vals.append(nx / ny)
    ci = np.percentile(vals, [2.5, 97.5]).tolist()
    level = 0.05 / family_size
    bon = np.percentile(vals, [100 * level / 2, 100 * (1 - level / 2)]).tolist()
    ux = [b for b in used if x[b]["upper"]]
    uy = [b for b in used if y[b]["upper"]]
    result = {"R": R, "ci95": ci, "ci_bonferroni": bon, "attained": len(used), "eligible": len(eligible),
              "batches": used, "resamples_rejected": rejected, "upper_bound_x": ux, "upper_bound_y": uy,
              "per_batch": {str(b): {"X": x[b][key], "Y": y[b][key]} for b in used}}
    if rule is None:
        result["decision"] = "exploratory (no decision)"
        return result
    before = decide(rule, {"point": R, "ci95": ci})
    decision = bound_rule(before, ux, uy)
    if len(used) / len(eligible) < 0.8:
        decision = "descriptive (attainment below 80%)"
    result.update(decision=decision, decision_before_bound_rule=before)
    return result


COMPARISONS = [  # (family, size, rule, X, Y, metric)
    ("A-100M", 1, "A", "DLI-best", "E1", "work"),
    ("B-100M", 4, "B", "DLI-best", "HNSW", "work"),
    ("B-100M", 4, "B", "DLI-best", "HNSW", "latency"),
    ("B-100M", 4, "B", "DLI-best", "IVF/5", "work"),
    ("B-100M", 4, "B", "DLI-best", "IVF/5", "latency"),
    ("CLI-100M", 4, "B", "CLI", "E1", "work"),
    ("CLI-100M", 4, "B", "CLI", "DLI-best", "work"),
    ("CLI-100M", 4, "B", "CLI", "IVF/5", "work"),
    ("CLI-100M", 4, "B", "CLI", "HNSW", "work"),
    ("exploratory", 1, None, "C-CLI", "CLI", "work"),
]


def analyze(inputs, root, resamples, batches=ESTIMAND):
    obs, gates, sources = {}, {}, {}
    for entry in inputs["runs"]:
        data, source, policy = load_arm(entry, root, tuple(sorted({0, *batches})))
        obs[entry["arm"]], gates[entry["arm"]] = observe(entry["arm"], data, policy)
        sources[entry["arm"]] = {str(b): s for b, s in sorted(source.items())}
    rows = []
    for family, size, rule, X, Y, metric in COMPARISONS:
        if X not in obs or Y not in obs:
            rows.append({"family": family, "X": X, "Y": Y, "metric": metric, "decision": "not run"})
            continue
        result = compare(obs[X], obs[Y], metric, resamples, size, rule, batches)
        if rule is not None and not (gates[X]["pass"] and gates[Y]["pass"]):
            result["decision_ungated"], result["decision"] = result["decision"], "failed gate"
        rows.append({"family": family, "family_size": size, "X": X, "Y": Y, "metric": metric, **result})
    per_arm = {arm: {str(b): (None if o is None else {"W": o["W"], "upper": o["upper"], "L_ns": o["L"],
                                                      "grid_point": None if o["idx"] is None else o["knobs"][o["idx"]],
                                                      "n": len(o["ids"])})
                     for b, o in sorted(v.items())} for arm, v in obs.items()}
    return {"seed": SEED, "resamples": resamples, "estimand_batches": batches, "gates": gates, "sources": sources,
            "per_arm": per_arm, "comparisons": rows}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--resamples", type=int, default=10000)
    ap.add_argument("--batches", default=",".join(map(str, ESTIMAND)),
                    help="estimand batches (A13: 5,10,15,20; the 1M format check uses 1..20)")
    ap.add_argument("--expect-inputs-sha256", default=None)
    a = ap.parse_args()
    if a.expect_inputs_sha256 and sha256(a.inputs) != a.expect_inputs_sha256:
        raise ValueError("input list hash differs from the request")
    batches = [int(x) for x in a.batches.split(",")]
    out = analyze(json.loads(a.inputs.read_text()), a.root.resolve(), a.resamples, batches)
    out["inputs_sha256"] = sha256(a.inputs)
    with a.output.open("x") as f:
        json.dump(out, f, indent=1, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
