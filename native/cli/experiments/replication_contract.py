"""Immutable CLI replication inputs and shared artifact conventions."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import numpy as np

GRID = (1000, 2000, 3500, 5000, 7000, 10000, 14000, 20000, 28000, 40000,
        50000, 56000, 80000, 113000, 160000, 226000, 320000)
EXHAUSTIVE = 2_000_000
K = 30
EPSILON = 768 * 2**-24
SPEC_SHA256 = "8ad6afc0f3180001230fc5c0e040e28c5e2754dc23dd41d6a017a3b0e695de03"
C1_SHA256 = "9bd7bec3e3677160fd874ebe4507260fb5282be324a6ec3be185eb8fae259642"
WORKLOADS = {"W1": ("insert_only", 21, ("test",)), "W2": ("constant_r", 21, ("test",)),
             "W3": ("shift", 20, ("mq", "ids", "ood"))}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned_file(root, relative, wanted):
    relative = Path(relative)
    require(not relative.is_absolute() and ".." not in relative.parts, "unsafe plan file reference")
    path = root / relative
    require(path.is_file() and sha_file(path) == wanted, f"input digest mismatch: {relative}")
    return path


def read_json(path):
    with path.open() as stream:
        return json.load(stream)


def lines(path):
    with path.open() as stream:
        for line in stream:
            yield json.loads(line)


def emit(stream, record):
    stream.write(json.dumps(record, separators=(",", ":"), allow_nan=False, sort_keys=True) + "\n")
    stream.flush()


def live_digest(ids):
    return hashlib.sha256(np.asarray(ids, dtype="<u4").tobytes()).hexdigest()


@dataclass(frozen=True)
class Panel:
    name: str
    ids: np.ndarray
    queries: np.ndarray
    source_gold: np.ndarray


class Inputs:
    """Read a sealed job bundle. No mutation or inherited default b_max."""

    def __init__(self, root, fixture=False):
        self.root = root
        self.job = read_json(root / "job.json")
        j = self.job
        require(j.get("profile") == ("fixture" if fixture else "primary"), "job profile and runtime mode differ")
        require(j.get("arm") in ("CLI", "CLI-I", "C-CLI") and j.get("workload") in WORKLOADS, "invalid arm/workload")
        require(j.get("spec_sha256") == SPEC_SHA256, "frozen trainer spec pin differs")
        choice = read_json(root / "selection.json")
        if not fixture:
            require(j.get("seed") in (20261201, 20261205), "unregistered seed")
            require(j.get("b_max") in (500, 1000, 2000) and j["b_max"] == choice.get("b_max"),
                    "unresolved or differing shared b_max")
            if j["arm"] == "C-CLI":
                require(j.get("c1_sha256") == C1_SHA256, "centroid addendum pin differs")
            else:
                require(j["b_max"] == 500, "MLP capacity differs from the shared choice")
            self.k, self.dims, self.grid, self.exhaustive = K, 768, GRID, EXHAUSTIVE
        else:
            require(j.get("b_max", 0) > 0 and j["b_max"] == choice.get("b_max"), "invalid fixture choice")
            self.k, self.dims, self.grid, self.exhaustive = j["k"], j["dimensions"], tuple(j["grid"]), j["exhaustive"]
        self.epsilon = EPSILON
        self.plan_root = root / "plan"
        self.plan = read_json(pinned_file(self.plan_root, "plan.json", j["plan_sha256"]))
        scenario, count, self.panels = WORKLOADS[j["workload"]]
        require(self.plan["scenario"] == scenario and self.plan["seed"] == j["seed"], "plan identity mismatch")
        self.rows = self.plan["rows"]
        self.batches = self.plan["batches"]
        if not fixture:
            require(self.rows == 1_000_000 and len(self.batches) == count, "non-primary plan scope")
        require([b["index"] for b in self.batches] == list(range(len(self.batches))),
                "batch order mismatch")
        corpus_path = pinned_file(root, "corpus.f16le", j["corpus_sha256"])
        require(corpus_path.stat().st_size == self.rows * self.dims * 2, "corpus byte count mismatch")
        self.corpus = np.memmap(corpus_path, dtype="<f2", mode="r", shape=(self.rows, self.dims))

    def file(self, name):
        return pinned_file(self.plan_root, name, self.plan["files"][name])

    def mutations(self, batch):
        data = tuple(np.fromfile(self.file(f"batch_{batch:02d}/{tag}.u32"), dtype="<u4")
                     for tag in ("insert", "delete"))
        for ids, field in zip(data, ("inserts", "deletes")):
            require(len(ids) == self.batches[batch][field] and len(np.unique(ids)) == len(ids)
                    and np.all((ids >= 1) & (ids <= self.rows)), f"invalid {field} in batch {batch}")
        return data

    def panel(self, batch, name):
        meta = self.batches[batch]["sets"][name]
        if self.job["profile"] == "primary":
            require(meta["n"] == 1000, "primary must use the 1,000-query test panel")
        query_file = meta["queries"]
        id_file = query_file.removesuffix(".queries.f32") + ".query_ids.u64"
        raw = np.fromfile(self.file(query_file), dtype="<f4").reshape(meta["n"], self.dims)
        ids = np.fromfile(self.file(id_file), dtype="<u8")
        gold = np.fromfile(self.file(meta["gold"]), dtype="<u8").reshape(meta["n"], self.k)
        stored = raw.astype("<f2")
        require(len(ids) == len(raw) and len(np.unique(ids)) == len(ids) and np.all(ids > 0)
                and np.isfinite(stored).all() and np.all(np.any(stored, axis=1)), "invalid panel IDs or vectors")
        return Panel(name, ids, stored, gold)
