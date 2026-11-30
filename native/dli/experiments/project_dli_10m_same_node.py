"""Project the frozen 10.12M job from accepted R3 evidence without submitting."""
import argparse
import hashlib
import json
import math
from pathlib import Path

TOTAL = 10_120_191
INSERT_ROWS = 45_000
FINAL_QUERIES = 288
CAP_H = 40
IVF_BUILD_LISTS = 3_182
R3_LISTS = 100
PROBES = (1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024)
EF = (30, 40, 60, 80, 120, 200, 400, 800, 1000)


def hours(seconds):
    return seconds / 3600


def sweep(curve, effort, factor):
    measured = dict(zip(curve["grid"], curve["mean_ms"], strict=True))
    last = max(measured)
    # Beyond the measured effort grid, scale the last measured mean
    # linearly. factor includes population sensitivity and warm-up.
    return hours(sum(measured.get(k, measured[last] * k / last)
                     for k in effort) * factor * FINAL_QUERIES / 1000)


def project(one_m, earlier):
    rows = one_m["batches"]
    if [r["batch"] for r in rows] != list(range(21)) or rows[-1]["ledger"]["e1"]["live_count"] != 1_000_000:
        raise ValueError("all 21 frozen snapshots and the final 1M ledger are required")
    if earlier["lists"] != 548:
        raise ValueError("unexpected independent IVFFlat anchor")
    early = rows[0]["ledger"]["ivfflat"]["build_seconds"]
    # The 548-list verification stores its operations in its nested report.
    def builds(value):
        if isinstance(value, dict):
            if value.get("operation") == "initial_build":
                yield value["ms"] / 1000
            for child in value.values():
                yield from builds(child)
        elif isinstance(value, list):
            for child in value:
                yield from builds(child)

    legacy, = list(builds(earlier))
    samples = 50 * IVF_BUILD_LISTS
    ratio = TOTAL / INSERT_ROWS
    hnsw_log = math.log(TOTAL) / math.log(1_000_000)
    n_per_list_ratio = (TOTAL / IVF_BUILD_LISTS) / (1_000_000 / R3_LISTS)
    rates = {}
    for name in ("e1", "ivfflat", "hnsw", "hnsw_m4"):
        rates[name] = {"final_s_per_45k":rows[-1]["ledger"][name]["maintenance_and_build_s"],
                       "late_max_s_per_45k":max(r["ledger"][name]["maintenance_and_build_s"] for r in rows[-3:])}
    training = {
        "from_r3_hours": hours(early * samples * IVF_BUILD_LISTS / (10000 * R3_LISTS)),
        "from_548_list_hours": hours(legacy * samples * IVF_BUILD_LISTS / (548**2 * 50)),
        "r3_initial_seconds": early, "independent_548_list_initial_seconds": legacy,
        "training_sample_rows": samples,
        "lower_bound_array_gib": samples * IVF_BUILD_LISTS * 4 / 2**30,
    }
    curves = rows[-1]["curves"]
    cases = {}
    for name, stress in (("final_rates", False), ("late_window_stress", True)):
        rate_key = "late_max_s_per_45k" if stress else "final_s_per_45k"
        entries = {
            "e1_ingest": 5.0,  # slower recorded 10.12M E1 ingestion
            "e1_sweep_without_exact": hours(1401-678),
            "all_four_exact_audits": hours(678*4),
            "ivfflat_training": max(training["from_r3_hours"], training["from_548_list_hours"]),
            "ivfflat_heap_load_assignment_write": hours(rates["ivfflat"][rate_key] * ratio * IVF_BUILD_LISTS / R3_LISTS),
            "default_hnsw_heap_load_build": hours(rates["hnsw"][rate_key] * ratio * hnsw_log),
            "small_hnsw_heap_load_build": hours(rates["hnsw_m4"][rate_key] * ratio * hnsw_log),
            "ivfflat_sweep": sweep(curves["ivfflat"], PROBES, 2 * (1 if stress else n_per_list_ratio)),
            "default_hnsw_sweep": sweep(curves["hnsw"], EF, 2 * hnsw_log),
            "small_hnsw_sweep": sweep(curves["hnsw_m4"], EF, 2 * hnsw_log),
            "staging_archive_validation_allowance": 1.0,
        }
        cases[name] = {"phases_h":entries,"total_h":sum(entries.values()),
                       "total_with_20pct_contingency_h":1.2*sum(entries.values())}
    return {"target_rows":TOTAL,"admission_cap_h":CAP_H,"requested_walltime_cap_h":48,
            "snapshots":21,"batches":[{"batch":r["batch"],"job":r["job"]} for r in rows],
            "late_rates":rates,"ivfflat_training_model":training,"hnsw_log_multiplier":hnsw_log,
            "ivfflat_rows_per_list_factor":n_per_list_ratio,"scenarios":cases,
            "projected_index_sizes_gib":{name: r["index_bytes"]*TOTAL/1_000_000/2**30
                                        for name,r in rows[-1]["ledger"].items()},
            "unpriced_risks":["full-scale HNSW graph spill and peak memory","node-local I/O variance"],
            "decision":"hold"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("insert_only_analysis", type=Path)
    p.add_argument("previous_ivfflat_548", type=Path)
    args = p.parse_args()
    raw, old = (path.read_bytes() for path in (args.insert_only_analysis, args.previous_ivfflat_548))
    out = project(json.loads(raw), json.loads(old))
    out["inputs_sha256"] = {"insert_only_analysis":hashlib.sha256(raw).hexdigest(),
                            "ivfflat_548":hashlib.sha256(old).hexdigest()}
    print(json.dumps(out, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
