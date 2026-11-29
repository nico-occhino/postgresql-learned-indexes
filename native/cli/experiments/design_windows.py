"""Plan CLI windows from checksum-verified validation curves and ledgers."""

import argparse
from collections import defaultdict
import heapq
import json
import math
from pathlib import Path

from native.cli.experiments.replication_contract import EXHAUSTIVE, GRID, WORKLOADS, lines, read_json, require, sha_file

ARMS = {"W1": ("CLI", "C-CLI"), "W2": ("CLI", "CLI-I", "C-CLI"), "W3": ("CLI", "CLI-I", "C-CLI")}
PANELS = {"A": ("mq", "ids", "ood"), "B": ("mq",)}
MARGIN, SLOWDOWN, CAP = 1.5, 2, 24


def pilot_curve(path):
    sums = defaultdict(lambda: defaultdict(lambda: [0, 0, set()]))
    for row in lines(path):
        panel = row["set"].removesuffix("_val")
        panel = "test" if panel == "val" else panel
        key = (row["batch"], panel)
        budget, pos = row["budget"], row["query"]
        require(budget in (*GRID, EXHAUSTIVE) and 0 <= pos < 64 and 0 <= row["recall30_g1"] <= 30,
                "unexpected pilot tuple")
        cell = sums[key][budget]
        require(pos not in cell[2], "duplicate pilot query")
        cell[2].add(pos)
        cell[0] += row["recall30_g1"]
        cell[1] += row["scored"]
    require(all(set(curve) == set((*GRID, EXHAUSTIVE)) and all(len(cell[2]) == 64 for cell in curve.values())
                for curve in sums.values()), "incomplete pilot curve")
    return sums


def brackets(curve):
    """One registered point beyond each side of both pilot brackets."""
    chosen = set()
    for column, target in ((0, 27), (1, 50_000)):
        at = next((i for i, budget in enumerate(GRID) if curve[budget][column] >= 64 * target), None)
        if at is None:
            if column == 0:
                # Exhaustive may be the only upper point. It is audit-only
                # in the replication, so a finite-grid miss remains censored.
                chosen.update(GRID[-2:])
        else:
            chosen.update(GRID[max(0, at - 2):at + 2])
    return chosen


def partition(query, replay):
    end = 0
    windows = []
    while end < len(query):
        first = end
        best = None
        for last in range(first, len(query)):
            hours = (sum(replay[:last + 1]) + sum(query[first:last + 1])) / 3600
            wanted = math.ceil(MARGIN * hours)
            if wanted > CAP:
                break
            best = [first, last, wanted]
        require(best is not None, f"batch {first} cannot fit a window")
        windows.append(best)
        end = best[1] + 1
    return windows


def design(ledgers, curves, evidence):
    c = evidence["calibration"]
    rates = {phase: values["slowest_batch_scores_per_s"] / SLOWDOWN for phase, values in c["rates"].items()}
    out = {}
    for option, panels in PANELS.items():
        totals, workloads = [], {}
        for w, arms in ARMS.items():
            plan = ledgers[w]
            names = panels if w == "W3" else ("test",)
            grids, query, replay, audit_full, audit_sample = {}, [], [], 0, 0
            for row in plan["batches"]:
                b, live = row["index"], row["live_count"]
                grids[str(b)] = {}
                seconds = 0
                for panel in names:
                    points = sorted(brackets(curves["CLI", w][b, panel]) |
                                    brackets(curves["C-CLI", w][b, panel]))
                    grids[str(b)][panel] = points
                    n = row["sets"][panel]["n"]
                    actual_grid = sum(min(v, live) for v in points) * c["grid_overshoot_multiplier"]
                    seconds += n * (live / rates["exact"] + actual_grid / rates["grid"])
                    seconds += min(n, 32) * live / rates["control"]
                    audit_full += n * live
                    audit_sample += min(n, 32) * live
                query.append(seconds)
                replay.append(SLOWDOWN * live * c["max_mutation_maintenance_s_per_live"])
            windows = partition(query, replay)
            totals.extend([h for _, _, h in windows] * len(arms))
            workloads[w] = dict(arms=arms, panels=names, windows=windows, grids=grids,
                                exhaustive_scores_saved=(audit_full - audit_sample) * len(arms),
                                exhaustive_margin_hours_saved=MARGIN * (audit_full - audit_sample)
                                * len(arms) / rates["control"] / 3600)
        slots = [0] * 8
        for hours in sorted(totals, reverse=True):
            heapq.heapreplace(slots, slots[0] + hours)
        out[option] = dict(workloads=workloads, jobs=len(totals), node_hours=sum(totals),
                           cpu_hours=8 * sum(totals), eight_slot_hours=max(slots))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ledgers", type=Path, required=True)
    p.add_argument("--mlp", type=Path, required=True)
    p.add_argument("--centroid", type=Path, required=True)
    p.add_argument("--evidence", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    evidence = read_json(a.evidence)
    ledgers, curves, hashes = {}, {}, {}
    for workload in ARMS:
        wanted = evidence["ledgers"]["20261201"][workload]
        ledger = a.ledgers / f"{workload}-20261201" / "plan.json"
        require(sha_file(ledger) == wanted, "primary ledger checksum mismatch")
        ledgers[workload] = read_json(ledger)
        for arm, root in (("CLI", a.mlp), ("C-CLI", a.centroid)):
            (folder,) = root.glob(f"*{workload}*bmax500*")
            file = folder / "rows.jsonl"
            digest = sha_file(file)
            require(any(line.split()[0] == digest and line.split()[-1].endswith("rows.jsonl")
                        for line in (folder / "SHA256SUMS").read_text().splitlines()), "pilot checksum mismatch")
            hashes[f"{arm}/{workload}"] = digest
            curves[arm, workload] = pilot_curve(file)
    options = design(ledgers, curves, evidence)
    a.output.write_text(json.dumps({"seed": 20261201, "audit_per_panel": 32, "margin": MARGIN,
                                   "slowdown": SLOWDOWN, "pilot_rows_sha256": hashes,
                                   "ledgers": evidence["ledgers"]["20261201"], "options": options},
                                  indent=2, sort_keys=True) + "\n")
    for name, option in options.items():
        print(name, {k: v for k, v in option.items() if k != "workloads"})
        for w, one in option["workloads"].items():
            print(w, one["windows"], round(one["exhaustive_margin_hours_saved"], 2))


if __name__ == "__main__":
    main()
