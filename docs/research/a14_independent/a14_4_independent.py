"""Independent A14.4 (Family F-CLI) from checksummed rows; never reads the peer analysis.

    a14_4_independent.py --root ROOT --cli a14_4_inputs.json --dli a10_inputs.json --output OUT.json [--resamples N]

Frozen A14.4: R(arm, DLI-best) on work for arm in {CLI, C-CLI} at the 11 A10.1 cells (W1 s = 1, 0.3, 0.1, 0.03, 0.01,
0.003; W2 without 0.003); family size 22; §5.2 rule with A2; batches 1-20. Per (set, batch): per-query recall =
recall30_g1 / k_eff (k_eff constant within the set and batch; k_eff = 0 batches dropped); query-range parts merged.
W@0.90 under C1: first grid point with 10*S >= 9*n*k (S = summed hits), linear interpolation of mean work with the
fraction from integer hit sums, clamped at 1; a first-point crossing is an upper bound. R = sum_b W_X / sum_b W_Y over
batches attained by both. Paired, batch-stratified query bootstrap, 10,000 resamples, seed 20261204, a new generator
per comparison; a resample in which any used batch is not attained by either arm is discarded whole. Decision from the
ordinary 95% interval (better < 0.95 < ... < 1.05 < worse; equivalent inside [0.95, 1.05]); Bonferroni interval at
0.05/22 reported. A2: an upper bound on X makes R an upper bound, on Y a lower bound; a bound that can't support the
decision gives "not decidable (upper bound)"; attainment below 80% of batches gives "descriptive".
A10.8 gate per arm: a drop in batch-mean work from one grid point to the next must, for every query whose work
dropped, coincide with a higher exact-member share or a widening at the lower knob (filtered sets); at s = 1 no drop.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

CLI_SHA = "547df98117bf5c4d0b1ceacd85b87d74cdc30a82dcc6a25218f63022e8d1dedb"
DLI_SHA = "3f4d50c463bb29175f644ef7dd1d1478bfdba6ed9d226ca5146099a44cce7300"
POLICY = {"CLI": "cli_budget", "C-CLI": "cli_budget", "DLI-best": "proportional_native"}
SEED, FAMILY_SIZE = 20261204, 22
CELLS = [("W1", s) for s in ("1", "0.3", "0.1", "0.03", "0.01", "0.003")] + \
        [("W2", s) for s in ("1", "0.3", "0.1", "0.03", "0.01")]
BATCHES = list(range(1, 21))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def manifest(archive):
    return {l.split(maxsplit=1)[1].strip().removeprefix("./"): l.split(maxsplit=1)[0]
            for l in (archive / "SHA256SUMS").read_text().splitlines()}


def checked_rows(archive, path, sums):
    name = str(path.relative_to(archive))
    if name not in sums:
        raise ValueError("not checksummed: " + name)
    h = hashlib.sha256()
    with path.open("rb") as f:
        for line in f:
            h.update(line)
            yield json.loads(line)
    if h.hexdigest() != sums[name]:
        raise ValueError("checksum mismatch: " + name)


def load(parts, root):
    """{(set, batch): {budget: {query: row}}} merged over parts; every query appears once."""
    data = defaultdict(lambda: defaultdict(dict))
    for p in parts:
        d = Path(p["path"].replace("$ROOT", str(root)))
        archive = d.parent
        sums = manifest(archive)
        sets = set(p["sets"]) if "sets" in p else {p["set"]}
        lo, hi = (int(x) for x in p["queries"].split(":")) if p.get("queries") else (0, 1000)
        for b in range(0, 21):
            path = d / f"batch_{b:02d}" / "rows.jsonl"
            for r in checked_rows(archive, path, sums):
                if r["set"] not in sets or r["policy"] != POLICY[p["arm"]]:
                    continue
                q = int(r["query"])
                if not lo <= q < hi:
                    raise ValueError("row outside the part's query range")
                cell = data[(r["set"], b)][int(r["budget"])]
                if q in cell:
                    raise ValueError("duplicate query across parts")
                cell[q] = {"hits": int(r["recall30_g1"]), "k": int(r["k_eff"]), "work": int(r["scored_total"]),
                           "route": r.get("filtered_route")}
    return data


def gate(data, s1_names):
    failures, transitions = [], 0
    for (name, b), grid in data.items():
        knobs = sorted(grid)
        ids = sorted(grid[knobs[0]])
        for i in range(len(knobs) - 1):
            lo, hi = grid[knobs[i]], grid[knobs[i + 1]]
            if sum(hi[q]["work"] for q in ids) >= sum(lo[q]["work"] for q in ids):
                continue
            transitions += 1
            for q in ids:
                if hi[q]["work"] >= lo[q]["work"]:
                    continue
                if name in s1_names:
                    failures.append([name, b, knobs[i], q, "drop at s = 1"])
                    continue
                r0, r1 = lo[q]["route"], hi[q]["route"]
                share = lambda r: r["exact_members"] / (r["widenings"] + 1)  # noqa: E731
                if not (share(r1) > share(r0) or r0["widenings"] > 0):
                    failures.append([name, b, knobs[i], q, "unexplained drop"])
    return {"pass": not failures, "falling_transitions": transitions, "failures": failures[:50],
            "failure_count": len(failures)}


def matrices(grid):
    knobs = sorted(grid)
    ids = sorted(grid[knobs[0]])
    for k in knobs:
        if sorted(grid[k]) != ids:
            raise ValueError("unpaired query grid")
    ks = {grid[k][q]["k"] for k in knobs for q in ids}
    if len(ks) != 1:
        raise ValueError("k_eff varies within a set and batch")
    k_eff = ks.pop()
    hits = np.array([[grid[k][q]["hits"] for q in ids] for k in knobs], dtype=np.int64)
    work = np.array([[grid[k][q]["work"] for q in ids] for k in knobs], dtype=np.float64)
    return ids, k_eff, knobs, hits, work


def w090(hits_sum, work_mean, n, k):
    """C1 crossing on summed integer hits: (W, index, upper_bound) or (None, None, False)."""
    target = 9 * n * k
    for i in range(len(hits_sum)):
        if 10 * hits_sum[i] >= target:
            if i == 0:
                return float(work_mean[0]), 0, True
            s0, s1 = hits_sum[i - 1], hits_sum[i]
            t = min(1.0, (0.9 * n * k - s0) / (s1 - s0))
            return float(work_mean[i - 1] + t * (work_mean[i] - work_mean[i - 1])), i, False
    return None, None, False


def observe(data, name):
    out = {}
    for b in BATCHES:
        ids, k, knobs, hits, work = matrices(data[(name, b)])
        if k == 0:
            out[b] = None
            continue
        W, idx, upper = w090(hits.sum(axis=1), work.mean(axis=1), len(ids), k)
        out[b] = {"ids": ids, "k": k, "hits": hits, "work": work, "W": W, "idx": idx, "upper": upper,
                  "knobs": knobs}
    return out


def compare(x, y, resamples):
    common = [b for b in BATCHES if x[b] is not None and y[b] is not None]
    used = [b for b in common if x[b]["W"] is not None and y[b]["W"] is not None]
    if not used:
        return {"R": None, "decision": "not attained", "attained": 0}
    for b in used:
        if x[b]["ids"] != y[b]["ids"] or x[b]["k"] != y[b]["k"]:
            raise ValueError("query pairing or k_eff differs between arms")
    R = sum(x[b]["W"] for b in used) / sum(y[b]["W"] for b in used)
    rng = np.random.default_rng(SEED)
    vals, rejected = [], 0
    for _ in range(resamples):
        nx = ny = 0.0
        for b in used:
            n = len(x[b]["ids"])
            z = rng.integers(0, n, n)
            wx = w090(x[b]["hits"][:, z].sum(axis=1), x[b]["work"][:, z].mean(axis=1), n, x[b]["k"])[0]
            wy = w090(y[b]["hits"][:, z].sum(axis=1), y[b]["work"][:, z].mean(axis=1), n, y[b]["k"])[0]
            if wx is None or wy is None:
                rejected += 1
                break
            nx += wx
            ny += wy
        else:
            vals.append(nx / ny)
    ci = np.percentile(vals, [2.5, 97.5]).tolist()
    level = 0.05 / FAMILY_SIZE
    bon = np.percentile(vals, [100 * level / 2, 100 * (1 - level / 2)]).tolist()
    decision = ("better" if ci[1] < 0.95 else "worse" if ci[0] > 1.05 else
                "equivalent" if ci[0] >= 0.95 and ci[1] <= 1.05 else "inconclusive")
    before = decision
    ux = [b for b in used if x[b]["upper"]]
    uy = [b for b in used if y[b]["upper"]]
    if (ux and uy) or (ux and decision != "better") or (uy and decision != "worse"):
        decision = "not decidable (upper bound)"
    if len(used) / len(common) < 0.8:
        decision = "descriptive (attainment below 80%)"
    return {"R": R, "ci95": ci, "ci_bonferroni": bon, "decision": decision, "decision_before_bound_rule": before,
            "attained": len(used), "eligible": len(common), "batches": used, "resamples_rejected": rejected,
            "upper_bound_x": ux, "upper_bound_y": uy,
            "per_batch": {str(b): {"X": x[b]["W"], "Y": y[b]["W"]} for b in used}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--cli", type=Path, required=True)
    ap.add_argument("--dli", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--resamples", type=int, default=10000)
    a = ap.parse_args()
    if sha256(a.cli) != CLI_SHA or sha256(a.dli) != DLI_SHA:
        raise ValueError("input list hash differs from the request")
    root = a.root.resolve()
    cli_parts = json.loads(a.cli.read_text())["runs"]
    if any(p.get("admission") != "A10.8 gates passed" for p in cli_parts):
        raise ValueError("unadmitted CLI part")
    dli_parts = [r for r in json.loads(a.dli.read_text())["runs"] if r["arm"] == "DLI-best"]
    loaded, gates = {}, {}
    for W in ("W1", "W2"):
        for arm in ("CLI", "C-CLI", "DLI-best"):
            parts = [p for p in (dli_parts if arm == "DLI-best" else cli_parts)
                     if p["workload"] == W and p["arm"] == arm]
            loaded[(W, arm)] = load(parts, root)
            gates[f"{W}/{arm}"] = gate(loaded[(W, arm)], {"test_ind_1"})
            print("loaded", W, arm, gates[f"{W}/{arm}"]["pass"], flush=True)
    rows = []
    for arm in ("CLI", "C-CLI"):
        for W, s in CELLS:
            name = "test_ind_" + s
            x, y = observe(loaded[(W, arm)], name), observe(loaded[(W, "DLI-best")], name)
            result = compare(x, y, a.resamples)
            if not (gates[f"{W}/{arm}"]["pass"] and gates[f"{W}/DLI-best"]["pass"]):
                result["decision_unlabelled"], result["decision"] = result["decision"], "failed work gate"
            rows.append({"X": arm, "Y": "DLI-best", "workload": W, "set": name, "metric": "work",
                         "family": "F-CLI", "family_size": FAMILY_SIZE, **result})
            print(arm, W, s, result.get("R"), result["decision"], flush=True)
    out = {"inputs": {"cli": CLI_SHA, "dli": DLI_SHA}, "seed": SEED, "resamples": a.resamples, "gates": gates,
           "comparisons": rows}
    with a.output.open("x") as f:
        json.dump(out, f, indent=1, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
