"""External CPU training for draft CLI v3. The AM owns final assignments."""

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import struct

import faiss
import numpy as np
import torch
from torch import nn

from native.cli.policy import (
    dedrift_selection, entropy_trigger, growth_trigger, imbalance_trigger,
    initial_shape, recluster_shape, replay_quotas, split_shape,
)

FROZEN_SPEC_COMMIT = "2261ddded71a438baccd1aa1858d6ebe5a80a382"
FROZEN_SPEC_SHA256 = "8ad6afc0f3180001230fc5c0e040e28c5e2754dc23dd41d6a017a3b0e695de03"
VERSIONS = {"numpy": "2.2.6", "faiss": "1.11.0", "torch": "2.7.1+cpu"}
HEADER = struct.Struct("<4sIII")
MAX_BYTES = 64 * 1024 * 1024  # 16 MiB before the scale study of December 2026


@dataclass(frozen=True)
class Settings:
    seed: int = 42
    hidden: int = 128
    build_epochs: int = 30
    fine_tune_epochs: int = 20
    replay_numerator: int = 2
    replay_denominator: int = 100
    threads: int = 1


def faiss_dispatch() -> dict:
    # FAISS can silently fall back to its generic extension. The loaded
    # class identifies the actual extension, including AVX512-SPR builds.
    module = faiss.Clustering.__module__
    name = module.rsplit(".", 1)[-1]
    loaded = "GENERIC" if name == "swigfaiss" else name.removeprefix("swigfaiss_").upper()
    requested = os.environ.get("FAISS_OPT_LEVEL")
    if requested is not None and requested.upper() != loaded:
        raise RuntimeError(f"FAISS_OPT_LEVEL={requested!r} loaded {loaded}; refusing an unpinned run")
    return {"faiss_opt_level": loaded, "faiss_kernel_module": module,
            "faiss_compile_options": faiss.get_compile_options().strip(),
            "faiss_requested_opt_level": requested}


def configure_runtime(threads: int) -> dict:
    """Run once in a fresh trainer process, before creating torch work."""
    versions = {"numpy": np.__version__, "faiss": faiss.__version__, "torch": torch.__version__}
    if versions != VERSIONS or platform.python_version() != "3.12.14" or threads < 1:
        raise RuntimeError(f"unexpected trainer runtime: Python {platform.python_version()}, {versions}, {threads=}")
    dispatch = faiss_dispatch()
    faiss.omp_set_num_threads(threads)
    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    return {"versions": versions, "python": platform.python_version(), "architecture": platform.machine(),
            "torch_threads": torch.get_num_threads(), "torch_interop": torch.get_num_interop_threads(),
            "faiss_threads": faiss.omp_get_max_threads(), **dispatch}


def seed_for(seed: int, label: str) -> int:
    digest = hashlib.sha256(f"cli-pg-v3:{seed}:{label}".encode("ascii")).digest()
    return int.from_bytes(digest[:4], "little") & 0x7FFFFFFF


def digest_ids(ids: np.ndarray) -> str:
    return hashlib.sha256(ids.astype("<u8", copy=False).tobytes()).hexdigest()


def sample(pool: np.ndarray, count: int, ids: np.ndarray, seed: int, label: str, manifest: list) -> np.ndarray:
    realized = seed_for(seed, label)
    picked = np.sort(np.random.Generator(np.random.PCG64(realized)).choice(pool, count, replace=False))
    manifest.append({"stream": label, "seed": realized, "pool": len(pool), "count": count,
                     "ids_sha256_u64le": digest_ids(ids[picked])})
    return picked


def targets(vectors: np.ndarray, k: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    if not 1 <= k <= len(vectors):
        raise ValueError("spherical k-means needs one sample per cluster")
    # FAISS otherwise silently subsamples at max_points_per_centroid × k.
    # The upstream canonical draw is already the complete training sample.
    kmeans = faiss.Kmeans(vectors.shape[1], k, niter=20, spherical=True, nredo=1,
                          min_points_per_centroid=1, max_points_per_centroid=len(vectors), seed=seed)
    kmeans.train(vectors)
    centroids = kmeans.centroids
    _, labels = kmeans.index.search(vectors, 1)
    return centroids, labels[:, 0]


class Router(nn.Module):
    def __init__(self, dimensions: int, hidden: int, buckets: int):
        super().__init__()
        self.hidden = nn.Linear(dimensions, hidden)
        self.output = nn.Linear(hidden, buckets)

    def forward(self, vectors):
        return self.output(self.hidden(vectors).relu())

    def encode(self) -> bytes:
        d, h, b = self.hidden.in_features, self.hidden.out_features, self.output.out_features
        tensors = self.hidden.weight, self.hidden.bias, self.output.weight, self.output.bias
        if any(not torch.isfinite(t).all() for t in tensors):
            raise ValueError("nonfinite LMI1 weights")
        raw = HEADER.pack(b"LMI1", d, h, b) + b"".join(
            t.detach().numpy().astype("<f4", copy=False).tobytes() for t in tensors)
        if len(raw) > MAX_BYTES:
            raise ValueError("router exceeds native LMI1 byte limit")
        return raw

    @classmethod
    def decode(cls, raw: bytes):
        if not HEADER.size <= len(raw) <= MAX_BYTES:
            raise ValueError("invalid LMI1 length")
        magic, d, h, b = HEADER.unpack_from(raw)
        if (magic != b"LMI1" or not 1 <= d <= 2000 or not 1 <= h <= 2048 or not 1 <= b <= 32768
                or len(raw) != HEADER.size + 4 * (h * (d + 1) + b * (h + 1))):
            raise ValueError("invalid LMI1 shape")
        flat = np.frombuffer(raw, dtype="<f4", offset=HEADER.size)
        if not np.isfinite(flat).all():
            raise ValueError("invalid LMI1 tensors")
        model = cls(d, h, b)
        with torch.no_grad():
            start = 0
            for tensor in (model.hidden.weight, model.hidden.bias, model.output.weight, model.output.bias):
                end = start + tensor.numel()
                tensor.copy_(torch.from_numpy(flat[start:end].copy()).reshape(tensor.shape))
                start = end
        return model

    def expanded(self, donors: list[int]):
        """Keep all existing output rows and append exact pre-maintenance copies."""
        model = Router(self.hidden.in_features, self.hidden.out_features, self.output.out_features + len(donors))
        rows = list(range(self.output.out_features)) + donors
        with torch.no_grad():
            model.hidden.load_state_dict(self.hidden.state_dict())
            model.output.weight.copy_(self.output.weight[rows])
            model.output.bias.copy_(self.output.bias[rows])
        return model


@dataclass(frozen=True)
class CentroidRouter:
    centers: np.ndarray

    @classmethod
    def decode(cls, raw):
        magic, d, h, b = HEADER.unpack_from(raw)
        if (magic != b"CLC1" or h or not 1 <= d <= 2000 or not 1 <= b <= 32768
                or len(raw) != HEADER.size + 4 * d * b or len(raw) > MAX_BYTES):
            raise ValueError("invalid CLC1 shape")
        model = cls(np.frombuffer(raw, dtype="<f4", offset=HEADER.size).reshape(b, d))
        model.validate()
        return model

    def validate(self):
        norm = np.sum(self.centers.astype(np.float64) ** 2, axis=1)
        if not np.isfinite(norm).all() or np.any(abs(norm - 1) > 1e-5):
            raise ValueError("CLC1 requires finite unit centroids")

    def encode(self):
        self.validate()
        b, d = self.centers.shape
        raw = HEADER.pack(b"CLC1", d, 0, b) + self.centers.astype("<f4").tobytes()
        if len(raw) > MAX_BYTES:
            raise ValueError("router exceeds native CLC1 byte limit")
        return raw

    def logits(self, vectors):
        return vectors @ self.centers.T


def replace_centroids(centers, old_rows, labels, learned):
    """Replace reused stable IDs and append the remaining cluster centers."""
    for label, center in zip(labels, learned):
        if label in old_rows:
            centers[old_rows[label]] = center
        else:
            centers.append(center)


def fit(model: Router, data: np.ndarray, labels: np.ndarray, epochs: int, seed: int) -> None:
    if epochs < 1 or not len(data):
        raise ValueError("training requires examples and positive epochs")
    rng = np.random.Generator(np.random.PCG64(seed))
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    vectors = torch.from_numpy(data)
    labels_t = torch.as_tensor(labels, dtype=torch.long)
    for _ in range(epochs):
        permutation = rng.permutation(len(vectors))
        for start in range(0, len(vectors), 256):
            batch = permutation[start:start + 256]
            opt.zero_grad(set_to_none=True)
            torch.nn.functional.cross_entropy(model(vectors[batch]), labels_t[batch]).backward()
            opt.step()


@torch.no_grad()
def mean_entropy(model: Router, vectors: np.ndarray) -> float | None:
    if not len(vectors):
        return None
    values = []
    for start in range(0, len(vectors), 2048):
        logits = model(torch.from_numpy(vectors[start:start + 2048])).double()
        log_p = logits.log_softmax(dim=1)
        values.extend((-(log_p.exp() * log_p).sum(dim=1) / math.log(2)).tolist())
    return math.fsum(values) / len(values)


class RowsOnDemand:
    """Stored Float16 rows, normalized as router input only where they are read.

    The trainer uses samples and the inserted rows. Row i is corpus row i, so
    the caller must pass IDs 1 to n. Each read checks its own rows.
    """
    dtype = np.dtype(np.float32)
    ndim = 2

    def __init__(self, stored, count):
        self.stored, self.shape = stored, (count, stored.shape[1])

    def __len__(self):
        return self.shape[0]

    def __getitem__(self, index):
        index = np.asarray(index)
        if index.dtype == bool:
            index = np.flatnonzero(index)
        if len(index) and not 0 <= index.min() <= index.max() < len(self):
            raise IndexError("row outside the live prefix")
        out = np.empty((len(index), self.shape[1]), dtype=np.float32)
        for start in range(0, len(index), 65536):  # the stages of halfvec_l2_normalize
            wide = np.asarray(self.stored[index[start:start + 65536]]).astype(np.float32)
            norm = np.sqrt(np.sum(wide.astype(np.float64) ** 2, axis=1))
            if not np.isfinite(norm).all() or np.any(norm == 0):
                raise ValueError("expected finite nonzero rows")
            out[start:start + len(wide)] = (wide / norm[:, None]).astype("<f4").astype("<f2").astype(np.float32)
        return out


def check_input(ids: np.ndarray, vectors: np.ndarray) -> None:
    if isinstance(vectors, RowsOnDemand):
        if ids.ndim != 1 or ids.dtype.kind not in "ui" or len(ids) != len(vectors) or (
                len(ids) and (ids[0] != 1 or ids[-1] != len(ids) or np.any(ids[:-1] >= ids[1:]))):
            raise ValueError("rows on demand need the IDs 1 to n")
        return
    if (ids.ndim != 1 or ids.dtype.kind not in "ui" or len(ids) != len(vectors)
            or (len(ids) and ids[0] < 0) or np.any(ids[:-1] >= ids[1:])
            or vectors.ndim != 2 or vectors.dtype != np.float32 or not np.isfinite(vectors).all()
            or np.any(~np.any(vectors, axis=1))):
        raise ValueError("expected canonical IDs and finite nonzero float32 router inputs")


def build(ids: np.ndarray, vectors: np.ndarray, bucket_max: int, settings: Settings, *, centroid=False) -> tuple[bytes, dict]:
    check_input(ids, vectors)
    k, count = initial_shape(len(ids), bucket_max)
    if count < k or count == len(ids):
        raise ValueError("initial clustering requires both a viable sample and holdout")
    samples = []
    picked = sample(np.arange(len(ids)), count, ids, settings.seed, "build/sample", samples)
    kmeans_seed = seed_for(settings.seed, "build/cluster")
    init_seed = seed_for(settings.seed, "build/weights")
    shuffle_seed = seed_for(settings.seed, "build/shuffle")
    centers, labels = targets(vectors[picked], k, kmeans_seed)
    if centroid:
        return CentroidRouter(centers).encode(), {"path": "build", "bucket_ids": list(range(k)),
            "next_bucket": k, "buckets_last": k, "initial_entropy": None, "samples": samples,
            "cluster_seed": kmeans_seed, "routing": "centroid"}
    torch.manual_seed(init_seed)
    model = Router(vectors.shape[1], settings.hidden, k)
    fit(model, vectors[picked], labels, settings.build_epochs, shuffle_seed)
    holdout = np.ones(len(ids), dtype=bool)
    holdout[picked] = False
    raw = model.encode()
    return raw, {"path": "build", "bucket_ids": list(range(k)), "next_bucket": k, "buckets_last": k,
                 "initial_entropy": mean_entropy(model, vectors[holdout]), "samples": samples,
                 "cluster_seed": kmeans_seed, "init_seed": init_seed, "shuffle_seed": shuffle_seed}


def visible_insertions(inserted_ids: np.ndarray, live_ids: np.ndarray) -> np.ndarray:
    """Retain the plan order of inserts that survived the batch's deletes."""
    # Constant-R draws deletes after adding the batch, so a new ID may
    # also be deleted before maintenance. Entropy uses the visible cohort.
    return inserted_ids[np.isin(inserted_ids, live_ids)]


def maintain(ids: np.ndarray, vectors: np.ndarray, assignment: np.ndarray, inserted: np.ndarray,
             payload: bytes, state: dict, settings: Settings) -> tuple[bytes, dict]:
    check_input(ids, vectors)
    centroid = payload[:4] == b"CLC1"
    current = CentroidRouter.decode(payload) if centroid else Router.decode(payload)
    b, d = current.centers.shape if centroid else (current.output.out_features, current.hidden.in_features)
    allocated = state["bucket_ids"]
    old_rows = {bucket: i for i, bucket in enumerate(allocated)}
    next_id = state["next_bucket"]
    if (b != len(allocated) or allocated != sorted(set(allocated))
            or next_id <= allocated[-1] or len(assignment) != len(ids)
            or assignment.ndim != 1 or assignment.dtype.kind not in "iu"
            or not np.isin(assignment, allocated).all() or vectors.shape[1] != d
            or inserted.ndim != 1 or len(np.unique(inserted)) != len(inserted)
            or not np.isin(inserted, ids).all()):
        raise ValueError("model/map shape or snapshot membership mismatch")
    # One sort groups stored assignments. Per-bucket row order stays canonical.
    sizes = dict.fromkeys(allocated, 0)
    ordinal = np.searchsorted(allocated, assignment)
    grouped = np.argsort(ordinal, kind="stable")
    counts = np.bincount(ordinal, minlength=len(allocated))
    pools = dict(zip(allocated, np.split(grouped, np.cumsum(counts)[:-1])))
    sizes.update((bucket, len(pools[bucket])) for bucket in allocated)
    entropy = None if centroid else mean_entropy(current, vectors[np.searchsorted(ids, inserted)])
    growth = growth_trigger(len(allocated), state["buckets_last"])
    drift = None if centroid else (imbalance_trigger(tuple(sizes.values())) if state["imbalance"]
             else entropy_trigger(entropy, state["initial_entropy"]))
    recluster = bool(len(ids) and (growth or drift))
    b_max = state["bucket_max"]
    if recluster:
        affected = dedrift_selection(sizes, b_max)
        groups = [affected] if affected else []
    else:
        affected = tuple(bucket for bucket in allocated if sizes[bucket] > b_max)
        groups = [(bucket,) for bucket in affected]

    numerator, denominator = settings.replay_numerator, settings.replay_denominator
    if not 0 <= numerator <= denominator or denominator <= 0 or settings.fine_tune_epochs < 1:
        raise ValueError("invalid replay fraction or fine-tune epoch count")
    manifest = {"spec_commit": FROZEN_SPEC_COMMIT, "spec_sha256": FROZEN_SPEC_SHA256,
                "replay_fraction": [numerator, denominator], "replay_target": len(ids) * numerator // denominator,
                "replay_eligible": 0, "replay_rows": 0,
                "fine_tune_epochs_configured": settings.fine_tune_epochs, "fine_tune_epochs_run": 0,
                "path": "recluster" if recluster else "split", "generation": state["generation"],
                "affected": list(affected), "entropy": entropy, "growth": growth, "drift": drift,
                "live": len(ids), "recluster": bool(groups and recluster), "samples": [],
                "clusters": [], "replay_quotas": {}, "bucket_ids": list(allocated)}
    if centroid:
        manifest.update(routing="centroid", replay_fraction=None, replay_target=None, replay_eligible=None,
                        replay_rows=None, fine_tune_epochs_configured=None, fine_tune_epochs_run=None)
    if not len(ids):
        manifest["path"] = "idle_empty"
        return payload, manifest
    output_ids = list(allocated)
    donors = []
    replacement = list(current.centers) if centroid else None
    partitions = []
    labels = []
    # Namespace streams by committed generation and plan batch. No operation
    # shares randomness with the build, an independent sample, or an optimizer.
    prefix = f"maintenance/{state['generation']}/{state['batch']}"
    for group in groups:
        pool = np.sort(np.concatenate([pools[bucket] for bucket in group]))
        k, count = recluster_shape(len(pool), b_max) if recluster else split_shape(len(pool), b_max)
        stream = prefix + ("/pooled" if recluster else f"/split/{group[0]}")
        picked = sample(pool, count, ids, settings.seed, stream + "/sample", manifest["samples"])
        cluster_seed = seed_for(settings.seed, stream + "/cluster")
        learned, label = targets(vectors[picked], k, cluster_seed)
        reused = list(group[:k])
        added = list(range(next_id, next_id + k - len(reused)))
        next_id += len(added)
        output_ids.extend(added)
        if centroid:
            replace_centroids(replacement, old_rows, reused + added, learned)
        elif recluster:
            # Route the actual spherical k-means centroid. v3 intentionally
            # differs from cli_ablation's mean of assigned sample vectors.
            rounded_centroid = learned.astype("<f2").astype(np.float32)
            with torch.no_grad():
                parent = current(torch.from_numpy(rounded_centroid)).argmax(dim=1).tolist()
            donors.extend(parent[len(reused):])
        else:
            donors.extend([old_rows[group[0]]] * len(added))
        manifest["clusters"].append({"buckets": list(group), "k": k, "seed": cluster_seed,
                                     "labels": reused + added, "donors": [allocated[i] for i in donors[-len(added):]]
                                     if added else []})
        partitions.append(picked)
        labels.append(np.searchsorted(output_ids, np.asarray(reused + added)[label]))

    if groups and centroid:
        payload = CentroidRouter(np.asarray(replacement, dtype=np.float32)).encode()
    elif groups:
        quotas = replay_quotas(sizes, affected, numerator, denominator)
        manifest["replay_quotas"] = quotas
        manifest["replay_eligible"] = sum(sizes[bucket] for bucket in quotas)
        manifest["replay_rows"] = sum(quotas.values())
        for bucket, count in quotas.items():
            if count:
                picked = sample(pools[bucket], count, ids, settings.seed,
                                f"{prefix}/replay/{bucket}", manifest["samples"])
                partitions.append(picked)
                # The live census provides stored labels even when the
                # current router's argmax disagrees on untouched points.
                labels.append(np.full(count, old_rows[bucket], dtype=np.int64))
        model = current.expanded(donors)
        shuffle_seed = seed_for(settings.seed, prefix + "/shuffle")
        fit(model, vectors[np.concatenate(partitions)], np.concatenate(labels),
            settings.fine_tune_epochs, shuffle_seed)
        manifest["shuffle_seed"] = shuffle_seed
        manifest["fine_tune_epochs_run"] = settings.fine_tune_epochs
        payload = model.encode()
    elif all(sizes.values()):
        manifest["path"] = "noop"
    else:
        manifest["path"] = "remove_empty"
    manifest["bucket_ids"] = output_ids
    return payload, manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["build", "maintain"])
    parser.add_argument("--input", type=Path, required=True, help="NPZ with canonical ids and Float32 router inputs")
    parser.add_argument("--output", type=Path, required=True, help="new local artifact directory")
    parser.add_argument("--state", type=Path)
    parser.add_argument("--current-model", type=Path)
    parser.add_argument("--centroid", action="store_true")
    parser.add_argument("--bucket-max", type=int, default=1000)
    for name, default in asdict(Settings()).items():
        parser.add_argument("--" + name.replace("_", "-"), type=int, default=default)
    args = parser.parse_args()
    settings = Settings(**{key: getattr(args, key) for key in asdict(Settings())})
    runtime = configure_runtime(settings.threads)
    with np.load(args.input, allow_pickle=False) as dataset:
        if args.operation == "build":
            raw, manifest = build(dataset["ids"], dataset["vectors"], args.bucket_max, settings, centroid=args.centroid)
        else:
            if args.state is None or args.current_model is None:
                parser.error("maintenance requires --state and --current-model")
            raw, manifest = maintain(dataset["ids"], dataset["vectors"], dataset["assignment"], dataset["inserted"],
                                     args.current_model.read_bytes(), json.loads(args.state.read_text()), settings)
    with args.input.open("rb") as stream:
        input_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    manifest.update(settings=asdict(settings), runtime=runtime, input_sha256=input_digest,
                    model_sha256=hashlib.sha256(raw).hexdigest())
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "model.lmi1").write_bytes(raw)
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
