"""Paired first-crossing analysis of independently validated CLI arm archives."""

import argparse
from itertools import chain
from pathlib import Path

import numpy as np

from native.cli.experiments.replication_contract import Inputs, emit, lines, read_json, require, sha_file
from native.cli.experiments.validate_primary import RECEIPTS, take

DRAWS = 10000
SEED = 20261204


def interpolate(x, y, target, *, first_bound=False):
    """First observed crossing for each row of a matrix, with no extrapolation."""
    hits = x >= target
    reached = hits.any(axis=1)
    right = hits.argmax(axis=1)
    rows = np.arange(len(x))
    left = np.maximum(right - 1, 0)
    a, b = x[rows, left], x[rows, right]
    first = right == 0
    valid = reached & (~first | (a == target) | first_bound)
    fraction = np.divide(target - a, b - a, out=np.zeros_like(a), where=b != a)
    result = y[rows, left] + fraction * (y[rows, right] - y[rows, left])
    result[~valid] = np.nan
    return result, np.where(valid, right, -1), fraction


def summaries(curve):
    work, recall = curve.transpose(2, 0, 1)
    w90, bracket, fractions = interpolate(recall, work, 0.9, first_bound=True)
    r50, _, _ = interpolate(work, recall, 50_000)
    return w90, r50, bracket, fractions


def receipt(path):
    gate = read_json(path / "validation.json")
    checksums = gate.get("receipt_sha256", {})
    require(gate.get("passed") is True and set(checksums) == set(RECEIPTS), "missing independent acceptance")
    for name, wanted in checksums.items():
        require(sha_file(path / f"{name}.jsonl") == wanted, "post-validation artifact checksum mismatch")


def rows_for_windows(inputs, archives):
    """Admit independent receipts before exposing an arm's ordered rows."""
    windows = []
    for archive in archives:
        receipt(archive)
        gate = read_json(archive / "validation.json")
        actual = {k: v for k, v in gate["job"].items() if k != "window"}
        expected = {k: v for k, v in inputs.job.items() if k != "window"}
        require(actual == expected, "archive job identity differs")
        windows.append((*gate["window"], archive))
    windows.sort(key=lambda window: window[0])
    cursor = 0
    for first, last, archive in windows:
        require(first == cursor and first <= last < len(inputs.batches), "window coverage overlaps or has a gap")
        cursor = last + 1
    require(cursor == len(inputs.batches), "incomplete window coverage")
    if not inputs.fixture:
        require([[first, last] for first, last, _ in windows] == [w[:2] for w in inputs.design["windows"]],
                "archive partition differs from the registered window design")
    return chain.from_iterable(lines(archive / "rows.jsonl") for _, _, archive in windows)


def load_panel(stream, inputs, b, p):
    panel = inputs.panel(b, p)
    grid = inputs.grid_for(b, p)
    matrix = np.empty((len(panel.ids), len(grid), 2), dtype=np.float64)
    for q, qid in enumerate(panel.ids):
        key = {"batch": b, "panel": p, "position": q, "query_id": int(qid)}
        for j, budget in enumerate(inputs.budgets(b, p, q, len(panel.ids))):
            row = take(stream, **key, budget=budget)
            if budget != inputs.exhaustive:
                matrix[q, j] = (row["counters"]["scored"], row["g1"])
    return matrix


def ratio_interval(draws, total, count):
    if not count:
        return {"valid_draws": 0, "interval95": None}
    valid = np.isfinite(total).all(axis=0)
    samples = (total[1, valid] / total[0, valid] if draws == "ratio"
               else (total[1, valid] - total[0, valid]) / count)
    return {"valid_draws": int(valid.sum()),
            "interval95": np.quantile(samples, [0.025, 0.975]).tolist() if len(samples) else None}


def analyze(left_inputs, right_inputs, left, right, draws=DRAWS):
    a, b = left_inputs.job, right_inputs.job
    arms = (a["arm"], b["arm"])
    require(arms in (("CLI", "CLI-I"), ("CLI", "C-CLI")) and left_inputs.grid == right_inputs.grid
            and all(a[key] == b[key] for key in ("seed", "workload", "plan_sha256", "corpus_sha256"))
            and left_inputs.panels == right_inputs.panels and a.get("option") == b.get("option")
            and (arms[1] == "C-CLI" or a["b_max"] == b["b_max"]),
            "paired arms do not share the required plan and capacity")
    exploratory = arms[1] == "C-CLI"
    archives = ([left] if isinstance(left, Path) else left, [right] if isinstance(right, Path) else right)
    streams = [rows_for_windows(inputs, paths) for inputs, paths in zip((left_inputs, right_inputs), archives)]
    panels = left_inputs.panels
    rng = np.random.default_rng(SEED)
    batches = {p: [] for p in panels}
    totals = {p: np.zeros((2, 2, draws), dtype=np.float64) for p in panels}
    for i, _ in enumerate(left_inputs.batches):
        for panel in panels:
            grid = left_inputs.grid_for(i, panel)
            require(grid == right_inputs.grid_for(i, panel), "paired budget grids differ")
            curves = [load_panel(stream, inputs, i, panel) for stream, inputs in zip(streams, (left_inputs, right_inputs))]
            point = [summaries(curve.mean(axis=0, keepdims=True)) for curve in curves]
            labels = ("W90", "R50")
            include = bool(i or a["workload"] == "W3")
            item = {"batch": i, "eligible": include, "arms": {}}
            for arm, values in zip(arms, point):
                w90, r50, right_bracket, fraction = (float(v[0]) for v in values)
                pos = int(right_bracket)
                item["arms"][arm] = {
                    "W90": w90 if np.isfinite(w90) else None,
                    "R50": r50 if np.isfinite(r50) else None,
                    "W90_status": "not_attained" if pos < 0 else "upper_bound" if pos == 0 else "bracketed",
                    "W90_budgets": [grid[max(0, pos - 1)], grid[pos]] if pos >= 0 else None,
                    "W90_fraction": fraction if pos >= 0 else None,
                }
            selected = [include and all(np.isfinite(v[m][0]) for v in point) for m in range(2)]
            if any(selected):
                for lo in range(0, draws, 64):
                    hi = min(lo + 64, draws)
                    n = len(curves[0])
                    sample = rng.integers(0, n, size=(hi - lo, n))
                    for arm, curve in enumerate(curves):
                        boot = summaries(curve[sample].mean(axis=1))
                        for m in range(2):
                            if selected[m]:
                                totals[panel][m, arm, lo:hi] += boot[m]
            item["joint"] = dict(zip(labels, selected))
            batches[panel].append(item)
    require(all(next(s, None) is None for s in streams), "unexpected trailing paired results")
    results = {}
    for p in panels:
        data = batches[p]
        panel_result = {"batches": data}
        for m, metric in enumerate(("W90", "R50")):
            used = [x for x in data if x["joint"][metric]]
            counts = sum(row["eligible"] for row in data)
            mean = [float(np.mean([row["arms"][arm][metric] for row in used]))
                    for arm in arms] if used else None
            contrast = None if not mean else (mean[1] / mean[0] if m == 0 else mean[1] - mean[0])
            share = len(used) / counts if counts else 0
            panel_result[metric] = {
                "joint_batches": len(used), "joint_share": share, "arm_means": mean,
                "contrast": contrast, "descriptive": exploratory or share < 0.8,
                **ratio_interval("ratio" if m == 0 else "difference", totals[p][m], len(used)),
            }
        results[p] = panel_result
    return {"seed": a["seed"], "workload": a["workload"], "b_max": dict(zip(arms, (a["b_max"], b["b_max"]))),
            "exploratory": exploratory,
            "resamples": draws, "bootstrap_seed": SEED, "panels": results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("cli-inputs", "comparison-inputs", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("cli-archive", "comparison-archive"):
        p.add_argument("--" + name, type=Path, action="append", required=True)
    args = p.parse_args()
    result = analyze(Inputs(args.cli_inputs), Inputs(args.comparison_inputs), args.cli_archive, args.comparison_archive)
    with args.output.open("x") as stream:
        emit(stream, result)


if __name__ == "__main__":
    main()
