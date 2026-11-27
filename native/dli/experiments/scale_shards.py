"""Verify the archived I1 plan and hash sorted global IDs for each Q11 shard."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from struct import iter_unpack, pack

MASK = (1 << 64) - 1
PLAN_SHA256 = "49cbbd6baa9ae6f74e1cf030257788ee9bfe09fbe0706b322eff3646da0dc058"
ARCHIVE_SHA256 = "86b1a8f5b248ace3fae50231181c8d4cf1bc743c7db786ee3a4833e35683c91f"


def splitmix64(point_id: int) -> int:
    """Apply the shared mixer with unsigned 64-bit wrap at every arithmetic step."""
    if not 0 <= point_id <= MASK:
        raise ValueError("point ID outside u64")
    value = (point_id + 0x9E3779B97F4A7C15) & MASK
    value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & MASK
    return value ^ (value >> 31)


def digest_ids(ids, encoding):
    digest = hashlib.sha256()
    for point_id in ids:
        digest.update(pack(encoding, point_id))
    return digest.hexdigest()


def verify_plan(archive):
    manifest = (archive / "ARTIFACTS.SHA256").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("archive manifest differs from the verified I1 input")
    entries = {}
    for line in manifest.decode("ascii").splitlines():
        checksum, relative = line.split("  ", 1)
        if relative.startswith("./plan/"):
            if relative in entries or not re.fullmatch("[a-f0-9]{64}", checksum):
                raise ValueError("bad plan manifest entry")
            entries[relative] = checksum

    def payload(path):
        relative = f"./plan/{path}"
        data = (archive / relative).read_bytes()
        if hashlib.sha256(data).hexdigest() != entries[relative]:
            raise ValueError(f"plan input checksum mismatch: {path}")
        return data

    raw = payload("plan.json")
    if hashlib.sha256(raw).hexdigest() != PLAN_SHA256:
        raise ValueError("unexpected plan")
    for relative in entries:
        payload(relative.removeprefix("./plan/"))
    plan = json.loads(raw)
    if (plan["scenario"], plan["rows"], plan["seed"], len(plan["batches"])) != (
        "insert_only", 1_000_000, 20261121, 21
    ):
        raise ValueError("expected all 21 I1 Insert-only snapshots")

    live = set()
    for index, batch in enumerate(plan["batches"]):
        if index != batch["index"]:
            raise ValueError("nonconsecutive batches")
        directory = f"batch_{index:02d}"
        inserts = [item[0] for item in iter_unpack("<I", payload(f"{directory}/insert.u32"))]
        if batch["deletes"] or payload(f"{directory}/delete.u32"):
            raise ValueError("I1 must be insert-only")
        if (len(inserts) != batch["inserts"] or len(set(inserts)) != len(inserts)
                or live.intersection(inserts) or not all(1 <= item <= plan["rows"] for item in inserts)):
            raise ValueError("invalid I1 inserts")
        live.update(inserts)
        # The existing R3 ledger hashes u32 IDs. The new shard protocol widens
        # the same global IDs to u64; neither representation rebases the IDs.
        if len(live) != batch["live_count"] or digest_ids(sorted(live), "<I") != batch["live_sha256"]:
            raise ValueError(f"snapshot ledger mismatch at batch {index}")
    if len(live) != 1_000_000:
        raise ValueError("I1 final snapshot is incomplete")
    return live, plan["batches"][-1]["live_sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    live, ledger = verify_plan(args.archive)
    shards = [[] for _ in range(4)]
    for point_id in sorted(live):
        shards[splitmix64(point_id) % 4].append(point_id)
    print(json.dumps({
        "plan": "I1-insert_only-20261121",
        "plan_sha256": PLAN_SHA256,
        "archive_job_id": "25998622.pbs-m1",
        "archive_manifest_sha256": ARCHIVE_SHA256,
        "final_live_u32le_sha256": ledger,
        "shard_encoding": "ascending global IDs, uint64 little-endian",
        "shards": [{"shard": f"s{index}", "size": len(ids), "sha256": digest_ids(ids, "<Q")}
                   for index, ids in enumerate(shards)],
    }, indent=2))


if __name__ == "__main__":
    main()
