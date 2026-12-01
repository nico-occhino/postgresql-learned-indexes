#!/usr/bin/env python3
"""Build the A9.6b Llama plan-only Float16-query gold in a new directory."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

import numpy as np

K = 30
U = 2.0 ** -24
CHUNK_ROWS = 16_384
SOURCE_COMMIT = "d2ba38eddaf4cb1d1ecf810a2e58bedccb473e61"
PLANNER_SHA256 = "11e6e9d85e4f723559284fc8571051b9b3e2657698e4d4806f831211c4498261"
CORPUS_SHA256 = "a5769169f5d2425641f7d330fbbb6d8aad6e80eb7a9c0368ea2cb0644c66d614"
PLAN_PINS = {
    "W1": "99d7c49884f105e29d57928d36ceaa483aa7b015a28c02955d033644c9a0c4c6",
    "W2": "b1893151e570c64e6e1eb94adc654d091308364cce848e91fbc94e334e8a5b69",
}
EXPECTED = {"W1": (806, 32), "W2": (667, 42)}
GOLD_FILES = {
    "stored_gold": ("test.sgold.u64", "<u8"),
    "s30": ("test.s30.f64", "<f8"),
    "tie": ("test.tie.u64", "<u8"),
    "tie_offsets": ("test.tie_off.u64", "<u8"),
    "eps": ("test.eps.f64", "<f8"),
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, context):
    if not condition:
        raise ValueError(context)


def exact_gold(corpus, live, query, eps, k=K, chunk_rows=CHUNK_ROWS):
    """Prune below the running rank-k score minus eps. Scores are similarity."""
    best_scores = [np.empty(0, dtype="f8") for _ in query]
    best_ids = [np.empty(0, dtype="u8") for _ in query]
    cutoff = np.full(len(query), -np.inf)
    for start in range(0, len(live), chunk_rows):
        rows = live[start:start + chunk_rows]
        scores = query @ corpus[rows].astype("f8").T
        chunk_kth = np.partition(scores, len(rows) - k, axis=1)[:, -k] if len(rows) >= k else -np.inf
        qid, col = np.nonzero(scores >= (np.maximum(cutoff, chunk_kth) - eps)[:, None])
        cuts = np.searchsorted(qid, np.arange(len(query) + 1))
        for i, (lo, hi) in enumerate(zip(cuts[:-1], cuts[1:], strict=True)):
            if lo == hi:
                continue
            values = np.concatenate((best_scores[i], scores[i, col[lo:hi]]))
            ids = np.concatenate((best_ids[i], (rows[col[lo:hi]] + 1).astype("u8")))
            if len(values) >= k:
                cutoff[i] = np.partition(values, len(values) - k)[-k]
                keep = values >= cutoff[i] - eps[i]
                values, ids = values[keep], ids[keep]
            best_scores[i], best_ids[i] = values, ids

    top = np.empty((len(query), k), dtype="<u8")
    s30 = np.empty(len(query), dtype="<f8")
    ties = []
    offsets = [0]
    for i, (values, ids) in enumerate(zip(best_scores, best_ids, strict=True)):
        require(len(ids) >= k, f"query {i} has too few candidates")
        order = np.lexsort((ids, -values))
        top[i] = ids[order[:k]]
        s30[i] = values[order[k - 1]]
        tied = ids[order[values[order] >= s30[i] - eps[i]]]
        ties.append(tied)
        offsets.append(offsets[-1] + len(tied))
    return top, s30, np.concatenate(ties), np.array(offsets, dtype="<u8"), eps


def counts(original, variant, panel, n):
    old_ties = np.fromfile(original / panel["tie"], "<u8")
    old_off = np.fromfile(original / panel["tie_offsets"], "<u8")
    old_top = np.fromfile(original / panel["stored_gold"], "<u8").reshape(n, K)
    new_ties = np.fromfile(variant / panel["tie"], "<u8")
    new_off = np.fromfile(variant / panel["tie_offsets"], "<u8")
    new_top = np.fromfile(variant / panel["stored_gold"], "<u8").reshape(n, K)
    for ties, off in ((old_ties, old_off), (new_ties, new_off)):
        require(len(off) == n + 1 and off[0] == 0 and off[-1] == len(ties),
                "invalid CSR offsets")
        require(np.all(off[:-1] <= off[1:]), "non-monotone CSR offsets")
    changed = rounded_outside_frozen = frozen_outside_rounded = 0
    affected = 0
    for i in range(n):
        old = set(old_ties[old_off[i]:old_off[i + 1]])
        new = set(new_ties[new_off[i]:new_off[i + 1]])
        rounded = set(new_top[i])
        frozen = set(old_top[i])
        require(len(rounded) == len(frozen) == K and rounded <= new and frozen <= old,
                f"inconsistent top {K} or ties at test query {i}")
        outside = len(rounded - old)
        changed += old != new
        rounded_outside_frozen += outside
        affected += outside > 0
        frozen_outside_rounded += len(frozen - new)
    total = n * K
    return {
        "changed_tie_set_queries": changed,
        "rounded_top30_inside_original_tie": total - rounded_outside_frozen,
        "rounded_top30_outside_original_tie": rounded_outside_frozen,
        "rounded_query_snapshots_with_outside_id": affected,
        "rounded_top30_inside_rounded_tie": total,
        "rounded_top30_outside_rounded_tie": 0,
        "original_top30_inside_rounded_tie": total - frozen_outside_rounded,
        "original_top30_outside_rounded_tie": frozen_outside_rounded,
        "original_manifest_tie_max": panel["tie_max"],
        "rounded_tie_max": int(np.diff(new_off).max()),
    }


def build_plan(original, variant, workload, corpus, meta_path):
    old_manifest = original / "plan.json"
    old_sha = sha256(old_manifest)
    require(old_sha == PLAN_PINS[workload], f"original plan pin mismatch: {workload}")
    plan = json.loads(old_manifest.read_bytes())
    require(plan["data_meta_sha256"] == sha256(meta_path), "corpus metadata pin mismatch")
    require((plan["dataset"], plan["metric"], plan["dim"], plan["rows"]) ==
            ("llama-128-ip", "dot", 128, len(corpus)), "unexpected dataset")
    require(len(plan["batches"]) == 21, "incomplete batches")

    hashes = plan["files"].copy()
    replaced = set()
    for b, entry in enumerate(plan["batches"]):
        panel = entry["sets"]["test"]
        require(entry["index"] == b and set(entry["sets"]) == {"test"}, "unexpected panel")
        for key, (name, _) in GOLD_FILES.items():
            expected = f"batch_{b:02d}/{name}"
            require(panel[key] == expected, f"unexpected {key} path")
            replaced.add(expected)
        require(panel["gold"] == panel["stored_gold"], "inconsistent gold aliases")

    # Verify all frozen files, copying only the unchanged plan inputs. No hard links.
    for relative, expected_hash in hashes.items():
        path = original / relative
        require(path.resolve().is_relative_to(original), f"input escapes plan: {relative}")
        require(sha256(path) == expected_hash, f"frozen checksum mismatch: {relative}")
        if relative not in replaced:
            output = variant / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, output)
    require(replaced <= hashes.keys(), "gold file missing from original checksum map")

    panel0 = plan["batches"][0]["sets"]["test"]
    n = panel0["n"]
    require(n == 1000, "unexpected test panel size")
    # Dot preprocess is identity. Conversion to IEEE binary16 uses nearest-even.
    query = np.fromfile(original / panel0["queries"], "<f4").reshape(n, plan["dim"])
    query = query.astype("<f2").astype("f8")
    require(np.isfinite(query).all(), "non-finite rounded query")
    eps = plan["dim"] * U * np.linalg.norm(query, axis=1) * plan["max_stored_norm"]
    live = np.zeros(len(corpus), dtype=bool)
    by_batch = []
    for b, entry in enumerate(plan["batches"]):
        folder = variant / f"batch_{b:02d}"
        require(entry["sets"]["test"]["queries"] == panel0["queries"] and
                entry["sets"]["test"]["n"] == n, "test query panel changed")
        insert = np.fromfile(folder / "insert.u32", "<u4").astype("i8") - 1
        delete = np.fromfile(folder / "delete.u32", "<u4").astype("i8") - 1
        require(len(insert) == entry["inserts"] and len(delete) == entry["deletes"] and
                np.all((insert >= 0) & (insert < len(corpus))) and
                np.all((delete >= 0) & (delete < len(corpus))), "invalid mutation ids")
        require(not live[insert].any(), f"batch {b} reinserts a live id")
        live[insert] = True
        require(live[delete].all(), f"batch {b} deletes a non-live id")
        live[delete] = False
        active = np.flatnonzero(live)
        live_sha = hashlib.sha256((active + 1).astype("<u4")).hexdigest()
        require(live_sha == entry["live_sha256"] and len(active) == entry["live_count"],
                f"batch {b} live membership does not match the plan")
        arrays = exact_gold(corpus, active, query, eps)
        for array, (name, dtype) in zip(arrays, GOLD_FILES.values(), strict=True):
            np.asarray(array, dtype=dtype).tofile(folder / name)
        row = counts(original, variant, entry["sets"]["test"], n)
        require(np.isin(arrays[2], active + 1).all(), f"batch {b} tie set includes a non-live id")
        by_batch.append({"batch": b, "live_sha256": live_sha, **row})
        print(workload, b, row["changed_tie_set_queries"],
              row["rounded_top30_outside_original_tie"], flush=True)

    # Relative paths are identical because the new gold lives below the new manifest.
    generated = {p.relative_to(variant).as_posix(): sha256(p) for p in variant.rglob("*") if p.is_file()}
    require(generated.keys() == hashes.keys(), "new file inventory differs from the frozen plan")
    require(all(generated[k] == hashes[k] for k in hashes.keys() - replaced),
            "an unchanged input differs from its frozen counterpart")
    plan["files"] = {path: generated[path] for path in hashes}
    plan["gold_variant"] = "f16_query"
    new_manifest = variant / "plan.json"
    new_manifest.write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
    require(sha256(old_manifest) == old_sha, "original plan changed during generation")
    changed = sum(row["changed_tie_set_queries"] for row in by_batch)
    outside = sum(row["rounded_top30_outside_original_tie"] for row in by_batch)
    require((changed, outside) == EXPECTED[workload], f"independent known-answer mismatch: {workload}")
    return {
        "workload": workload, "seed": plan["seed"], "queries_per_batch": n,
        "old_plan_sha256": old_sha, "new_plan_sha256": sha256(new_manifest),
        "file_count": len(generated),
        "changed_tie_set_queries": changed, "rounded_top30_outside_original_tie": outside,
        "original_top30_outside_rounded_tie": sum(r["original_top30_outside_rounded_tie"] for r in by_batch),
        "batches": by_batch,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("a9_root", type=Path, help="contains plans/ and data/")
    parser.add_argument("verification", type=Path, help="new verification JSON outside plans-f16q/")
    args = parser.parse_args()
    root = args.a9_root.resolve(strict=True)
    target = root / "plans-f16q"
    data = root / "data" / "llama-128-ip"
    meta_path = data / "meta.json"
    meta = json.loads(meta_path.read_bytes())
    corpus_path = data / "corpus.f16"
    require(not target.exists() and not target.is_symlink(), "plans-f16q already exists")
    verification = args.verification.resolve()
    require(not verification.exists() and not verification.is_relative_to(target)
            and not verification.is_relative_to(root / "plans")
            and not verification.is_relative_to(root / "data"),
            "verification must be a new file outside the source and variant trees")
    require(sha256(corpus_path) == meta["files"]["corpus.f16"] == CORPUS_SHA256, "corpus pin mismatch")
    corpus = np.memmap(corpus_path, mode="r", dtype="<f2", shape=(meta["n"], meta["d"]))
    runtime = np.__version__
    with tempfile.TemporaryDirectory(prefix=".a9-f16q-", dir=root) as temporary:
        # Use a sibling so read-only publication does not change the directory parent.
        pending = Path(temporary)
        results = []
        for workload in PLAN_PINS:
            name = f"llama-128-ip-{workload}"
            results.append(build_plan((root / "plans" / name).resolve(strict=True),
                                      pending / name, workload, corpus, meta_path))
        evidence = {
            "gold_variant": "f16_query", "qdrant_source_commit": SOURCE_COMMIT,
            "qdrant_a9_planner_sha256": PLANNER_SHA256, "generator_sha256": sha256(Path(__file__)),
            "corpus_sha256": CORPUS_SHA256, "data_meta_sha256": sha256(meta_path),
            "numpy_version": runtime, "results": results,
        }
        for path in pending.rglob("*"):
            if path.is_file():
                path.chmod(0o400)
        for path in sorted(pending.rglob("*"), reverse=True):
            if path.is_dir():
                path.chmod(0o500)
        pending.chmod(0o500)
        require(not target.exists() and not target.is_symlink(), "plans-f16q appeared during generation")
        pending.rename(target)
    with verification.open("x", encoding="utf-8") as stream:
        json.dump(evidence, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
