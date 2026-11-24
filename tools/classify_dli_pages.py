"""Classify every page of a temporal DLI index file by its on-disk header.

Read-only diagnostic. It explains the census field ``unclassified_unreachable_pages``
by decoding the page magic, kind and component of each block, so superseded
mutable buffers, hierarchy pages, level directories and replaced models can be
counted separately from live postings.

Run against a CHECKPOINTed relation (or a stopped cluster):

    python tools/classify_dli_pages.py --dsn "dbname=x" --index temporal_idx --census census.json

or offline with ``--file <relfilenode path>`` (segments ``.1``, ``.2``... are read too).
Layout references: native/dli/fork/dli_postings.c (DliPostingHeader, DliBufferState),
dli_directory.c (DliDirectoryHeader), dli_generation.c (DliGenerationStamp), dli_am.c (metapage).
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct

BLCKSZ = 8192
CONTENTS = 24  # MAXALIGN(SizeOfPageHeaderData)
MAGIC = {
    0x444C4950: "posting",      # DLIP: sealed learned or mutable-buffer posting page
    0x444C4942: "buffer_anchor",  # DLIB: mutable buffer state page
    0x444C4944: "directory",    # DLID: hierarchy, level directory or model chunk
    0x444C4947: "generation",   # DLIG
    0x444C494D: "serving_meta",  # DLIM
}
DIRECTORY_KIND = {1: "hierarchy", 2: "level_directory", 3: "level_model"}
RECYCLED_COMPONENT_MIN = 1 << 62


def segments(first):
    yield first
    n = 1
    while (path := first.with_name(f"{first.name}.{n}")).exists():
        yield path
        n += 1


def pages(path):
    for segment in segments(path):
        with segment.open("rb") as stream:
            while block := stream.read(BLCKSZ):
                if len(block) != BLCKSZ:
                    raise ValueError(f"partial block in {segment}")
                yield block


def classify(page):
    if not any(page):
        return "zero", None
    magic, = struct.unpack_from("<I", page, CONTENTS)
    kind = MAGIC.get(magic)
    if kind in ("posting", "buffer_anchor"):
        component, = struct.unpack_from("<q", page, 56)
        if kind == "posting":
            if component >= RECYCLED_COMPONENT_MIN:
                return "learned_posting_recycled_component", component
            return ("buffer_posting" if component % 2 else "learned_posting"), component
        return kind, component
    if kind == "directory":
        dkind, = struct.unpack_from("<H", page, 30)
        identity, = struct.unpack_from("<q", page, 64)
        return DIRECTORY_KIND.get(dkind, f"directory_kind_{dkind}"), identity
    if kind is None:
        # Block 0 is the inherited IVF metapage; other unknown pages are reported as-is.
        return "other", None
    return kind, None


def verify_active_buckets(path, census, active_posting_pages):
    """Recount active chains on a quiescent, checkpointed x86-64 relation."""
    wanted = {(level["component"], bucket["bucket"]): (level["model_sha256"], bucket)
              for level in census["levels"] for bucket in level["buckets"]}
    active = {}
    for block, page in enumerate(pages(path)):
        if struct.unpack_from("<I", page, CONTENTS)[0] != 0x444C4950:
            continue
        component, bucket = struct.unpack_from("<qi", page, 56)
        key = (component, bucket)
        if key not in wanted:
            continue
        digest, _ = wanted[key]
        own, next_block = struct.unpack_from("<II", page, 48)
        dim, entries = struct.unpack_from("<HH", page, 104)
        width = 6 + 2 * dim
        if own != block or dim == 0 or page[68:100].hex() != digest or not 0 < entries <= (BLCKSZ - 112) // width:
            raise ValueError(f"invalid active posting header at {block}")
        live = sum(any(page[start:start + 6])
                   for start in range(112, 112 + entries * width, width))
        active[block] = key, next_block, entries, live

    visited = set()
    for key, (_, bucket) in wanted.items():
        block = bucket["root"]
        slots = live = 0
        while block != 0xFFFFFFFF:
            if block in visited or block not in active or active[block][0] != key:
                raise ValueError(f"invalid active posting chain at {block}")
            visited.add(block)
            _, block, entries, present = active[block]
            slots += entries
            live += present
        if (slots, live) != (bucket["slots"], bucket["live"]):
            raise ValueError(f"decoded bucket population mismatch for {key}")
    if len(visited) != active_posting_pages or visited != active.keys():
        raise ValueError("decoded active postings disagree with ownership census")
    return len(visited)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--file", type=Path)
    p.add_argument("--dsn")
    p.add_argument("--index")
    p.add_argument("--census", type=Path, help="census JSON to reconcile against")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    census = json.loads(a.census.read_text()) if a.census else None
    if a.dsn:
        import psycopg
        with psycopg.connect(a.dsn, autocommit=True) as db:
            db.execute("CHECKPOINT")
            datadir = db.execute("SHOW data_directory").fetchone()[0]
            rel = db.execute("SELECT pg_relation_filepath(%s)", (a.index,)).fetchone()[0]
            if census is None:
                census = db.execute("SELECT dli_research.temporal_page_census(%s)", (a.index,)).fetchone()[0]
        a.file = Path(datadir) / rel
    if a.file is None:
        p.error("--file or --dsn/--index is required")

    kinds = Counter()
    components = Counter()
    blocks = 0
    for page in pages(a.file):
        kind, ident = classify(page)
        kinds[kind] += 1
        if kind in ("buffer_posting", "buffer_anchor"):
            components[ident] += 1
        blocks += 1
    report = {"file": str(a.file), "blocks": blocks, "pages_by_kind": dict(sorted(kinds.items())),
              "buffer_components": len(components),
              "buffer_pages": kinds["buffer_posting"] + kinds["buffer_anchor"]}
    if census:
        generation = census["generation"]
        # Initialize uses component 1. MaintainTemporal assigns 2*g+1
        # to the buffer of the new (already incremented) generation g.
        current_buffer = 1 if generation == 1 else 2 * generation + 1
        current = components.get(current_buffer, 0)
        superseded_buffer = report["buffer_pages"] - census["active_buffer_pages"]
        # The protected fallback is the build-time hierarchy page plus its buffer chain.
        fallback_buffer = max(census["fallback_pages"] - 1, 0)
        unreachable = census["unclassified_unreachable_pages"]
        stale_meta = (kinds["hierarchy"] - census["active_hierarchy_pages"] - (1 if census["fallback_pages"] else 0)
                      + kinds["level_directory"] - census["active_directory_pages"]
                      + kinds["level_model"] - census["active_model_pages"])
        learned_unaccounted = (kinds["learned_posting"] + kinds["learned_posting_recycled_component"]
                               - census["active_posting_pages"] - census["reusable_pages"]
                               - census["pending_retired_pages"])
        report["reconciliation"] = {
            "census_unclassified_unreachable_pages": unreachable,
            "superseded_buffer_pages_excluding_fallback": superseded_buffer - fallback_buffer,
            "stale_hierarchy_directory_model_pages": stale_meta,
            "learned_posting_pages_not_active_reusable_or_pending": learned_unaccounted,
            "current_buffer_component_pages": current,
            "note": "fallback_pages (the build-time hierarchy and its buffer) are protected and counted by the census.",
        }
    text = json.dumps(report, indent=2)
    if a.out:
        a.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
