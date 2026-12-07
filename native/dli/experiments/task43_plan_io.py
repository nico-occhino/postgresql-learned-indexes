"""Checked access to shared A10 payload and filtered gold artifacts.

The plan hash must be pinned independently; a plan's own checksums do not
establish provenance. This module never executes SQL or certifies ANN plans.
"""
from hashlib import sha256
import json
from pathlib import Path
from struct import iter_unpack


def _digest(data):
    return sha256(data).hexdigest()


class CheckedPlan:
    def __init__(self, path, expected_sha256):
        self.path = Path(path).resolve()
        raw = self.path.read_bytes()
        if _digest(raw) != expected_sha256:
            raise ValueError("unrecognized plan")
        self.plan = json.loads(raw)
        self.root = self.path.parent

    def read(self, relative):
        entry = self.plan["files"].get(relative)
        if not isinstance(entry, str):
            raise ValueError("file is not pinned in plan")
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("plan path escapes root")
        data = path.read_bytes()
        if _digest(data) != entry:
            raise ValueError("file checksum mismatch")
        return data

    def payload(self, field):
        matches = [p for p in self.plan["payload_fields"] if p["key"] == field]
        if len(matches) != 1:
            raise ValueError("unknown or duplicate payload field")
        meta = matches[0]
        data = self.read(meta["file"])
        if _digest(data) != meta["sha256"] or len(data) != 2 * self.plan["rows"]:
            raise ValueError("bad payload metadata or length")
        return [v[0] for v in iter_unpack("<H", data)]

    def gold(self, batch, set_name, k_eff=None):
        meta = self.plan["batches"][batch]["sets"][set_name]
        # An unfiltered set has no k_eff in the plan; its caller states k = 30 explicitly.
        n, k = meta["n"], (meta["k_eff"] if k_eff is None else k_eff)
        if not 0 <= k <= 30:
            raise ValueError("invalid effective k")
        gold = self.read(meta["stored_gold"])
        ties = self.read(meta["tie"])
        offsets = self.read(meta["tie_offsets"])
        if len(gold) != n * 30 * 8 or len(offsets) != (n + 1) * 8 or len(ties) % 8:
            raise ValueError("invalid gold shape")
        ids = [x[0] for x in iter_unpack("<Q", gold)]
        members = [x[0] for x in iter_unpack("<Q", ties)]
        starts = [x[0] for x in iter_unpack("<Q", offsets)]
        if starts[0] != 0 or starts[-1] != len(members) or any(a > b for a, b in zip(starts, starts[1:])):
            raise ValueError("invalid tie offsets")
        rows = [ids[i * 30:(i + 1) * 30] for i in range(n)]
        if any(any(x == 0 for x in row[:k]) or any(x != 0 for x in row[k:]) for row in rows):
            raise ValueError("invalid padding")
        return {"k_eff": k, "gold": rows, "ties": [members[starts[i]:starts[i + 1]] for i in range(n)]}
