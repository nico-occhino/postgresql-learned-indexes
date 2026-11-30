"""Generate a 10K structured cosine corpus and a trained prototype router.

Training uses only a disjoint labelled sample. A signed-ReLU feature map
preserves the coordinates, then normalized sample-mean prototypes provide
the output weights. This is a small statistical control expressed as LMI1,
not a cross-entropy-trained Qdrant MLP.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import struct

SEED = 20261119
DIM = 128
BUCKETS = 8
ROWS = 10_000
WARMUPS = 20
QUERIES = 100


def sample(rng, label):
    v = [rng.gauss(0, 0.35) for _ in range(DIM)]
    v[label] += 2.5
    norm = math.sqrt(sum(x*x for x in v))
    return [x / norm for x in v]


def make_rows(path, rng, n):
    with open(path, "w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream)
        for key in range(1, n + 1):
            v = sample(rng, rng.randrange(BUCKETS))
            writer.writerow([key, "[" + ",".join(format(x, ".9g") for x in v) + "]"])


def fit():
    train = random.Random(SEED)
    means = []
    for label in range(BUCKETS):
        sums = [0.0] * DIM
        for _ in range(200):
            for col, value in enumerate(sample(train, label)):
                sums[col] += value
        norm = math.sqrt(sum(x*x for x in sums))
        means.append([x / norm for x in sums])

    # ReLU(x) - ReLU(-x) = x. Each output is a cosine prototype logit.
    hidden = 2 * DIM
    weights = [
        sign if i == j else 0.0
        for sign in (1.0, -1.0)
        for i in range(DIM)
        for j in range(DIM)
    ]
    weights += [0.0] * hidden
    for mean in means:
        weights.extend(mean)
        weights.extend(-x for x in mean)
    weights += [0.0] * BUCKETS
    return struct.pack("<4s3I", b"LMI1", DIM, hidden, BUCKETS) + struct.pack(
        f"<{len(weights)}f", *weights
    )


if __name__ == "__main__":
    make_rows("corpus.csv", random.Random(SEED + 1), ROWS)
    make_rows("queries.csv", random.Random(SEED + 2), WARMUPS + QUERIES)
    model = fit()
    with open("model-registry.csv", "w", newline="", encoding="ascii") as stream:
        csv.writer(stream).writerow(["benchmark", "\\x" + model.hex()])
    manifest = {
        "dims": DIM, "rows": ROWS, "buckets": BUCKETS,
        "warmup_queries": WARMUPS, "held_out_queries": QUERIES,
        "seeds": {"train": SEED, "corpus": SEED + 1, "queries": SEED + 2},
        "train_per_label": 200, "noise_sigma": 0.35, "cluster_offset": 2.5,
        "router": "normalized class sample means over signed ReLU coordinates",
        "sha256": {
            name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
            for name in ("corpus.csv", "queries.csv")
        } | {"model_binary": hashlib.sha256(model).hexdigest()},
    }
    Path("benchmark-inputs.json").write_text(json.dumps(manifest, indent=2) + "\n")
