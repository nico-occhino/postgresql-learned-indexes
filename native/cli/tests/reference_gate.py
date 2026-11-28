"""Execute the supplied ablation policy bodies read-only on a small fixture."""

import argparse
import ast
from contextlib import nullcontext
from dataclasses import dataclass
from enum import Enum, auto
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch
from torch.utils.data import ConcatDataset, TensorDataset

from native.cli.policy import dedrift_selection, entropy_trigger, growth_trigger, initial_shape, replay_quotas, split_shape
from native.cli.trainer import Settings, build, configure_runtime, maintain


def source_functions(path, wanted):
    tree = ast.parse(path.read_text())
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            if node.name in found:
                raise ValueError(f"ambiguous reference function {node.name}")
            node.decorator_list = []
            found[node.name] = node
    if set(found) != set(wanted):
        raise ValueError(f"reference changed in {path.name}")
    return found


def run_nodes(nodes, scope, path):
    future = ast.parse("from __future__ import annotations").body
    exec(compile(ast.fix_missing_locations(ast.Module(body=future + nodes, type_ignores=[])),
                 str(path), "exec"), scope)


def fixture_population(sizes, maximum, vectors):
    cuts = np.cumsum([0, *sizes])
    buckets = [torch.from_numpy(vectors[cuts[i]:cuts[i+1]]) for i in range(len(sizes))]
    return SimpleNamespace(
        n_buckets=len(sizes), dimensionality=vectors.shape[1], seed=42,
        bucket_indices={i: torch.arange(n) for i, n in enumerate(sizes)},
        config={"max_bucket_size": maximum, "recluster_k_fraction": 0.5,
                "replay_fill_mode": "random", "buffer_size_total": sum(sizes) // 50},
        storage=SimpleNamespace(get_bucket_data=buckets.__getitem__),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ablation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runtime = configure_runtime(1)
    root = args.ablation
    cli_file = root / "cli/cli.py"
    recluster_file = root / "cli/reclustering.py"
    trigger_file = root / "cli/retrain_policy.py"
    utils_file = root / "utils.py"
    sources = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in (cli_file, recluster_file, trigger_file, utils_file)}
    expected_sources = {
        "cli/cli.py": "ec93a75c6ac57abf6382693e03fa1e1bcb31f80956c05645807936e3f4c12c2f",
        "cli/reclustering.py": "953cfe4f35671b810405f183105cc16f85ea7f76d4c68d7ed8588a7ad2d48b5c",
        "cli/retrain_policy.py": "1d7ce9d50a2b1bd091ac88bda73765fbd279e2e21ca24133b73cd6aca15b4960",
        "utils.py": "bed1db0a373826906e408ac3234ab76502f5e5d00f7dc80a910c1bff3f1c527e",
    }
    if sources != expected_sources:
        raise ValueError("ablation source hashes differ from the reviewed archive")
    cli_tree = ast.parse(cli_file.read_text())
    cli_class = next(node for node in cli_tree.body if isinstance(node, ast.ClassDef) and node.name == "CLI")
    initializer = next(node for node in cli_class.body if isinstance(node, ast.FunctionDef) and node.name == "__init__")
    replay = next(node for node in cli_class.body if isinstance(node, ast.FunctionDef) and node.name == "_fill_replay_buffer")
    replay.decorator_list = []
    # Run the actual initial-count statement without invoking a full index
    # build. The tensor and configured occupancy are the original locals.
    formula = next(node for node in initializer.body if isinstance(node, ast.Assign)
                   and ast.unparse(node.targets[0]) == "self.n_buckets")
    ref_formula = compile(ast.Module(body=[formula], type_ignores=[]), str(cli_file), "exec")
    verdicts = []
    for n, cap, expected in [(2000, 1000, "agree"), (30000, 10240, "thesis_floor"), (100, 10240, "minimum")]:
        instance = SimpleNamespace(config={"max_bucket_size": cap})
        exec(ref_formula, {}, {"self": instance, "n_data": n})
        pg = initial_shape(n, cap)[0]
        assert (pg == instance.n_buckets) == (expected == "agree")
        verdicts.append(["build", expected, pg, instance.n_buckets])

    tree = ast.parse(recluster_file.read_text())
    classes = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}
    dedrift = classes["DedriftReclusteringStrategy"]
    split = classes["IterativeSplittingReclusteringStrategy"]
    base = classes["ReclusteringStrategy"]
    # Preserve the policy/class bodies. Stop at the selection/training seam
    # for DEDRIFT and capture split k/sample arguments at the k-means seam.
    records = []
    scope = {"ABC": __import__("abc").ABC, "abstractmethod": __import__("abc").abstractmethod,
             "dataclass": dataclass, "torch": torch, "ceil": math.ceil,
             "timing": SimpleNamespace(span=lambda _: nullcontext()),
             "build_reclustering_train_dataset": lambda _, chosen: (None, chosen, 1),
             "finalize_train_dataset": lambda *args: None,
             "CLIDataset": TensorDataset, "ConcatDataset": ConcatDataset,
             "run_kmeans": lambda k, d, data, *args, **kw: records.append((k, len(data))) or torch.zeros(len(data), dtype=torch.long)}
    run_nodes([base, dedrift, split], scope, recluster_file)
    for sizes in ([70, 60, 50, 40, 30, 20, 10], [5, 10, 12, 19], [80, 10, 90, 5, 70, 20]):
        fixture = fixture_population(sizes, 100, np.ones((sum(sizes), 2), dtype=np.float32))
        chosen = scope["DedriftReclusteringStrategy"]().recluster(fixture)[1]
        assert tuple(chosen) == dedrift_selection(dict(enumerate(sizes)), 100)
        verdicts.append(["dedrift", sizes, chosen])
    sizes = [2300, 180]
    fixture = fixture_population(sizes, 1024, np.ones((sum(sizes), 2), dtype=np.float32))
    scope["IterativeSplittingReclusteringStrategy"]().recluster(fixture)
    assert records == [split_shape(2300, 1024)]
    verdicts.append(["split", records])

    trigger_tree = ast.parse(trigger_file.read_text())
    trigger_nodes = [node for node in trigger_tree.body if isinstance(node, ast.ClassDef)]
    trigger_scope = {"dataclass": dataclass, "Enum": Enum, "auto": auto, "torch": torch}
    run_nodes(trigger_nodes, trigger_scope, trigger_file)
    cfg = trigger_scope["RetrainTriggerConfig"].from_config({
        "retrain_trigger_entropy_enabled": True, "retrain_trigger_entropy_relative_tolerance": 0,
        "retrain_trigger_entropy_absolute_tolerance_nats": 0.3 * math.log(2),
        "retrain_trigger_bucket_growth_enabled": True})
    controller = trigger_scope["RetrainController"](cfg)
    controller.entropy_first_batch = 2.0 * math.log(2)
    controller.bucket_count_baseline = 10
    for entropy, buckets in [(2.30, 100), (2.31, 100), (2.0, 101), (2.31, 101)]:
        # Feed exactly the same entropy, converted to the reference's nats.
        controller.avg_entropy_from_logits = lambda _: entropy * math.log(2)
        decision = controller.evaluate_after_insert(None, buckets)
        assert (decision is not None) == (entropy_trigger(entropy, 2.0) or growth_trigger(buckets, 10))
        verdicts.append(["trigger", entropy, buckets, decision.reason.name if decision else None])

    run_nodes([source_functions(utils_file, ["random_sample_from"])["random_sample_from"], replay], scope, cli_file)
    for sizes, affected, reference_expected, pg_expected in [
        ([100, 100, 100], [], [2, 2, 2], [2, 2, 2]),
        ([1, 100, 100, 299], [3], [1, 3, 3, 0], [1, 5, 4, 0]),
    ]:
        fixture = fixture_population(sizes, 1024, np.ones((sum(sizes), 2), dtype=np.float32))
        torch.manual_seed(42)
        data = scope["_fill_replay_buffer"](fixture, affected)
        reference = torch.bincount(torch.stack([label for _, label in data]), minlength=len(sizes)).tolist()
        quotas = replay_quotas(dict(enumerate(sizes)), affected)
        pg = [quotas.get(i, 0) for i in range(len(sizes))]
        assert reference == reference_expected and pg == pg_expected, (reference, pg)
        verdicts.append(["replay", sizes, pg, reference])

    rng = np.random.default_rng(37)
    x = rng.normal(size=(150, 4)).astype(np.float32)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    ids = np.arange(1, len(x) + 1, dtype=np.uint64)
    settings = Settings()
    first, build_record = build(ids, x, 120, settings)
    assert (first, build_record) == build(ids, x, 120, settings)
    state = dict(build_record, bucket_max=120, imbalance=False, generation=1, batch=1)
    assignment = np.array([0] * 125 + [1] * 25)
    split_bytes, split_record = maintain(ids, x, assignment, np.empty(0, dtype=np.uint64), first, state, settings)
    assert (split_bytes, split_record) == maintain(ids, x, assignment, np.empty(0, dtype=np.uint64), first, state, settings)
    state = dict(state, initial_entropy=0.0)
    recluster_bytes, recluster_record = maintain(ids, x, assignment, ids[:20], first, state, settings)
    assert recluster_record["recluster"] and len(recluster_record["clusters"][0]["donors"]) == 1
    assert (recluster_bytes, recluster_record) == maintain(ids, x, assignment, ids[:20], first, state, settings)
    records = {name: dict(record, model_sha256=hashlib.sha256(payload).hexdigest()) for name, payload, record in [
        ("build", first, build_record), ("split", split_bytes, split_record),
        ("dedrift", recluster_bytes, recluster_record)]}
    report = {"policy_cases": verdicts, "repeatable_training_cases": records,
              "reference_sha256": sources, "runtime": runtime}
    args.output.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(f"G5: {len(verdicts)} policy cases and {len(records)} byte-identical training repeat cases")


if __name__ == "__main__":
    main()
