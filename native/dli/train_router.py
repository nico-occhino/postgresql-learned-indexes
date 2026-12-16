"""Train a temporal level router from one immutable, ordered halfvec snapshot.

Run from the repository root as python -m native.dli.train_router.
Training runs outside PostgreSQL. Index posting placement and retrieval belong
to the native AM. The input snapshot must contain only maintenance sources.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import time

import numpy as np

from .temporal_policy import sample_size


HIDDEN = 128
EPOCHS = 10
BATCH_SIZE = 256
LEARNING_RATE = 0.001
MAX_BUCKETS = 32768
MAX_MODEL_BYTES = 16 * 1024 * 1024


def normalize_halfvec(vectors):
    """Convert raw stored halfvec to the router's normalized input representation."""
    x = vectors.astype(np.float64)
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    if not np.isfinite(x).all() or np.any(norms == 0):
        raise ValueError("router input must be finite with nonzero norms")
    return np.ascontiguousarray((x / norms).astype(np.float32).astype(np.float16).astype(np.float32))


def router_input(vectors, metric):
    """Cosine routers see normalized rows. L2 and IP routers see stored rows."""
    if metric == "cosine":
        return normalize_halfvec(vectors)
    if metric not in ("euclid", "dot"):
        raise ValueError("unknown router metric")
    x = np.ascontiguousarray(vectors.astype(np.float32))
    if not np.isfinite(x).all():
        raise ValueError("router input must be finite")
    return x


def cluster(x, buckets, seed, metric):
    """Teacher labels. L2: smallest distance. IP: largest dot product, plain means."""
    import faiss

    dimensions = x.shape[1]
    if metric != "dot":
        clustering = faiss.Kmeans(dimensions, buckets, seed=seed, spherical=metric == "cosine")
        clustering.train(x)
        index = clustering.index
    else:
        params = faiss.ClusteringParameters()
        params.seed = seed
        clustering = faiss.Clustering(dimensions, buckets, params)
        index = faiss.IndexFlatIP(dimensions)
        clustering.train(x, index)
    return index.search(x, 1)[1].reshape(-1)


def export_model(model, dimensions, buckets):
    """Use the little-endian LMI1 format consumed by the existing C decoder."""
    params = model.state_dict()
    layers = [params[name].cpu().numpy().astype("<f4", copy=False)
              for name in ("0.weight", "0.bias", "2.weight", "2.bias")]
    if not all(np.isfinite(layer).all() for layer in layers):
        raise ValueError("trained model contains non-finite values")
    return struct.pack("<4sIII", b"LMI1", dimensions, HIDDEN, buckets) + b"".join(
        layer.tobytes(order="C") for layer in layers
    )


def sample_indices(population, buckets, seed, threads):
    """Return the original torch permutation prefix in training order."""
    import torch

    torch.set_num_threads(threads)
    samples = sample_size(population, buckets)
    return torch.randperm(population, generator=torch.Generator().manual_seed(seed))[:samples].numpy()


def train(vectors, buckets, seed, threads, *, population=None, ordinals=None, metric="cosine"):
    # Keep optional training dependencies out of the policy and legacy suites.
    import faiss
    import torch
    from torch import nn
    from torch.utils.data import DataLoader, TensorDataset

    if vectors.ndim != 2 or vectors.dtype != np.dtype("<f2") or threads < 1:
        raise ValueError("expected an ordered Float16 matrix and at least one thread")
    rows, dimensions = vectors.shape
    population = rows if population is None else population
    if not 1 <= dimensions <= 2000 or not 1 <= buckets <= MAX_BUCKETS:
        raise ValueError("dimensions or buckets exceed the current native model format")
    size = 16 + 4 * (HIDDEN * (dimensions + 1) + buckets * (HIDDEN + 1))
    if size > MAX_MODEL_BYTES:
        raise ValueError("native model would exceed the model byte limit")
    samples = sample_size(population, buckets)
    faiss.omp_set_num_threads(threads)
    torch.set_num_threads(threads)

    started = time.perf_counter()
    # A fresh seed per event makes a training attempt reproducible in isolation.
    # The experiment must record both the event seed and the snapshot ordering.
    if ordinals is None:
        if rows != population:
            raise ValueError("training population and full source differ")
        indices = sample_indices(population, buckets, seed, threads)
        selected = vectors[indices]
    else:
        if rows != samples or ordinals.shape != (samples,):
            raise ValueError("preselected training rows do not match the sample policy")
        indices = ordinals
        selected = vectors
    raw_sample_sha256 = hashlib.sha256(memoryview(np.ascontiguousarray(selected)).cast("B")).hexdigest()
    x = router_input(selected, metric)
    del selected
    sampled = time.perf_counter()
    labels = cluster(x, buckets, seed, metric)
    if np.any(labels < 0) or np.any(labels >= buckets):
        raise ValueError("clustering produced an invalid bucket label")
    clustered = time.perf_counter()

    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(seed)
        model = nn.Sequential(nn.Linear(dimensions, HIDDEN), nn.ReLU(), nn.Linear(HIDDEN, buckets))
        optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
        loss = nn.CrossEntropyLoss()
        loader = DataLoader(
            TensorDataset(torch.from_numpy(x), torch.from_numpy(labels)),
            batch_size=BATCH_SIZE, shuffle=True, generator=torch.Generator().manual_seed(seed),
        )
        for _ in range(EPOCHS):
            for batch, target in loader:
                optimizer.zero_grad()
                loss(model(batch), target).backward()
                optimizer.step()
    payload = export_model(model, dimensions, buckets)
    if len(payload) != size:
        raise ValueError("exported model length does not match its shape")
    record = {
        "shape":[dimensions,HIDDEN,buckets], "population":population,
        "sample_count":samples, "sample_order_sha256":hashlib.sha256(indices.astype("<i8").tobytes()).hexdigest(),
        "sample_sha256":raw_sample_sha256, "seed":seed, "threads":threads, "epochs":EPOCHS, "batch_size":BATCH_SIZE,
        "learning_rate":LEARNING_RATE, "training_invocations":1, "metric":metric,
        "model_sha256":hashlib.sha256(payload).hexdigest(), "format":"LMI1",
        "sampling_seconds":sampled-started, "clustering_seconds":clustered-sampled,
        "model_fit_and_export_seconds":time.perf_counter()-clustered,
        "versions":{"numpy":np.__version__,"torch":torch.__version__,"faiss":faiss.__version__},
    }
    return payload, record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="ordered halfvec .npy matrix")
    parser.add_argument("output", type=Path)
    parser.add_argument("--buckets", type=int, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--threads", type=int, default=1)
    args = parser.parse_args()
    with args.snapshot.open("rb") as stream:
        source_digest = hashlib.file_digest(stream,"sha256").hexdigest()
    vectors = np.load(args.snapshot,mmap_mode="r",allow_pickle=False)
    payload, record = train(vectors,args.buckets,args.seed,args.threads)
    record["snapshot_sha256"] = source_digest
    args.output.mkdir()
    (args.output / "router.bin").write_bytes(payload)
    (args.output / "training.json").write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
