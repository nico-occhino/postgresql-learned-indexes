"""Flip a model weight bit in the disposable, stopped test relation only."""
import struct
from pathlib import Path
import sys

scratch = Path(sys.argv[1]).resolve()
relative = Path(sys.argv[2])
expected_version = int(sys.argv[3])
expected_lists = int(sys.argv[4]) if len(sys.argv) > 4 else 2
if (scratch.parent != Path("/tmp") or not scratch.name.startswith("lmi-stage1.")
    or relative.parts[0] != "base" or len(relative.parts) != 3
    or not all(x.isdecimal() for x in relative.parts[1:])
    or (scratch / "data" / "postmaster.pid").exists()):
    raise SystemExit("refusing non-disposable or running database")
path = scratch / "data" / relative
with path.open("r+b") as stream:
    # PostgreSQL 18 default 8 KiB, 24-byte page header, 12-byte IVF meta,
    # then LmiMeta {bytes, first, digest}. This is deliberately pinned.
    stream.seek(24)
    _, version, dims, lists, size, first = struct.unpack("<IIHHII", stream.read(20))
    if (version, dims, lists, size) != (expected_version, 2, expected_lists, 64) or first <= 1:
        raise ValueError("unexpected fixture model format")
    stream.seek(first * 8192 + 24)
    if stream.read(4) != b"LMI1":
        raise ValueError("model header does not match meta pointer")
    stream.seek(first * 8192 + 24 + 16)
    byte, = stream.read(1)
    stream.seek(-1, 1)
    stream.write(bytes([byte ^ 1]))
