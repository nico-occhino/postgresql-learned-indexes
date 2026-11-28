"""Validate the one W3 calibration receipt and project per-arm walltime."""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path

from native.cli.experiments.project_resources import projection
from native.cli.experiments.replication_contract import EXHAUSTIVE, GRID, require, lines, read_json

PANELS = ("mq_val", "ids_val", "ood_val")
WORKLOADS = ("W1", "W2", "W3")
ARMS = ("CLI", "CLI-I", "C-CLI")
MARGIN = 1.5


def summarize(path):
    identity = None
    batches = {}
    queries = set()
    totals = defaultdict(lambda: [0, 0.0, 0])
    done = None
    for row in lines(path):
        category = row["kind"]
        require(done is None, "unexpected record after completion")
        if category == "identity":
            require(identity is None and row["scope"] == "calibration_only" and row["seed"] == 20261202
                    and row["arm"] == "CLI" and row["b_max"] == 500 and tuple(row["panels"]) == PANELS,
                    "wrong calibration identity")
            identity = row
        elif category == "batch":
            require(identity is not None and row["batch"] == len(batches) < 3
                    and row["publication"] in ("build", "published", "noop"), "invalid calibration batch")
            require(all(math.isfinite(row[field]) and row[field] >= 0
                        for field in ("ingest_s", "maintenance_inclusive_s", "trainer_wall_s")), "invalid stage time")
            batches[row["batch"]] = row
        elif category == "query":
            b, p, pos, budget = (row[k] for k in ("batch", "panel", "position", "budget"))
            live = batches[b]["live"]
            require(p in PANELS and 0 <= pos < 64 and budget in (*GRID, EXHAUSTIVE, "exact"),
                    "outside calibration plan")
            key = (b, p, pos, budget)
            require(key not in queries, "duplicate calibration record")
            queries.add(key)
            phase = "exact" if budget == "exact" else "control" if budget == EXHAUSTIVE else "grid"
            minimum = live if phase != "grid" else min(budget, live)
            require(minimum <= row["scored"] <= live and math.isfinite(row["wall_s"]) and row["wall_s"] > 0,
                    "invalid score count or duration")
            sums = totals[(b, phase)]
            sums[0] += row["scored"]
            sums[1] += row["wall_s"]
            sums[2] += minimum
        elif category == "complete":
            done = row
        else:
            raise ValueError(f"unrecognized calibration record {category}")
    count = 3 * len(PANELS) * 64 * (len(GRID) + 2)
    require(done is not None and len(batches) == 3 and len(queries) == count
            and done["query_configurations"] == count and done["checked_queries"] == 576,
            "calibration archive is incomplete")
    rates = {}
    for phase in ("exact", "control", "grid"):
        by_batch = [totals[b, phase] for b in batches]
        rates[phase] = {"scores_per_s": sum(x[0] for x in by_batch) / sum(x[1] for x in by_batch),
                        "slowest_batch_scores_per_s": min(x[0] / x[1] for x in by_batch)}
    return {"identity": identity, "rates": rates, "batches": list(batches.values()),
            "grid_overshoot_multiplier": max(totals[b, "grid"][0] / totals[b, "grid"][2] for b in batches),
            "peak_trainer_rss_kib": max(row["trainer_peak_rss_kib"] for row in batches.values()),
            "max_mutation_maintenance_s_per_live": max(
                (x["ingest_s"] + x["maintenance_inclusive_s"]) / x["live"] for x in batches.values()),
            "complete_query_configurations": count}


def estimates(summary, plans):
    rates = {p: x["slowest_batch_scores_per_s"] for p, x in summary["rates"].items()}
    out = []
    for workload, plan in plans.items():
        work = projection(plan, workload, 24)
        estimate = (work["exact_oracle_scores"] / rates["exact"]
                    + work["native_exhaustive_scores"] / rates["control"]
                    + work["grid_scores_lower_bound"] * summary["grid_overshoot_multiplier"] / rates["grid"]
                    + sum(b["live_count"] for b in plan["batches"]) * summary["max_mutation_maintenance_s_per_live"])
        for arm in ARMS:
            out.append({"workload": workload, "seed": plan["seed"], "arm": arm, "projected_hours": estimate / 3600,
                        "request_hours_ceiled": math.ceil(MARGIN * estimate / 3600),
                        "calibrated_arm": arm == "CLI",
                        "scope": "CLI transfer proxy" if arm != "CLI" else "W3-prefix extrapolation"})
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", type=Path, required=True)
    for workload in WORKLOADS:
        p.add_argument("--" + workload.lower(), type=Path, required=True)
    args = p.parse_args()
    measured = summarize(args.receipt)
    plans = {name: read_json(getattr(args, name.lower())) for name in WORKLOADS}
    print(json.dumps({"calibration": measured, "margin": MARGIN, "walltimes": estimates(measured, plans)},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
