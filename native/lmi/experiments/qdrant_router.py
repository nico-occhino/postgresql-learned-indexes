"""Import a Qdrant v3/router_format=1 three-layer router without retraining."""
import hashlib
import json
from pathlib import Path
import struct

import numpy as np


def load_router(index):
    index = Path(index)
    state = json.loads((index / "lmi_state.json").read_text())
    if (state["version"], state["router_format"], state["preprocessing"]) != (
        3, 1, "cosine_normalized"
    ):
        raise ValueError("expected Qdrant v3 cosine state, router_format=1")
    path = index / "lmi_router.bin"
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("router exceeds the native model limit")
    raw = path.read_bytes()
    cursor = 0

    def read(fmt):
        nonlocal cursor
        item, = struct.unpack_from(fmt, raw, cursor)
        cursor += struct.calcsize(fmt)
        return item

    def floats(count):
        nonlocal cursor
        a = np.frombuffer(raw, dtype="<f4", count=count, offset=cursor)
        cursor += 4 * count
        if not np.all(np.isfinite(a)):
            raise ValueError("nonfinite tensor")
        return a

    def linear():
        if read("<I") != 0:
            raise ValueError("expected linear layer")
        n, m = read("<Q"), read("<Q")
        if not (1 <= n <= 2048 and 1 <= m <= 32768) or read("<Q") != n * m:
            raise ValueError("invalid weight shape")
        w = floats(n * m).reshape(m, n)
        if read("<Q") != m:
            raise ValueError("invalid bias shape")
        return w, floats(m)

    if read("<Q") != 3:
        raise ValueError("expected Linear -> ReLU -> Linear")
    w1, b1 = linear()
    if read("<I") != 1:
        raise ValueError("expected ReLU")
    w2, b2 = linear()
    h, d = w1.shape
    b = w2.shape[0]
    if (cursor != len(raw) or d > 2000 or h > 2048 or w2.shape[1] != h
        or d != state["dimension"] or b != state["config"]["n_buckets"]):
        raise ValueError("state, dimensions or binary length disagree")
    model = struct.pack("<4s3I", b"LMI1", d, h, b) + b"".join(
        a.tobytes(order="C") for a in (w1, b1, w2, b2)
    )
    info = {
        "qdrant_router_sha256": hashlib.sha256(raw).hexdigest(),
        "qdrant_state_sha256": hashlib.sha256((index / "lmi_state.json").read_bytes()).hexdigest(),
        "model_sha256": hashlib.sha256(model).hexdigest(),
        "shape": [d, h, b],
        "qdrant_config": state["config"],
    }
    return model, (w1, b1, w2, b2), info


def ordered_logits(x, layers):
    """Independent golden implementation of Rust's scalar bias-first loop."""
    for w, bias in ((layers[0], layers[1]), (layers[2], layers[3])):
        scaled = w * x
        x = np.add.accumulate(np.column_stack((bias, scaled)), axis=1)[:, -1]
        if w is layers[0]:
            x = np.maximum(x, np.float32(0))
    return x
