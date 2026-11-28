"""Count compulsory scoring work from plan ledgers, without opening query files."""

import argparse
import json
from pathlib import Path

from native.cli.experiments.replication_contract import GRID, WORKLOADS, read_json, require


def projection(plan, workload, hours):
    scenario, batches, panels = WORKLOADS[workload]
    claims = plan["batches"]
    require(plan["scenario"] == scenario and len(claims) == batches and hours > 0,
            "incorrect workload profile or time allowance")
    exhaustive = 0
    grid_floor = 0
    search_requests = 0
    for batch in claims:
        queries = sum(batch["sets"][panel]["n"] for panel in panels)
        require(queries == 1000 * len(panels), "expected full panel shapes")
        live = batch["live_count"]
        exhaustive += live * queries
        grid_floor += queries * sum(min(n, live) for n in GRID)
        search_requests += queries * (2 + len(GRID))
    scores = 2 * exhaustive + grid_floor
    return {
        "plan_seed": plan["seed"], "workload": workload, "hours": hours,
        "all_query_budget_requests": search_requests, "exact_oracle_scores": exhaustive,
        "native_exhaustive_scores": exhaustive, "grid_scores_lower_bound": grid_floor,
        "total_scores_lower_bound": scores,
        "minimum_average_scores_per_second": scores / (hours * 3600),
        "excludes": ["ingestion", "training", "whole-bucket overshoot", "planning", "startup", "I/O", "validation"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workload", choices=WORKLOADS)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--hours", type=float, default=24.0)
    args = parser.parse_args()
    print(json.dumps(projection(read_json(args.ledger), args.workload, args.hours), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
