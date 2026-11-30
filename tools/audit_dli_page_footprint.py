"""Reconcile a temporal DLI page census with an archived replay or stopped relation."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

from classify_dli_pages import BLCKSZ, classify, pages, segments

DIMENSIONS = 768
WIDTH = 6 + 2 * DIMENSIONS
POSTING_START = 112
CAPACITY = (BLCKSZ - POSTING_START) // WIDTH
DIRECTORY_START = 152
NO_BLOCK = 0xFFFFFFFF
BUFFER_ROWS = 5000
CURRENT = ("metapage_pages", "active_hierarchy_pages", "active_buffer_pages",
           "active_model_pages", "active_directory_pages", "active_posting_pages")
OTHER = ("fallback_pages", "reusable_pages", "pending_retired_pages",
         "unclassified_unreachable_pages")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text())


def rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def footprint(census, live, learned, buffer):
    require(census["block_bytes"] == BLCKSZ and live == learned + buffer, "unexpected census geometry")
    counts = {name: census[name] for name in CURRENT + OTHER}
    require(sum(counts.values()) == census["main_pages"], "page ownership does not reconcile")
    counts["current_graph_and_metapage"] = sum(counts[name] for name in CURRENT)
    counts["outside_current"] = census["main_pages"] - counts["current_graph_and_metapage"]
    counts["allocated"] = census["main_pages"]
    return {name: {"pages": n, "bytes": n * BLCKSZ, "bytes_per_live_tuple": n * BLCKSZ / live,
                   "share_of_allocated": n / census["main_pages"]}
            for name, n in counts.items()}


def packing(npages, live, slots):
    require(0 <= live <= slots <= npages * CAPACITY, "invalid posting population")
    return {"pages": npages, "non_tombstoned_slots": live, "physical_slots": slots,
            "slots_per_page": slots / npages if npages else None,
            "live_slots_per_page": live / npages if npages else None,
            "live_slot_fill": live / (npages * CAPACITY) if npages else None,
            "posting_page_bytes_per_live_tuple": npages * BLCKSZ / live if live else None,
            "mean_free_bytes": (npages * (BLCKSZ - POSTING_START) - slots * WIDTH) / npages if npages else None}


def publication_history(events, census, buffer, index_bytes):
    levels = {}
    retired_generation_counts = Counter()
    for i, event in enumerate(events, 1):
        require(event["iteration"] == i and event["generation"] == i + 1 and event["published"],
                "invalid publication history")
        level = event["target_level"]
        retired_generation_counts.update(k for k in levels if k <= level)
        levels = {k: n for k, n in levels.items() if k > level}
        levels[level] = event["entries"]
    n = len(events)
    retired = sum(e["posting_pages_retired"] for e in events)
    reused = sum(e["posting_pages_reused"] for e in events)
    new = sum(e["new_pages"] for e in events)
    # The first full buffer is retained as the build-time fallback. Later
    # full buffers have one anchor and one page for every five postings.
    superseded = (n - 1) * (1 + BUFFER_ROWS // CAPACITY)
    data_pages = n * (BUFFER_ROWS // CAPACITY) + (buffer + CAPACITY - 1) // CAPACITY
    require(retired - reused == census["reusable_pages"] and not census["pending_retired_pages"],
            "retired extents do not reconcile with the final reuse inventory")
    require(census["generation"] == n + 1 and census["main_pages"] * BLCKSZ == index_bytes
            and 3 + data_pages + new == census["main_pages"], "allocation ledger does not reconcile")
    require(census["fallback_pages"] == 2 + BUFFER_ROWS // CAPACITY, "unexpected fallback")
    return {"publications": n, "final_level_rows": levels, "retired_level_components": dict(retired_generation_counts),
            "learned_pages_retired_events": retired, "learned_pages_consumed_from_pool": reused,
            "learned_pages_left_in_pool": retired - reused,
            "superseded_buffer_pages_derived": superseded,
            "unclassified_remainder_derived": census["unclassified_unreachable_pages"] - superseded,
            "publication_new_pages": new, "mutable_posting_pages_appended": data_pages,
            "initial_pages": 3}


def archive(root, job):
    base = root / f"{job}.pbs-m1.metacentrum.cz"
    manifest = base / "ARTIFACTS.SHA256"
    lookup = {name.removeprefix("./"): pin for pin, name in
              (line.split(maxsplit=1) for line in manifest.read_text().splitlines())}
    require((base / "COMPLETE").read_text().strip() == base.name and not (base / "FAILED").exists(),
            "archive lacks a success marker")
    temporal = job == 25859979
    files = (("validation.json", "independent-validation.json", "quality-validation.json", "publications.jsonl")
             if temporal else ("validation.json", "replay/batches.jsonl", "replay/publications-e1.jsonl"))
    require(all(sha(base / name) == lookup[name] for name in files), "archive input checksum mismatch")
    validation = read(base / "validation.json")
    if temporal:
        require(all(read(base / n)["status"] == "passed" for n in files[:3]), "10M gate failed")
        census, live, buffer, index_bytes = (validation[k] for k in
            ("final_page_census", "rows", "final_buffered_rows", "index_bytes"))
    else:
        require(validation["known_answer_pass"] and validation["brackets_pass"], "R3 gate failed")
        last = next(r for r in rows(base / files[1]) if r["arm"] == "e1" and r["batch"] == 20)
        census, live, index_bytes = (last[k] for k in ("census", "live_count", "index_bytes"))
        buffer = live % BUFFER_ROWS
    ledger = publication_history(rows(base / files[-1]), census, buffer, index_bytes)
    learned = sum(ledger["final_level_rows"].values())
    return {"job": base.name, "archive_manifest_sha256": sha(manifest), "live_tuples": live,
            "census_measured": census, "footprint_derived": footprint(census, live, learned, buffer),
            "learned_packing_derived": packing(census["active_posting_pages"], learned, learned),
            "buffer_packing_derived": packing(census["active_buffer_pages"] - 1, buffer, buffer),
            "history": ledger}


def offline(relation, census):
    # The saved native census supplies the committed generation. A unique
    # matching immutable hierarchy is required, so stale generations cannot
    # be selected by blindly taking the largest block or generation number.
    kinds = Counter()
    current = []
    for block, page in enumerate(pages(relation)):
        kind, identity = classify(page)
        kinds[kind] += 1
        if kind == "hierarchy" and identity == census["generation"]:
            current.append(block)
    require(sum(kinds.values()) == census["main_pages"] and len(current) == 1,
            "physical file does not match the saved census")
    levels, posting_pages = [], set()
    learned_free, buffer_free = Counter(), Counter()
    streams = [p.open("rb") for p in segments(relation)]

    def block_at(block):
        require(0 <= block < census["main_pages"], "invalid block pointer")
        segment, page = divmod(block, 131072)
        f = streams[segment]
        f.seek(page * BLCKSZ)
        return f.read(BLCKSZ)

    def directory(block, kind, identity):
        page = block_at(block)
        require(struct.unpack_from("<IHH", page, 24) == (0x444C4944, 3, kind)
                and struct.unpack_from("<I", page, 48)[0] == block
                and struct.unpack_from("<q", page, 64)[0] == identity, "invalid directory identity")
        return page

    def postings(block, component, bucket, digest, gaps):
        counts = [0, 0, 0]
        while block != NO_BLOCK:
            require(block not in posting_pages, "duplicate reachable posting page")
            posting_pages.add(block)
            page = block_at(block)
            require(struct.unpack_from("<II", page, 24) == (0x444C4950, 2)
                    and struct.unpack_from("<qi", page, 56) == (component, bucket)
                    and page[68:100] == digest, "invalid posting identity")
            own, following = struct.unpack_from("<II", page, 48)
            dim, n = struct.unpack_from("<HH", page, 104)
            lower, upper, special = struct.unpack_from("<HHH", page, 12)
            require(own == block and dim == DIMENSIONS and 0 < n <= CAPACITY
                    and lower == POSTING_START + n * WIDTH and upper == special == BLCKSZ,
                    "invalid posting geometry")
            counts[0] += 1
            counts[1] += n
            counts[2] += sum(page[o:o + 6] != bytes(6)
                             for o in range(POSTING_START, lower, WIDTH))
            gaps[upper - lower] += 1
            block = following
        return counts

    try:
        h = directory(current[0], 1, census["generation"])
        anchor = struct.unpack_from("<I", h, 60)[0]
        buf_component = struct.unpack_from("<q", h, 72)[0]
        count = struct.unpack_from("<i", h, 104)[0]
        learned_total = [0, 0, 0]
        for i in range(count):
            off = DIRECTORY_START + i * 72
            component, _, expected_rows, block, _, level, buckets = struct.unpack_from("<qqqIIii", h, off)
            digest = h[off + 40:off + 72]
            seen, total, directory_pages = 0, [0, 0, 0], set()
            while block != NO_BLOCK:
                require(block not in directory_pages, "directory chain cycle")
                directory_pages.add(block)
                page = directory(block, 2, component)
                first, n, capacity = struct.unpack_from("<iii", page, 100)
                require(first == seen and 0 < n <= buckets - seen and capacity == buckets
                        and page[112:144] == digest, "invalid bucket directory")
                for i in range(n):
                    head, slots = struct.unpack_from("<I4xq", page, DIRECTORY_START + i * 16)
                    found = postings(head, component, seen, digest, learned_free)
                    require(found[1] == slots, "bucket slot count differs")
                    total = [a + b for a, b in zip(total, found)]
                    seen += 1
                block = struct.unpack_from("<I", page, 52)[0]
            require(seen == buckets and total[1] == expected_rows, "level population differs")
            levels.append({"level": level + 1, "buckets": buckets, **packing(total[0], total[2], total[1])})
            learned_total = [a + b for a, b in zip(learned_total, total)]
        b = block_at(anchor)
        require(struct.unpack_from("<II", b, 24) == (0x444C4942, 1)
                and struct.unpack_from("<I", b, 48)[0] == anchor
                and struct.unpack_from("<q", b, 56)[0] == buf_component, "invalid mutable anchor")
        head = struct.unpack_from("<I", b, 52)[0]
        buffer = postings(head, buf_component, 0, bytes(32), buffer_free)
    finally:
        for f in streams:
            f.close()
    require(learned_total[0] == census["active_posting_pages"] and buffer[0] + 1 == census["active_buffer_pages"]
            and buffer[1] == struct.unpack_from("<q", b, 64)[0], "posting totals differ from census")
    nlearned, nbuffer = learned_total[2], buffer[2]
    retired_buffer_pages = kinds["buffer_anchor"] + kinds["buffer_posting"] - census["active_buffer_pages"]
    retired_buffer_pages -= census["fallback_pages"] - 1
    stale_directories = (kinds["hierarchy"] - census["active_hierarchy_pages"] - 1
                         + kinds["level_directory"] - census["active_directory_pages"]
                         + kinds["level_model"] - census["active_model_pages"])
    unowned_learned = (kinds["learned_posting"] + kinds["learned_posting_recycled_component"]
                       - census["active_posting_pages"] - census["reusable_pages"] - census["pending_retired_pages"])
    require(retired_buffer_pages + stale_directories + unowned_learned == census["unclassified_unreachable_pages"],
            "unclassified physical pages do not reconcile")
    return {"scope": "retained stopped legacy E1 fixture", "census_measured": census, "levels": levels,
            "non_tombstoned_posting_slots": nlearned + nbuffer,
            "footprint_derived": footprint(census, nlearned + nbuffer, nlearned, nbuffer),
            "learned_packing_measured": packing(learned_total[0], nlearned, learned_total[1]),
            "buffer_packing_measured": packing(buffer[0], nbuffer, buffer[1]),
            "free_space_histogram_measured": {"learned": dict(sorted(learned_free.items())),
                                              "buffer": dict(sorted(buffer_free.items()))},
            "unclassified_measured": {"superseded_buffers": retired_buffer_pages,
                                      "stale_hierarchy_directory_model": stale_directories,
                                      "unowned_learned_postings": unowned_learned}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_subparsers(dest="mode", required=True)
    a = modes.add_parser("archive")
    a.add_argument("runs", type=Path)
    f = modes.add_parser("offline")
    f.add_argument("relation", type=Path)
    f.add_argument("census", type=Path)
    args = p.parse_args()
    result = ([archive(args.runs, job) for job in (25859979, 26041873)] if args.mode == "archive"
              else offline(args.relation, read(args.census)))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
