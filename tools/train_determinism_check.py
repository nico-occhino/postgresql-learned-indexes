"""Local check: is the DLI router training (native/dli/train_router.py) reproducible for a fixed input?

    PYTHON -I train_determinism_check.py REPO_ROOT THREADS     (PYTHON = the sealed trainer environment)

Trains once on a fixed synthetic Float16 sample (5,000 x 768, generator seed 7) with the production settings (10
buckets, seed 43) and prints the model SHA-256 and the faiss k-means centroid SHA-256. Run it several times in fresh
processes, with THREADS = 4 (production) and 1, and with ATEN_CPU_CAPABILITY=default to force torch's non-SIMD kernels.
"""
import hashlib
import sys

import numpy as np

sys.path.insert(0, sys.argv[1])
from native.dli.train_router import train  # noqa: E402

import faiss  # noqa: E402
import torch  # noqa: E402

vectors = np.random.default_rng(7).standard_normal((5000, 768)).astype("<f2")
threads = int(sys.argv[2])
_, record = train(vectors, 10, 43, threads)
kmeans = faiss.Kmeans(768, 10, seed=43, spherical=True)
kmeans.train(vectors.astype("float32"))
print(threads, torch.backends.cpu.get_cpu_capability(), "model", record["model_sha256"][:12],
      "kmeans", hashlib.sha256(kmeans.centroids.tobytes()).hexdigest()[:12])
