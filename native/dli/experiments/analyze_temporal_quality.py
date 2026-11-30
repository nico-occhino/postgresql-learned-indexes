"""Estimands for the PostgreSQL temporal DLI quality run (PREREGISTRATION_TEMPORAL_QUALITY.md).

``work_at`` and the paired bootstrap are ported verbatim from the Qdrant Emma-path
analysis (nico-occhino/qdrant research/dli/emma_path/analyze.py): the mean Recall@30
curve is interpolated linearly in realized work between the two measured budgets
that bracket the target, never extrapolated. tests/test_temporal_quality_analysis.py
checks that this port reproduces Qdrant's in-job result from Qdrant's own rows.

Usage after a run:
    python -m native.dli.experiments.analyze_temporal_quality RUN_DIR QUALITY_INPUTS \\
        --qdrant-rows tests/fixtures/qdrant_emma_10m_e1_rows.jsonl --out analysis.json
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np

TARGET = 0.90
RESAMPLES = 10_000
SEED = 20261120  # the Qdrant Emma-path bootstrap seed
EQUIVALENCE = (0.80, 1.25)
PENALTY_THRESHOLD = 1.5


def read_jsonl(path):
    with Path(path).open() as f:
        return [json.loads(line) for line in f if line.strip()]


def work_at(mean_r, mean_w, mean_p, target):
    """(work, plain share, status) where the mean curve first reaches target."""
    if mean_r[0] >= target:
        return None, None, "below_range"
    for j in range(1, len(mean_r)):
        if mean_r[j] >= target:
            t = (target - mean_r[j - 1]) / (mean_r[j] - mean_r[j - 1])
            w = mean_w[j - 1] + t * (mean_w[j] - mean_w[j - 1])
            p = mean_p[j - 1] + t * (mean_p[j] - mean_p[j - 1])
            return float(w), float(p / w), "ok"
    return None, None, "not_reached"


def qdrant_curve(rows, eval_set, policy):
    """(budgets, R[q,b], W[q,b], P[q,b]) from Qdrant frontier rows, as analyze.curves."""
    rows = [r for r in rows if r["set"] == eval_set and r["policy"] == policy]
    queries = sorted({r["query"] for r in rows})
    budgets = sorted({r["budget"] for r in rows})
    qi, bi = {q: i for i, q in enumerate(queries)}, {b: i for i, b in enumerate(budgets)}
    R, W, P = (np.full((len(queries), len(budgets)), np.nan) for _ in range(3))
    for r in rows:
        i, j = qi[r["query"]], bi[r["budget"]]
        assert math.isnan(R[i, j]), f"duplicate row {policy} {r['query']} {r['budget']}"
        R[i, j], W[i, j], P[i, j] = r["recall30"] / 30, r["scored_total"], r["plain_scored"]
    assert not np.isnan(R).any(), f"missing rows for {policy}"
    return budgets, R, W, P, queries


def pg_curve(work_rows, eval_set, reference):
    """Same layout from PostgreSQL work traces. ``reference[q]`` is the top-30 gold list."""
    rows = [r for r in work_rows if r["set"] == eval_set]
    queries = sorted({r["query"] for r in rows})
    budgets = sorted({r["budget"] for r in rows})
    qi, bi = {q: i for i, q in enumerate(queries)}, {b: i for i, b in enumerate(budgets)}
    R, W, P = (np.full((len(queries), len(budgets)), np.nan) for _ in range(3))
    for r in rows:
        i, j = qi[r["query"]], bi[r["budget"]]
        assert math.isnan(R[i, j]), f"duplicate PostgreSQL row {r['query']} {r['budget']}"
        gold = set(int(x) for x in reference[r["query"]][:30])
        R[i, j] = len(set(r["ids"]) & gold) / 30
        W[i, j], P[i, j] = r["scored_total"], r["plain_scored_upper_bound"]
    assert not np.isnan(R).any(), "missing PostgreSQL rows"
    return budgets, R, W, P, queries


def summary(curve, target=TARGET):
    budgets, R, W, P, _ = curve
    w, share, status = work_at(R.mean(0), W.mean(0), P.mean(0), target)
    return {"budgets": budgets, "mean_recall30": R.mean(0).round(5).tolist(),
            "mean_work": W.mean(0).round(1).tolist(), "work_at_target": w,
            "plain_share_at_target_upper_bound": share, "status": status}


def bootstrap(curve_a, curve_b, statistic, target=TARGET, resamples=RESAMPLES, seed=SEED):
    """Paired query bootstrap of statistic(W_a, W_b); both curves share query order."""
    if curve_a[4] != curve_b[4]:
        raise ValueError("paired bootstrap requires identical query indices")
    rng = np.random.default_rng(seed)
    q = curve_a[1].shape[0]
    idx = rng.integers(0, q, size=(resamples, q))
    values = []
    for row in idx:
        wa = work_at(curve_a[1][row].mean(0), curve_a[2][row].mean(0), curve_a[3][row].mean(0), target)[0]
        wb = work_at(curve_b[1][row].mean(0), curve_b[2][row].mean(0), curve_b[3][row].mean(0), target)[0]
        if wa is not None and wb is not None:
            values.append(statistic(wa, wb))
    pa = work_at(curve_a[1].mean(0), curve_a[2].mean(0), curve_a[3].mean(0), target)[0]
    pb = work_at(curve_b[1].mean(0), curve_b[2].mean(0), curve_b[3].mean(0), target)[0]
    point = statistic(pa, pb) if pa is not None and pb is not None else None
    lo, hi = (np.percentile(values, [2.5, 97.5]).tolist() if values else (None, None))
    return {"point": point, "ci95": [lo, hi], "valid_resamples": len(values), "resamples": resamples}


def decide_replication(ratio):
    """R1 rule: replicated iff the whole 95% CI lies inside the equivalence interval."""
    lo, hi = ratio["ci95"]
    if lo is None or ratio["valid_resamples"] < 0.95 * ratio["resamples"]:
        return "inconclusive"
    if EQUIVALENCE[0] <= lo and hi <= EQUIVALENCE[1]:
        return "replicated"
    if hi < EQUIVALENCE[0] or lo > EQUIVALENCE[1]:
        return "not_replicated"
    return "inconclusive"


def decide_penalty(ratio):
    """R1a rule: penalty reproduced iff the 95% CI lower bound exceeds the threshold."""
    lo, hi = ratio["ci95"]
    if lo is None or ratio["valid_resamples"] < 0.95 * ratio["resamples"]:
        return "inconclusive"
    if lo > PENALTY_THRESHOLD:
        return "supported"
    if hi < PENALTY_THRESHOLD:
        return "not_supported"
    return "inconclusive"


def recall_differences(curve_a, curve_b, resamples=RESAMPLES, seed=SEED):
    """R2: per-budget mean Recall@30 difference a - b with paired bootstrap CIs."""
    if curve_a[0] != curve_b[0] or curve_a[4] != curve_b[4]:
        raise ValueError("recall differences need identical budgets and queries")
    d = curve_a[1] - curve_b[1]
    idx = np.random.default_rng(seed).integers(0, d.shape[0], size=(resamples, d.shape[0]))
    out = []
    for j, budget in enumerate(curve_a[0]):
        means = d[idx, j].mean(1)
        out.append({"budget": budget, "difference": float(d[:, j].mean()),
                    "ci95": np.percentile(means, [2.5, 97.5]).tolist(),
                    "mean_work_a": float(curve_a[2][:, j].mean()), "mean_work_b": float(curve_b[2][:, j].mean())})
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("run", type=Path, help="run output directory with quality-*.jsonl")
    p.add_argument("inputs", type=Path, help="quality input directory (manifest, gold)")
    p.add_argument("--qdrant-rows", type=Path, required=True)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    manifest = json.loads((a.inputs / "quality_manifest.json").read_text())
    work = read_jsonl(a.run / "quality-work.jsonl")
    exact = {(r["set"], r["query"]): r["ids"] for r in read_jsonl(a.run / "quality-exact.jsonl")}
    qrows = read_jsonl(a.qdrant_rows)
    result = {"target_recall30": TARGET, "seed": SEED, "resamples": RESAMPLES,
              "equivalence_interval": EQUIVALENCE, "sets": {}}
    for cohort in manifest["cohorts"]:
        s = cohort["set"]
        n = cohort["rows"][1] - cohort["rows"][0]
        official = np.fromfile(a.inputs / cohort["gold"], "<u8").reshape(n, -1)
        pg_official = pg_curve(work, s, {i: official[i] for i in range(n)})
        pg_exact = pg_curve(work, s, {i: exact[s, i] for i in range(n)})
        qd = qdrant_curve(qrows, s, "mdn_code")
        qd_static = qdrant_curve(qrows, s, "static_flat")
        entry = {"postgresql_e1_official_gold": summary(pg_official),
                 "postgresql_e1_exact_sql": summary(pg_exact),
                 "qdrant_e1_mdn_code": summary(qd), "qdrant_e1_static_flat": summary(qd_static),
                 "pg_exact_vs_official_top30_overlap": float(np.mean(
                     [len(set(exact[s, i]) & set(int(x) for x in official[i][:30])) / 30 for i in range(n)]))}
        entry["R1a_ratio_pg_e1_over_qdrant_static_flat"] = bootstrap(pg_official, qd_static, lambda x, y: x / y)
        entry["R1a_decision"] = decide_penalty(entry["R1a_ratio_pg_e1_over_qdrant_static_flat"])
        entry["R1b_ratio_pg_e1_over_qdrant_e1"] = bootstrap(pg_official, qd, lambda x, y: x / y)
        entry["R1b_decision"] = decide_replication(entry["R1b_ratio_pg_e1_over_qdrant_e1"])
        entry["R2_recall30_difference_pg_minus_qdrant_e1"] = recall_differences(pg_official, qd)
        w = entry["postgresql_e1_official_gold"]["work_at_target"]
        entry["R3_buffer_share_upper_bound"] = (191 / w) if w else None
        result["sets"][s] = entry
    text = json.dumps(result, indent=2, allow_nan=False)
    if a.out:
        a.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
