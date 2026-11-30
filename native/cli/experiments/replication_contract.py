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


def execution_windows(option_file, option, workload, arm, original):
    """Keep the frozen science and replace only the authorized W3 boundaries."""
    amendment = option_file.with_name("CLI_PG_W3_EXECUTION_WINDOWS.json")
    if (option, workload) != ("A", "W3") or not amendment.is_file():
        return original
    spec = read_json(amendment)
    require((spec["option"], spec["workload"], spec["seed"], spec["options_sha256"])
            == ("A", "W3", 20261201, sha_file(option_file)), "W3 execution amendment identity differs")
    windows = spec["arms"][arm]["windows"]
    require(windows and windows[0] == original[0] and
            all(isinstance(w, list) and len(w) == 3 and all(type(v) is int for v in w)
                and 0 <= w[0] <= w[1] < 20 and 1 <= w[2] <= 24 for w in windows),
            "invalid amended W3 window")
    require([b for first, last, _ in windows for b in range(first, last + 1)] == list(range(20))
            and all(any(a <= first <= last <= b for a, b, _ in original) for first, last, _ in windows),
            "amended windows must partition each frozen range and cover every batch")
    return windows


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
        self.fixture = fixture
        self.job = read_json(root / "job.json")
        j = self.job
        require(j.get("profile") == ("fixture" if fixture else "primary"), "job profile and runtime mode differ")
        require(j.get("arm") in ("CLI", "CLI-I", "C-CLI") and j.get("workload") in WORKLOADS, "invalid arm/workload")
        require(j.get("spec_sha256") == SPEC_SHA256, "frozen trainer spec pin differs")
        choice = read_json(root / "selection.json")
        if not fixture:
            option_file = Path(__file__).resolve().parents[3] / "docs/research/CLI_PG_REPLICATION_OPTIONS.json"
            design = read_json(option_file)
            require(j.get("seed") == design["seed"] and j.get("option") in design["options"],
                    "unregistered seed or replication option")
            require(j.get("options_sha256") == sha_file(option_file), "window design checksum differs")
            self.design = design["options"][j["option"]]["workloads"][j["workload"]]
            require(j["arm"] in self.design["arms"] and j.get("b_max") == choice.get("b_max") == 500,
                    "unadmitted arm or capacity")
            require(j.get("plan_sha256") == design["ledgers"][j["workload"]], "plan differs from the window design")
            if j["arm"] == "C-CLI":
                require(j.get("c1_sha256") == C1_SHA256, "centroid addendum pin differs")
            self.windows = execution_windows(option_file, j["option"], j["workload"], j["arm"], self.design["windows"])
            require(j.get("window") in [w[:2] for w in self.windows], "unregistered batch window")
            self.audit = design["audit_per_panel"]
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
        window = j.get("window", [0, len(self.batches) - 1])
        require(isinstance(window, list) and len(window) == 2 and all(type(i) is int for i in window)
                and 0 <= window[0] <= window[1] < len(self.batches), "invalid batch window")
        self.first, self.last = window
        if fixture:
            self.audit = j.get("audit", 0)
            require(type(self.audit) is int and self.audit >= 0, "invalid fixture audit")
            self.panels = tuple(j.get("panels", self.panels))
        else:
            self.panels = tuple(self.design["panels"])

        if not fixture:
            require(self.rows == 1_000_000 and len(self.batches) == count, "non-primary plan scope")
        require([b["index"] for b in self.batches] == list(range(len(self.batches))),
                "batch order mismatch")
        corpus_path = pinned_file(root, "corpus.f16le", j["corpus_sha256"])
        require(corpus_path.stat().st_size == self.rows * self.dims * 2, "corpus byte count mismatch")
        self.corpus = np.memmap(corpus_path, dtype="<f2", mode="r", shape=(self.rows, self.dims))

    def grid_for(self, batch, panel):
        return self.grid if self.fixture else tuple(self.design["grids"][str(batch)][panel])

    def budgets(self, batch, panel, position, size):
        grid = self.grid_for(batch, panel)
        # Spread fixed sample positions across the ordered query IDs.
        # A zero audit size retains full audit for the legacy fixture.
        n = min(self.audit or size, size)
        selected = position == ((position * n + size - 1) // size) * size // n
        return (*grid, self.exhaustive) if selected else grid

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
