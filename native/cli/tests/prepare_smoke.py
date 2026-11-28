"""Reconstruct only seed-20261202 W1/W3 fixture inputs and verify them against the plan ledger."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--planner", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--w1-ledger", type=Path, required=True)
    parser.add_argument("--w3-ledger", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("fixture_plan", args.planner)
    planner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(planner)
    corpus = np.memmap(args.corpus, dtype="<f2", mode="r").reshape(-1, planner.DIM)
    for workload, file, scenario in (("W1", args.w1_ledger, "insert_only"), ("W3", args.w3_ledger, "shift")):
        plan = json.loads(file.read_text())
        assert plan["scenario"] == scenario and plan["seed"] == 20261202 and plan["rows"] == 1_000_000
        if scenario == "insert_only":
            pairs, _ = planner.uniform_batches(plan["rows"], len(plan["batches"]) - 1, plan["seed"], scenario)
        else:
            # This is the pinned planner's Shift mutation path, before its
            # independent query and gold generation. Verify each byte below.
            rng = np.random.default_rng(plan["seed"])
            labels, centers = planner.P.spherical_kmeans(corpus[:plan["rows"]], 10, 25, rng)
            order = planner.P.chain(centers, rng)
            parts = []
            for cluster in order[:-1]:
                rows = np.flatnonzero(labels == cluster)
                h = max(round(0.01 * len(rows)), min(1064, len(rows) // 2))
                held = np.sort(rng.choice(rows, h, replace=False))
                parts.append(np.setdiff1d(rows, held))
            inserted = np.concatenate(parts)
            bounds = np.linspace(0, len(inserted), len(plan["batches"]) + 1).astype(int)
            pairs = [(inserted[a:b], np.array([], dtype=np.int64)) for a, b in zip(bounds, bounds[1:])]
        out = args.out / workload
        out.mkdir(parents=True, exist_ok=False)
        for batch, (ins, dels) in enumerate(pairs[:3]):
            for tag, ids in (("insert", ins), ("delete", dels)):
                data = (ids + 1).astype("<u4").tobytes()
                name = f"batch_{batch:02d}/{tag}.u32"
                if sha(data) != plan["files"][name]:
                    raise ValueError(f"{workload} {name} does not match the archived mutation SHA-256")
                target = out / name
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(data)
        # Retain the source hash and the six mutation hashes. Keep host paths
        # and the original ledger out of the emitted fixture manifest.
        (out / "prefix-manifest.json").write_text(json.dumps({
            "source_ledger_sha256": sha(file.read_bytes()), "seed": plan["seed"], "scenario": scenario,
            "live": [dict(count=b["live_count"], sha256=b["live_sha256"]) for b in plan["batches"][:3]],
            "mutations": {key: value for key, value in plan["files"].items()
                          if key[:8] in ("batch_00", "batch_01", "batch_02") and key.endswith(("insert.u32", "delete.u32"))},
        }, indent=2, sort_keys=True) + "\n")
        print(f"{workload}: six verified mutation files")


if __name__ == "__main__":
    main()
