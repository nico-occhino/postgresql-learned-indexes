"""Frozen R3 Insert-only analysis for validated PostgreSQL windows and Qdrant E1."""
import argparse
import json
from pathlib import Path

import numpy as np

from native.dli.experiments.analyze_r3_replication import MARGIN_PP, T95_DF999, file_hash, read_rows
from native.dli.experiments.r3_primary_spec import ARMS, WINDOWS
from native.dli.experiments.r3_validation import BUDGETS, effort_grid

SCENARIO = "insert_only"
SEED = 20261121
RESAMPLES = 10_000
TEST_QUERIES = 1000


def collect(points, grid, queries):
    """Build aligned query rows for each measured effort; reject duplicate or missing keys."""
    positions = {setting: index for index, setting in enumerate(grid)}
    values = np.full((len(grid), queries, 3), np.nan)
    for setting, query, recall, cost, work in points:
        if setting not in positions or not 0 <= query < queries or not np.isnan(values[positions[setting], query, 0]):
            raise ValueError("invalid or duplicate query pairing key")
        fields = (recall, cost, work if work is not None else 0)
        if not np.isfinite(fields).all() or not 0 <= recall <= 1 or cost < 0 or fields[2] < 0:
            raise ValueError("invalid recall or accounting sample")
        values[positions[setting], query] = fields
    if np.isnan(values).any():
        raise ValueError("incomplete query pairing grid")
    return values


def crossings(recall, cost, *, first_point=False):
    """Vectorized first upward crossing of 0.90, including the HNSW first-point rule."""
    # Recall is an integer hit count divided by 30 on each query.
    # Normalize floating accumulation noise around the exact threshold.
    recall = np.round(recall, 14)
    above = recall >= .90
    candidates = above.any(axis=1)
    index = np.argmax(above, axis=1)
    first_above = recall[:, 0] > .90
    bracket = candidates & ~first_above
    right = np.arange(len(recall)), index
    left = np.arange(len(recall)), np.maximum(index - 1, 0)
    out = np.full(len(recall), np.nan)
    endpoint = bracket & ((index == 0) | (recall[right] == .90))
    out[endpoint] = cost[right][endpoint]
    smooth = bracket & ~endpoint
    r0, r1 = recall[left][smooth], recall[right][smooth]
    c0, c1 = cost[left][smooth], cost[right][smooth]
    out[smooth] = c0 + (.90 - r0) * (c1 - c0) / (r1 - r0)
    status = np.full(len(recall), "not_attained", dtype="<U24")
    status[bracket] = "bracketed"
    status[first_above] = "below_range"
    if first_point:
        out[first_above] = cost[first_above, 0]
        status[first_above] = "first_point_upper_bound"
    return out, status


def summarize_curves(curves, reference, *, samples=RESAMPLES):
    """Compare methods with the same query-index draws across arms and settings."""
    matrices = {
        arm: (array[:, :, 0], array[:, :, metric], first_point)
        for arm, (array, metric, first_point) in curves.items()
    }
    n = matrices[reference][0].shape[1]
    rng = np.random.default_rng(SEED)
    bootstrap = {arm: [] for arm in matrices}
    upper_bounds = dict.fromkeys(matrices, 0)
    report = {}
    for arm, (recall, cost, first_point) in matrices.items():
        mean = recall.mean(axis=1)
        value, state = crossings(mean[None, :], cost.mean(axis=1)[None, :], first_point=first_point)
        report[arm] = {"cost_at_90":float(value[0]) if np.isfinite(value[0]) else None,
                       "status":str(state[0]), "achieved_recall_at_first_setting":float(mean[0])}
    for start in range(0, samples, 256):
        count = min(samples - start, 256)
        draws = rng.integers(0, n, size=(count, n))
        weights = np.zeros((count, n), dtype=np.float64)
        np.add.at(weights, (np.arange(count)[:, None], draws), 1 / n)
        for arm, (recall, cost, first_point) in matrices.items():
            out, status = crossings(weights @ recall.T, weights @ cost.T, first_point=first_point)
            bootstrap[arm].append(out)
            upper_bounds[arm] += np.count_nonzero(status == "first_point_upper_bound")
    baseline = np.concatenate(bootstrap[reference])
    for arm, result in report.items():
        outcomes = np.concatenate(bootstrap[arm])
        valid = np.isfinite(outcomes) & np.isfinite(baseline) & (baseline > 0)
        endpoint = report[reference]["cost_at_90"]
        result["ratio_to_reference"] = (result["cost_at_90"] / endpoint
                                         if endpoint and result["cost_at_90"] is not None else None)
        result["paired_ratio_ci95"] = (np.percentile(outcomes[valid] / baseline[valid], [2.5, 97.5]).tolist()
                                        if valid.any() else None)
        result["paired_resamples_without_cost"] = int(samples - valid.sum())
        result["resamples_with_first_point_upper_bound"] = int(upper_bounds[arm])
        result["ratio_is_upper_bound"] = result["status"] == "first_point_upper_bound"
    return report


def verify_qdrant(root, manifest):
    pins = {name: digest for digest, name in (line.split(maxsplit=1) for line in manifest.read_text().splitlines())}
    required = {"plans/insert_only/plan.json", "insert_only-E1/batches.jsonl", "insert_only-E1/summary.json"}
    required |= {f"insert_only-E1/batch_{b:02d}/rows.jsonl" for b in range(21)}
    if set(pins) != required or any(file_hash(root / name) != digest for name, digest in pins.items()):
        raise ValueError("Qdrant completed-arm archive hash mismatch")
    plan = json.loads((root / "plans/insert_only/plan.json").read_text())
    ledger = list(read_rows(root / "insert_only-E1/batches.jsonl"))
    if len(ledger) != 21 or any((r["batch"], r["live_sha256"]) != (b, plan["batches"][b]["live_sha256"])
                                for b, r in enumerate(ledger)):
        raise ValueError("Qdrant E1 live-set ledger differs")
    return plan


def verified_windows(archives, reference):
    by_window = {}
    for root in archives:
        validation = json.loads((root / "validation.json").read_text())
        window = tuple(validation["primary_window"])
        if ((root / "COMPLETE").read_text().strip() != root.name or (root / "FAILED").exists()
                or not validation["known_answer_pass"] or validation["scenario"] != SCENARIO
                or validation["primary_panel"] != "test" or tuple(validation["arms"]) != ARMS[SCENARIO]
                or window in by_window or window not in WINDOWS[SCENARIO]):
            raise ValueError("archive is outside the verified Insert-only scope")
        plan = json.loads((root / "plan/plan.json").read_text())
        for key in ("scenario", "rows", "seed", "batches", "meta", "gold_rule", "files"):
            if plan[key] != reference[key]:
                raise ValueError(f"PostgreSQL and Qdrant plans disagree in {key}")
        test_paths = {batch["sets"]["test"]["queries"] for batch in plan["batches"]}
        if any(file_hash(root / "plan" / p) != reference["files"][p] for p in test_paths):
            raise ValueError("test query inputs differ from shared plan")
        by_window[window] = root
    if set(by_window) != set(WINDOWS[SCENARIO]):
        raise ValueError("all frozen Insert-only windows are required")
    return by_window


def analyze(archives, qdrant, manifest):
    ref = verify_qdrant(qdrant, manifest)
    report = {"scenario":SCENARIO, "panel":"test", "seed":SEED, "resamples":RESAMPLES,
              "qdrant_e1_manifest_sha256":file_hash(manifest), "batches":[]}
    arms = ARMS[SCENARIO]
    grids = {a:effort_grid(a, 1_000_000, primary=True)[1] for a in arms}
    for (first,last), pg in sorted(verified_windows(archives,ref).items()):
        groups = {(a,b):[] for a in arms for b in range(first,last + 1)}
        for row in read_rows(pg / "replay/rows.jsonl"):
            if row["panel"] == "test":
                groups[(row["arm"],row["batch"])].append((row["setting"],row["query"],row["recall"],row["ms"],row["scored"]))
        ledgers = {(r["arm"],r["batch"]):r for r in read_rows(pg / "replay/batches.jsonl")}
        for b in range(first,last+1):
            matrices = {arm:collect(groups.pop((arm,b)),grids[arm],TEST_QUERIES) for arm in arms}
            qfile = qdrant / "insert_only-E1" / f"batch_{b:02d}" / "rows.jsonl"
            q = collect(((r["budget"],r["query"],r["recall30"]/30,r["scored_total"],r["scored_total"])
                         for r in read_rows(qfile) if r["set"]=="test" and r["policy"]=="mdn_code"),BUDGETS,TEST_QUERIES)
            shared = matrices["e1"][[grids["e1"].index(setting) for setting in BUDGETS]]
            contrast = {
                "postgres_latency_ms":summarize_curves({a:(matrix,1,a.startswith("hnsw")) for a,matrix in matrices.items()},"e1"),
                "cross_engine_scored":summarize_curves({"postgres":(shared,2,False),"qdrant":(q,2,False)},"qdrant"),
            }
            diff = 100*(shared[BUDGETS.index(50_000), :, 0]-q[BUDGETS.index(50_000), :, 0])
            mean = float(diff.mean())
            radius = float(T95_DF999 * diff.std(ddof=1) / np.sqrt(TEST_QUERIES))
            report["batches"].append({"batch":b,"job":pg.name,"comparisons":contrast,
                                      "e1_equivalence":{"delta_pp":mean,"ci90_pp":[mean-radius, mean+radius],
                                                        "pass":-MARGIN_PP < mean-radius and mean+radius < MARGIN_PP},
                                      "curves":{a:{"grid":grids[a],"mean_recall":x[:,:,0].mean(axis=1).tolist(),
                                                   "mean_ms":x[:,:,1].mean(axis=1).tolist(),
                                                   "p50_ms":np.percentile(x[:,:,1],50,axis=1).tolist(),
                                                   "p95_ms":np.percentile(x[:,:,1],95,axis=1).tolist(),
                                                   **({"mean_scored":x[:,:,2].mean(axis=1).tolist()} if a=="e1" else {})}
                                                for a,x in matrices.items()},
                                      "qdrant_e1_curve":{"grid":BUDGETS,"mean_scored":q[:,:,2].mean(axis=1).tolist(),
                                                         "mean_recall":q[:,:,0].mean(axis=1).tolist()},
                                      "ledger":{arm:ledgers[(arm,b)] for arm in arms}})
    def jointly_eligible(comparison, arm):
        return sum(row["comparisons"][comparison][arm]["ratio_to_reference"] is not None for row in report["batches"])

    report["jointly_eligible_batches"] = {
        "postgres_latency_ms": {arm:jointly_eligible("postgres_latency_ms", arm) for arm in arms if arm != "e1"},
        "cross_engine_scored": jointly_eligible("cross_engine_scored", "postgres"),
    }
    report["equal_weight_e1_difference_pp"] = float(np.mean([b["e1_equivalence"]["delta_pp"] for b in report["batches"]]))
    report["all_batches_equivalent"] = all(b["e1_equivalence"]["pass"] for b in report["batches"])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postgres", nargs=6, type=Path, required=True)
    parser.add_argument("--qdrant", type=Path, required=True)
    parser.add_argument("--qdrant-manifest", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(analyze(args.postgres,args.qdrant,args.qdrant_manifest),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
