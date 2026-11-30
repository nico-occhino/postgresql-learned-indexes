"""Flip one byte in a typed page of a stopped disposable PostgreSQL cluster."""
from pathlib import Path
import struct
import sys

scratch = Path(sys.argv[1]).resolve()
relative = Path(sys.argv[2])
block = int(sys.argv[3])
kind = sys.argv[4]
formats = {
    "posting": (0x444C4950, None),
    "anchor": (0x444C4942, None),
    "hierarchy": (0x444C4944, 1),
    "directory": (0x444C4944, 2),
    "model": (0x444C4944, 3),
}
if (scratch.parent != Path("/tmp") or not scratch.name.startswith("lmi-stage1.")
        or len(relative.parts) != 3 or relative.parts[0] != "base"
        or not all(part.isdecimal() for part in relative.parts[1:])
        or block <= 1 or (scratch / "data" / "postmaster.pid").exists()):
    raise SystemExit("refusing to modify a non-fixture relation or a running server")
path = scratch / "data" / relative
offset = block * 8192
with path.open("r+b") as stream:
    stream.seek(offset)
    page = stream.read(8192)
    lower = struct.unpack_from("<H", page, 12)[0]
    magic = struct.unpack_from("<I", page, 24)[0]
    page_magic, page_kind = formats[kind]
    if (len(page) != 8192 or magic != page_magic or not 32 < lower <= 8192
            or (page_kind is not None and struct.unpack_from("<H", page, 30)[0] != page_kind)):
        raise ValueError("unexpected typed fixture page layout")
    stream.seek(offset + lower - 1)
    stream.write(bytes([page[lower - 1] ^ 1]))
