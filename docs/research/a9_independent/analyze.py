"""Independent A9 estimator. Reads only files explicitly admitted by a manifest."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

RESAMPLES = 10_000
SEED = 20261204
FAMILY_SIZES = {"A9-A": 14, "A9-B": 56, "A9-C": 70}


def crossing(hit_sums, work, query_count):
    """Apply C1 to integer G1 hits, then interpolate on the same mean curve.

    Per-query G1 hits have denominator k=30.  Comparing summed integer hits
    avoids a float average moving a true 0.90 boundary to the next knob.
    """
    target = 9 * 30 * query_count
    if 10 * int(hit_sums[0]) >= target:
        return float(work[0]), "upper_bound", [0], 0.
    for j in range(1, len(hit_sums)):
        if 10 * int(hit_sums[j]) >= target:
            goal = .9 * 30 * query_count
            fraction = (goal - hit_sums[j-1]) / (hit_sums[j] - hit_sums[j-1])
            fraction = min(1., max(0., float(fraction)))
            return float(work[j-1] + fraction * (work[j] - work[j-1])), "interpolated", [j-1, j], float(fraction)
    return None, "not_attained", [], None


def category(ratio, ci, family):
    if family == "A9-A":
        return "supported" if ratio <= .9 and ci[1] < 1 else "not supported"
    if ci[1] < .95:
        return "better"
    if ci[0] >= .95 and ci[1] <= 1.05:
        return "equivalent"
    if ci[0] > 1.05:
        return "worse"
    return "inconclusive"


def bound_adjust(decision, left, right, family):
    if not (left or right):
        return decision
    keep_left = {"supported"} if family == "A9-A" else {"better"}
    keep_right = {"not supported"} if family == "A9-A" else {"worse"}
    if left and not right and decision in keep_left:
        return decision
    if right and not left and decision in keep_right:
        return decision
    return "not decidable (upper bound)"


def read_arm(arm, base):
    """JSONL hit counts are integer G1 hits out of 30, for both native and CLI."""
    if arm["gate"] not in ("pass", "partial"):
        return None
    by = {}
    for item in arm["files"]:
        path = (base / item["path"]).resolve()
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"input checksum mismatch: {item['path']}")
        for line in raw.splitlines():
            row = json.loads(line)
            if row["set"] != arm.get("panel", "test"):
                continue
            if arm.get("policy") is not None and row.get("policy") != arm["policy"]:
                continue
            batch = row.get("batch", item.get("batch"))
            if batch is None:
                raise ValueError("native file requires its batch in the manifest")
            budget = row["budget"]
            key = batch, budget, row["query"]
            table = by.setdefault(item["kind"], {})
            if key in table:
                raise ValueError(f"duplicate query row: {key}")
            if item["kind"] == "work":
                hits = row["recall30_g1"]
                scored = row[arm.get("work_field", "scored_total")]
                if not 0 <= hits <= 30 or int(hits) != hits or scored <= 0:
                    raise ValueError("invalid hit count or work")
                table[key] = (int(hits), scored)
            elif item["kind"] == "timed":
                if row["elapsed_ns"] < 0:
                    raise ValueError("negative latency")
                table[key] = row["elapsed_ns"] / 1e6
            else:
                raise ValueError("unknown row kind")
    result = {}
    for batch in arm["batches"]:
        knobs = arm["grid"]
        queries = arm["query_ids"]
        if not knobs or knobs != sorted(set(knobs)) or not queries or len(set(queries)) != len(queries):
            raise ValueError("grid and query identifiers must be unique and grid sorted")
        entries = []
        for knob in knobs:
            entries.append([by["work"][batch, knob, q] for q in queries])
        values = np.asarray(entries, dtype=float)
        if not np.isfinite(values).all():
            raise ValueError("nonfinite work or recall")
        # A3 permits static-LMI widening restarts to reduce per-query work
        # at a larger knob. Archive gates are checked separately.
        timing = None
        if "timed" in by:
            timing = np.asarray([[by["timed"][batch, knob, q] for q in queries] for knob in knobs])
            if not np.isfinite(timing).all():
                raise ValueError("nonfinite timed data")
        result[batch] = (values[:, :, 0], values[:, :, 1], timing)
    return result


def estimate(left, right, batches, family, family_size, resamples=RESAMPLES, rng=None):
    """Resample queries separately within each fixed batch, paired across arms."""
    observed = {}
    for batch in batches:
        arms = []
        for rows in (left[batch], right[batch]):
            recall, work, timed = rows
            value, status, bracket, fraction = crossing(recall.astype(np.int64).sum(axis=1), work.mean(axis=1), recall.shape[1])
            j = bracket[-1] if bracket else None
            arms.append(dict(work=value, status=status, bracket=bracket, fraction=fraction,
                timed_index=j,
                p50_ms=None if j is None or timed is None else float(np.median(timed[j])),
                p95_ms=None if j is None or timed is None else float(np.quantile(timed[j], .95))))
        observed[batch] = arms
    joint = [b for b in batches if all(x["work"] is not None for x in observed[b])]
    share = len(joint) / len(batches)
    bounds = [[b for b in joint if observed[b][i]["status"] == "upper_bound"] for i in (0, 1)]
    # Independent deterministic stream per comparison, with the frozen seed.
    # The A9 standalone estimator restarts the stream for each comparison.
    # The primary estimator passes one stream through comparisons in family
    # order; callers can supply that stream without changing A9 behavior.
    shared_rng = rng is not None
    rng = np.random.default_rng(SEED) if rng is None else rng
    draws = {"work": [], "latency": []}
    point = {}
    if joint:
        point["work"] = float(np.mean([observed[b][0]["work"] for b in joint]) /
                              np.mean([observed[b][1]["work"] for b in joint]))
        if all(observed[b][i]["p50_ms"] is not None for b in joint for i in (0, 1)):
            point["latency"] = float(np.mean([observed[b][0]["p50_ms"] for b in joint]) /
                                     np.mean([observed[b][1]["p50_ms"] for b in joint]))
        for _ in range(resamples):
            work_means = [[], []]
            for b in joint:
                n = left[b][0].shape[1]
                if right[b][0].shape[1] != n:
                    raise ValueError("unpaired cohort")
                pick = rng.integers(0, n, n)
                pair = []
                for rows in (left[b], right[b]):
                    recall, work, _ = rows
                    value, *_ = crossing(recall[:, pick].astype(np.int64).sum(axis=1), work[:, pick].mean(axis=1), len(pick))
                    pair.append(value)
                if any(value is None for value in pair):
                    # A9.6e fixes the stream: later batches consume no draws.
                    break
                for i in (0, 1):
                    work_means[i].append(pair[i])
            if len(work_means[0]) == len(joint):
                draws["work"].append(float(np.mean(work_means[0]) / np.mean(work_means[1])))
        if "latency" in point:
            # Fixed full-panel grid points have an independent, unrejected stream.
            latency_rng = rng if shared_rng else np.random.default_rng(SEED)
            for _ in range(resamples):
                lat_means = [[], []]
                for b in joint:
                    n = left[b][0].shape[1]
                    pick = latency_rng.integers(0, n, n)
                    for i, rows in enumerate((left[b], right[b])):
                        timed = rows[2]
                        lat_means[i].append(float(np.median(timed[observed[b][i]["timed_index"], pick])))
                draws["latency"].append(float(np.mean(lat_means[0]) / np.mean(lat_means[1])))
    result = {"attained_share": share, "joint_batches": joint, "upper_bound_batches": bounds,
              "batches": observed, "metrics": {}}
    for metric in ("work", "latency"):
        values = draws[metric]
        if metric not in point or not values:
            result["metrics"][metric] = {"R": point.get(metric), "ci95": None, "ci_bonferroni": None,
                "decision": "missing latency" if metric == "latency" and joint else "not attained",
                "valid_resamples": len(values),
                "resamples_not_reached": resamples-len(values) if joint else resamples}
            continue
        ci = np.quantile(values, [.025, .975]).tolist()
        alpha = .05 / family_size
        corrected = np.quantile(values, [alpha/2, 1-alpha/2]).tolist()
        original = category(point[metric], ci, family)
        decision = bound_adjust(original, bool(bounds[0]), bool(bounds[1]), family)
        if share < .8:
            decision = "descriptive (attainment below 80%)"
        result["metrics"][metric] = dict(R=point[metric], ci95=ci, ci_bonferroni=corrected,
            decision=decision, unadjusted_decision=original, valid_resamples=len(values),
            invalid_resamples=resamples-len(values), resamples_not_reached=resamples-len(values))
    return result


def analyze(manifest, base):
    sizes = manifest["family_sizes"]
    if sizes != FAMILY_SIZES:
        raise ValueError("frozen family sizes must be A9-A=14, A9-B=56, A9-C=70")
    comparisons = []
    for c in manifest["comparisons"]:
        family = c["family"]
        if c["workload"] not in ("W1", "W2"):
            raise ValueError("A9 supports W1/W2 only")
        if c["gold_variant"] == "f16_query" and c["dataset"] != "llama-128-ip":
            raise ValueError("sensitivity is limited to llama")
        if family == "A9-A" and [c["left"]["name"],c["right"]["name"]] != ["DLI-best","E1"]:
            raise ValueError("incorrect A9-A contrast")
        if family not in sizes or c["gold_variant"] not in ("primary", "f16_query"):
            raise ValueError("unknown family or gold")
        for arm in (c["left"], c["right"]):
            if arm["plan_sha256"] != c["plan_sha256"]:
                raise ValueError("arm plan identity mismatch")
        if c["left"]["query_ids"] != c["right"]["query_ids"]:
            raise ValueError("arm query identity mismatch")
        partial = any(arm["gate"] == "partial" for arm in (c["left"], c["right"]))
        if partial and not c.get("a75"):
            raise ValueError("partial archive requires explicit A7.5 admission")
        batches = list(range(1, 20 if partial else 21))
        for arm in (c["left"], c["right"]):
            if arm["gate"] == "partial" and arm["batches"] != list(range(20)):
                raise ValueError("A7.5 archive must retain exactly batches 0-19")
            if arm["gate"] == "pass" and arm["batches"] != list(range(21)):
                raise ValueError("incomplete batch inventory")
        a, b = read_arm(c["left"], base), read_arm(c["right"], base)
        if a is None or b is None:
            result = {"attained_share": None, "metrics": {},
                      "label": "missing arm" if any(arm["gate"] == "missing" for arm in (c["left"],c["right"])) else "failed gate"}
        else:
            result = estimate(a, b, batches, family, sizes[family])
            result["label"] = "primary" if c["gold_variant"] == "primary" else "sensitivity (A9.6c)"
            dataset = c["dataset"]
            static = c["right"]["name"] in ("HNSW", "S-LMI/4")
            if static and dataset == "llama-128-ip" and c["workload"] == "W2":
                result["label"] = "static arm unindexed (exact scan)"
                for metric in result["metrics"].values():
                    metric["decision"] = "descriptive (static arm unindexed)"
            elif static and (dataset == "llama-128-ip" or dataset.startswith("coco-nomic")):
                result["label"] = "partially unindexed"
                result["plain_tail_fraction_by_batch"] = c["plain_tail_fraction_by_batch"]
            if family == "A9-C":
                result["metrics"].pop("latency", None)
                result["exploratory"] = c["left"]["name"] == "C-CLI"
            elif family == "A9-B" and result["metrics"]["latency"]["R"] is None:
                result["metrics"]["work"]["decision"] = "not decidable (latency missing)"
        if partial and a is not None and b is not None:
            result["label"] = "incomplete, descriptive (A7.5)"
            result["full_completeness_gate"] = False
            result["analysis_batches"] = batches
            for metric in result["metrics"].values():
                metric.pop("decision", None)
                metric.pop("unadjusted_decision", None)
        result.update({k: c[k] for k in ("dataset", "workload", "family", "gold_variant")})
        result["case_id"] = c.get("case_id")
        result["analysis_label"] = "primary" if c["gold_variant"] == "primary" else "sensitivity (A9.6c)"
        result["comparison"] = [c["left"]["name"], c["right"]["name"]]
        comparisons.append(result)
    summary = {}
    for variant in ("primary", "f16_query"):
        cells = [c for c in comparisons if c["family"] == "A9-A" and c["gold_variant"] == variant]
        summary[variant] = dict(cells_run=sum(c.get("label") != "missing arm" for c in cells), cells_planned=len(cells),
            cells_gate_passing=sum(c.get("label") not in ("failed gate", "missing arm", "incomplete, descriptive (A7.5)") for c in cells),
            supported=sum(c["metrics"].get("work", {}).get("decision") == "supported" for c in cells))
    return dict(seed=SEED, resamples=RESAMPLES, family_sizes=sizes,
                family_A9_A=summary, comparisons=comparisons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("output exists")
    raw = args.manifest.read_bytes()
    result = analyze(json.loads(raw), args.manifest.resolve().parent)
    result["manifest_sha256"] = hashlib.sha256(raw).hexdigest()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
