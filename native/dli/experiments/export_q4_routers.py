"""Extract original LMI1 bytes from a stopped, verified Q4 replay cluster."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

PAGE_BYTES = 8192
SEGMENT_BLOCKS = (1 << 30) // PAGE_BYTES
PAGE_HEADER = 24
DIRECTORY = struct.Struct("<IHH8I4q4i32sI4x")
MODEL_HEADER = struct.Struct("<4sIII")
EMPTY_BLOCK = 0xFFFFFFFF
SOURCE_BINARY = "d12671f7fe2226f318474f65d1bd2190285f963600619293c7cf9c1bf5e32164"
SCHEDULES = ("postgres_schedule", "qdrant_schedule")
BATCHES = (10, 11, 12)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def crc32c_table():
    values = []
    for byte in range(256):
        for _ in range(8):
            byte = (byte >> 1) ^ (0x82F63B78 if byte & 1 else 0)
        values.append(byte)
    return values


CRC_TABLE = crc32c_table()


def crc32c(data):
    value = 0xFFFFFFFF
    for byte in data:
        value = CRC_TABLE[(byte ^ value) & 0xFF] ^ (value >> 8)
    return value ^ 0xFFFFFFFF


def page_at(base, block):
    segment, local = divmod(block, SEGMENT_BLOCKS)
    part = base if segment == 0 else base.with_name(f"{base.name}.{segment}")
    if not part.is_file() or part.stat().st_size < (local + 1) * PAGE_BYTES:
        return b""
    with part.open("rb") as f:
        f.seek(local * PAGE_BYTES)
        return f.read(PAGE_BYTES)


def find_relation(db, event):
    wanted = bytes.fromhex(event["model_sha256"])
    candidates = []
    for candidate in (db / "base").glob("*/*"):
        if not candidate.name.isdecimal() or not candidate.is_file():
            continue
        page = page_at(candidate, event["model_root"])
        if page and page[PAGE_HEADER + 88:PAGE_HEADER + 120] == wanted:
            candidates.append(candidate)
    if len(candidates) != 1:
        raise ValueError(f"expected exactly one original model relation, found {candidates}")
    return candidates[0]


def extract(base, event):
    root = event["model_root"]
    block, total, component, owner = root, None, None, None
    wanted = bytes.fromhex(event["model_sha256"])
    payload = bytearray()
    while block != EMPTY_BLOCK:
        page = page_at(base, block)
        if len(page) != PAGE_BYTES:
            raise ValueError("truncated model page")
        fields = DIRECTORY.unpack_from(page, PAGE_HEADER)
        (magic, version, kind, oid, space, database, relation, self, nxt,
         model_root, buffer, identity, unused_buffer, unused_model, rows,
         dimensions, first, count, size, model_sha, checksum) = fields
        b = PAGE_HEADER + DIRECTORY.size
        lower, upper, special = struct.unpack_from("<HHH", page, 12)
        if ((magic, version, kind) != (0x444C4944, 3, 3)
                or (space, database, relation) != (1663, int(base.parent.name), int(base.name))
                or self != block or model_root != EMPTY_BLOCK or buffer or unused_buffer
                or unused_model or rows or identity <= 0 or oid <= 0
                or dimensions != 768 or model_sha != wanted or first != len(payload)
                or not (0 < count <= PAGE_BYTES - b and 16 <= size <= 64 * 1024 * 1024)
                or lower != b + count or upper != PAGE_BYTES or special != PAGE_BYTES
                or first + count > size or (nxt != EMPTY_BLOCK and not 0 < nxt < block)
                or (total is not None and (size, identity, oid) != (total, component, owner))):
            raise ValueError(f"invalid LMI1 model page {block} in {base.name}")
        chunk = page[b:b + count]
        if crc32c(page[PAGE_HEADER:PAGE_HEADER + 120] + chunk) != checksum:
            raise ValueError(f"model page CRC32C differs at {block}")
        payload.extend(chunk)
        total, component, owner, block = size, identity, oid, nxt
    if len(payload) != total or hashlib.sha256(payload).digest() != wanted:
        raise ValueError("extracted model disagrees with recorded training digest")
    magic, d, h, k = MODEL_HEADER.unpack_from(payload)
    if magic != b"LMI1" or d != 768 or k != event["buckets"] or not 1 <= h <= 2048:
        raise ValueError("unexpected LMI1 shape")
    if len(payload) != 16 + 4 * (d * h + h + h * k + k):
        raise ValueError("unexpected LMI1 length")
    return bytes(payload), [d, h, k], component


def read_rows(path):
    with path.open() as f:
        return [json.loads(line) for line in f]


def run(source, phase3, output):
    db = source / "db"
    if (db / "postmaster.pid").exists():
        raise ValueError("export requires the original stopped private replay database")
    subprocess.run(["sha256sum", "--quiet", "-c", "ARTIFACTS.SHA256"], cwd=source, check=True)
    binary = source / "runtime/usr/lib/postgresql/18/lib/vector.so"
    if digest(binary) != SOURCE_BINARY:
        raise ValueError("replay binary differs from the frozen R3 release")
    plan = json.loads(phase3.read_text())
    if (plan["scenario"], plan["seed"], plan["rows"]) != ("shift", 20261121, 1_000_000):
        raise ValueError("not the frozen Phase 3 Shift plan")
    logs = (source / "progress.log").read_text()
    counts = {(schedule, int(batch)): (int(live), int(count)) for schedule, batch, live, count in
              re.findall(r"(\w+) batch=(\d+) live=(\d+) publications=(\d+)", logs)}
    diagnostic = source / "diagnostic"
    captures = {(row["schedule"], row["batch"]): row for row in read_rows(diagnostic / "captures.jsonl")
                if row.get("phase") == "snapshot"}
    output.mkdir(parents=True)
    snapshots, files = [], {}
    for schedule in SCHEDULES:
        ledger = read_rows(diagnostic / f"{schedule}-publications.jsonl")
        base = find_relation(db, ledger[0])
        for batch in BATCHES:
            capture = captures[schedule, batch]
            live, count = counts[schedule, batch]
            if (live, capture["live_sha256"]) != (plan["batches"][batch]["live_count"],
                                                   plan["batches"][batch]["live_sha256"]):
                raise ValueError("snapshot live ledger differs from Phase 3")
            active = {}
            for i, event in enumerate(ledger[:count], start=1):
                if not event["published"] or event["iteration"] != i or event["generation"] != i + 1:
                    raise ValueError("publication ledger is not a complete prefix")
                target = event["target_level"]
                active = {k: row for k, row in active.items() if k > target}
                active[target] = event
            topology = [[k, event["buckets"], event["entries"]] for k, event in sorted(active.items())]
            if len(ledger) < count or topology != capture["topology"] or sum(x[2] for x in topology) + capture["buffer"] != live:
                raise ValueError("reconstructed topology differs from original capture")
            levels = []
            for level, event in sorted(active.items()):
                raw, shape, component = extract(base, event)
                relative = f"{schedule}/batch_{batch:02d}/level_{level}.lmi1"
                path = output / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                pin = digest(path)
                files[relative] = pin
                levels.append({"level": level, "entries": event["entries"], "model_root": event["model_root"],
                               "model_component": component, "shape": shape, "file": relative,
                               "bytes": len(raw), "sha256": pin})
            snapshots.append({"schedule": schedule, "batch": batch, "generation": count + 1,
                              "live_count": live, "live_sha256": capture["live_sha256"],
                              "buffer_count": capture["buffer"], "levels": levels})
    manifest = {"source_binary_sha256": SOURCE_BINARY, "source_artifacts_sha256": digest(source / "ARTIFACTS.SHA256"),
                "phase3_plan_sha256": digest(phase3), "format": "LMI1, little-endian",
                "snapshots": snapshots}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    files["manifest.json"] = digest(output / "manifest.json")
    (output / "SHA256SUMS").write_text("".join(f"{pin}  {name}\n" for name, pin in sorted(files.items())))
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=output, check=True)
    print(f"{len(snapshots)} snapshots, {len(files) - 1} routers, SHA256SUMS {digest(output / 'SHA256SUMS')}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "phase3_plan", "output"):
        p.add_argument(arg, type=Path)
    scope = p.parse_args()
    run(scope.source, scope.phase3_plan, scope.output)


if __name__ == "__main__":
    main()
