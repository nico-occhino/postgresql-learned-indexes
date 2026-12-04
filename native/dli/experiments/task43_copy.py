"""Binary COPY of pinned halfvec rows and their shared filter payloads.

Inputs are 1-based point IDs and arrays indexed by corpus row (ID minus one).
This function checks values and shape; callers must separately verify source
and plan hashes, shard placement and committed live-set membership.
"""
import struct
import numpy as np

HEADER = b"PGCOPY\n\xff\r\n\0" + struct.pack(">ii", 0, 0)
TRAILER = struct.pack(">h", -1)


def copy_chunks(ids, vectors, payload_r, payload_rc, *, chunk_size=5000):
    if type(chunk_size) is not int or chunk_size <= 0:
        raise ValueError("invalid chunk size")
    ids = list(ids)
    if any(type(x) is not int or x <= 0 or x > 2**31 - 1 for x in ids):
        raise ValueError("point IDs must be positive SQL int32 values")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate point ID")
    if (vectors.ndim != 2 or not 1 <= vectors.shape[1] <= 16000
            or vectors.dtype.kind != "f" or vectors.dtype.itemsize != 2):
        raise ValueError("corpus must be a two-dimensional Float16 matrix")
    payload_r, payload_rc = np.asarray(payload_r), np.asarray(payload_rc)
    if payload_r.ndim != 1 or payload_rc.ndim != 1 or len(payload_r) != len(vectors) or len(payload_rc) != len(vectors):
        raise ValueError("payload and corpus sizes differ")
    if ids and max(ids) > len(vectors):
        raise ValueError("point ID outside corpus")
    dim = vectors.shape[1]
    dtype = np.dtype([
        ("fields", ">i2"), ("id_len", ">i4"), ("id", ">i4"),
        ("vector_len", ">i4"), ("dim", ">i2"), ("reserved", ">i2"),
        ("vector", ">f2", (dim,)), ("r_len", ">i4"), ("r", ">i4"),
        ("rc_len", ">i4"), ("rc", ">i4"),
    ])
    yield HEADER
    for start in range(0, len(ids), chunk_size):
        group = ids[start:start + chunk_size]
        index = np.asarray(group, dtype=np.int64) - 1
        values = np.asarray(vectors[index])
        r, rc = payload_r[index], payload_rc[index]
        if not np.isfinite(values).all() or not np.any(values != 0, axis=1).all():
            raise ValueError("cosine corpus rows must be finite and nonzero")
        if (not np.issubdtype(r.dtype, np.integer) or not np.issubdtype(rc.dtype, np.integer)
                or np.any(r < 0) or np.any(r >= 10000) or np.any(rc < 0) or np.any(rc >= 100)):
            raise ValueError("invalid filter payload values")
        rows = np.zeros(len(group), dtype=dtype)
        rows["fields"], rows["id_len"], rows["id"] = 4, 4, group
        rows["vector_len"], rows["dim"], rows["vector"] = 4 + 2 * dim, dim, values
        rows["r_len"], rows["r"] = 4, r
        rows["rc_len"], rows["rc"] = 4, rc
        yield rows.tobytes()
    yield TRAILER


def copy_to_live(db, ids, vectors, payload_r, payload_rc):
    """Write all columns to the caller's transaction; do not commit it."""
    with db.cursor().copy(
        "COPY live (id, embedding, payload_r, payload_rc) FROM STDIN (FORMAT binary)"
    ) as stream:
        for chunk in copy_chunks(ids, vectors, payload_r, payload_rc):
            stream.write(chunk)
