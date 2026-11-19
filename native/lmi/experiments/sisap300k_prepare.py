"""Prepare binary COPY inputs from the complete SISAP23 300K corpus."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from qdrant_router import load_router

WARMUP = range(20, 40)
VALIDATION = range(1000, 1040)
TEST = range(2000, 2080)
ROUTER_PIN = {
    "shape": [768, 512, 548],
    "qdrant_router_sha256": "7eaf296d1ef775ea2bba246dd43612615c7da3967395e96baf3cdcf9563f9bf3",
    "qdrant_state_sha256": "3cc430946b8f39f970c4909b47d9e180df3790d8bed3b96c56ce9f1a9f0ce864",
    "model_sha256": "f6bb94054ca77bb5c460a355bcbcbfb2a0f3c52bcaba6ee754a057db08379d38",
}


def check_router_pin(meta):
    if any(meta.get(key) != value for key, value in ROUTER_PIN.items()):
        raise ValueError("frozen SISAP23 300K router does not match the published pin")


def write_copy(path, rows, dimensions, precision):
    scalar = ">f2" if precision == "halfvec" else ">f4"
    dtype = np.dtype([("fields", ">i2"), ("id_bytes", ">i4"), ("id", ">i4"),
                      ("embedding_bytes", ">i4"), ("dim", ">i2"), ("reserved", ">i2"),
                      ("vector", scalar, (dimensions,))])
    digest = hashlib.sha256()
    with path.open("xb") as stream:
        def write(data):
            stream.write(data)
            digest.update(data)

        write(b"PGCOPY\n\xff\r\n\0" + struct.pack(">ii", 0, 0))
        start = 1
        for block in rows:
            if not np.isfinite(block).all() or not np.all(np.any(block != 0, axis=1)):
                raise ValueError("invalid cosine input")
            batch = np.zeros(len(block), dtype=dtype)
            batch["fields"], batch["id_bytes"], batch["dim"] = 2, 4, dimensions
            batch["id"] = np.arange(start, start+len(block))
            batch["embedding_bytes"] = 4 + np.dtype(scalar).itemsize * dimensions
            batch["vector"] = block
            if not np.isfinite(batch["vector"]).all() or not np.all(np.any(batch["vector"] != 0, axis=1)):
                raise ValueError("invalid vector after storage conversion")
            write(batch.tobytes())
            start += len(block)
        write(struct.pack(">h", -1))
    return digest.hexdigest(), start - 1


def main():
    import h5py

    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("router", "corpus", "queries", "out"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    model, _, meta = load_router(args.router)
    check_router_pin(meta)
    args.out.mkdir()
    (args.out / "model.bin").write_bytes(model)
    (args.out / "model.csv").write_text('qdrant-v3-300k,\\x' + model.hex() + "\n", encoding="ascii")
    meta["panels"] = {name: list(ids) for name, ids in
                      (("warmup", WARMUP), ("validation", VALIDATION), ("test", TEST))}
    meta["binary_copy_sha256"] = {}
    with h5py.File(args.corpus) as db, h5py.File(args.queries) as source:
        emb = db["emb"]
        if emb.shape != (300_000, 768):
            raise ValueError("input is not the complete 300K corpus")
        meta["corpus_shape"] = list(emb.shape)
        meta["corpus_source_dtype"] = str(emb.dtype)
        meta["query_source_dtype"] = str(source["emb"].dtype)
        query = source["emb"][list(WARMUP)+list(VALIDATION)+list(TEST)]
        for precision in ("halfvec", "vector"):
            root = args.out / precision
            root.mkdir()
            for filename, blocks in (
                ("corpus.copy", (emb[i:i+4096] for i in range(0, len(emb), 4096))),
                ("queries.copy", (query,)),
            ):
                h, n = write_copy(root / filename, blocks, 768, precision)
                meta["binary_copy_sha256"][str(Path(precision)/filename)] = {"sha256": h, "rows": n}
    (args.out / "inputs.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(args.out)


if __name__ == "__main__":
    main()
