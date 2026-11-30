"""Repartition frozen W3 test windows using observed slow-host phase envelopes."""

import argparse
import hashlib
import json
import math
from pathlib import Path

MARGIN = 1.5
CAP = 24
ZENON_FACTOR = 2


def read(path):
    return json.loads(path.read_text())


def pin(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def host_factor(job):
    # The arm's W3 observation comes from adan or haldan. For the
    # unobserved slow-host W3 placement, charge twice the measured rate.
    # W1/W2 zenon measurements already include their actual host speed.
    return ZENON_FACTOR if job["job"]["workload"] == "W3" else 1


def rates(jobs):
    residual = [host_factor(job) * job["residual_seconds"]
                / sum(b["exact_scores"] for b in job["batches"].values()) for job in jobs]
    # These are seconds per unit of work, so the maximum is the slowest.
    return {"residual_s_per_exact_score": max(residual),
            **{phase + "_s_per_score": max(host_factor(j) * b[phase + "_s"] / b[phase + "_scores"]
                                          for j in jobs for b in j["batches"].values() if b[phase + "_scores"])
               for phase in ("grid", "audit")},
            "replay_s_per_live_row": max(host_factor(j) * b["replay_s"] / b["live"]
                                         for j in jobs for b in j["batches"].values())}


def compute(source, design):
    w = design["options"]["A"]["workloads"]["W3"]
    plan = source["w3_plan"]
    if [row["index"] for row in plan] != list(range(20)):
        raise ValueError("W3 ledger must cover all frozen batches")
    out = {}
    for arm in w["arms"]:
        jobs = [j for j in source["jobs"].values() if j["job"]["arm"] == arm]
        first, = [j for j in jobs if j["job"]["workload"] == "W3"]
        if first["job"]["window"] != [0, 8]:
            raise ValueError("missing complete first W3 window")
        envelope = rates(jobs)
        # Soft budgets may overshoot when the final bucket is entered.
        # The maximum aggregate ratio in the actual W3 run sizes future work.
        def nominal(row):
            return sum(n * sum(min(g, row["live_count"]) for g in w["grids"][str(row["index"])][p])
                       for p, n in row["queries"].items())

        overshoot = max(1.0, *(first["batches"][str(b)]["grid_scores"] / nominal(plan[b]) for b in range(9)))
        stage_seconds = []
        replay_seconds = []
        for row in plan:
            n = row["live_count"]
            exact = n * sum(row["queries"].values())
            audit = n * sum(min(v, design["audit_per_panel"]) for v in row["queries"].values())
            stage_seconds.append(exact * envelope["residual_s_per_exact_score"]
                                 + nominal(row) * overshoot * envelope["grid_s_per_score"]
                                 + audit * envelope["audit_s_per_score"])
            replay_seconds.append(n * envelope["replay_s_per_live_row"])

        def estimate(first, last):
            return (sum(replay_seconds[:last + 1]) + sum(stage_seconds[first:last + 1])) / 3600

        windows = [w["windows"][0]]
        split = []
        original = []
        for first, end, _ in w["windows"][1:]:
            hours = estimate(first, end)
            original.append({"window": [first, end], "projected_hours": hours,
                             "request_with_margin_hours": math.ceil(MARGIN * hours)})
            while first <= end:
                fits = [(last, estimate(first, last)) for last in range(first, end + 1)
                        if math.ceil(MARGIN * estimate(first, last)) <= CAP]
                if not fits:
                    raise ValueError(f"{arm} batch {first} cannot fit a 24 h request")
                last, hours = fits[-1]
                request = math.ceil(MARGIN * hours)
                windows.append([first, last, request])
                split.append({"window": [first, last], "projected_hours": hours, "request_hours": request})
                first = last + 1
        out[arm] = {"rates": envelope, "overshoot": overshoot, "windows": windows,
                    "original": original, "remaining": split,
                    "timing_sources": {key: {"host": j["host"], "factor": host_factor(j),
                                            "archive_manifest_sha256": j["archive_manifest_sha256"]}
                                       for key, j in source["jobs"].items() if j in jobs}}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observation", type=Path)
    parser.add_argument("options", type=Path)
    args = parser.parse_args()
    report = {"option": "A", "workload": "W3", "seed": 20261201, "margin": MARGIN,
              "zenon_factor": ZENON_FACTOR, "observations_sha256": pin(args.observation),
              "options_sha256": pin(args.options), "arms": compute(read(args.observation), read(args.options))}
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
