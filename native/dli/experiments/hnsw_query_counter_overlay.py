"""Apply the opt-in HNSW query-distance counter to a pinned disposable pgvector tree.

The counter covers HnswGetDistance calls made by one scan descriptor, including
iterative resumes and rescans. Executor-side projection/reranking is separate.
This research overlay does not modify on-disk index formats.
"""
import argparse
import hashlib
from pathlib import Path

PINS = {
    "hnsw.h": "c57af43d484ac0406bee00a7092f655f53c4b14f05f76c3a289baa34bdaf9647",
    "hnsw.c": "7ce919554611e817f374a3f5573d7b1f37799cc5a2f3d2cb6a6d155f69c200e4",
    "hnswscan.c": "fd1dd993f51b05eed167c7ce12eb11ad3ad9a951af70ad7d99b321e18bc6180d",
    "hnswutils.c": "52913cfdb915cd564712431e9ab67c28898a0a041414500fa67ba7818518f641",
}


def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("unexpected source layout")
    return text.replace(before, after, 1)


def apply(tree):
    src = Path(tree) / "src"
    texts = {}
    for name, digest in PINS.items():
        raw = (src / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"unrecognized source: {name}")
        texts[name] = raw.decode("utf-8")
    h = texts["hnsw.h"]
    h = once(h, "extern int\thnsw_ef_search;", "extern bool hnsw_trace_scored;\nextern int\thnsw_ef_search;")
    h = once(h, "typedef struct HnswSupport\n{", "typedef struct HnswSupport\n{\n\tuint64 *query_scored; /* NULL outside an instrumented scan */")
    h = once(h, "typedef struct HnswScanOpaqueData\n{", "typedef struct HnswScanOpaqueData\n{\n\tuint64 query_scored;")
    texts["hnsw.h"] = h
    c = texts["hnsw.c"]
    c = once(c, "int\t\t\thnsw_ef_search;", "bool hnsw_trace_scored;\nint\t\t\thnsw_ef_search;")
    c = once(c, '\tDefineCustomIntVariable("hnsw.ef_search",',
             '\tDefineCustomBoolVariable("hnsw.trace_scored", "Report index distance calls per scan",\n'
             '\t\t\t\t\t\t\t NULL, &hnsw_trace_scored, false, PGC_USERSET, 0, NULL, NULL, NULL);\n\n'
             '\tDefineCustomIntVariable("hnsw.ef_search",')
    texts["hnsw.c"] = c
    u = texts["hnswutils.c"]
    u = once(u, "HnswInitSupport(HnswSupport * support, Relation index)\n{",
             "HnswInitSupport(HnswSupport * support, Relation index)\n{\n\tsupport->query_scored = NULL;")
    u = once(u, "HnswGetDistance(Datum a, Datum b, HnswSupport * support)\n{",
             "HnswGetDistance(Datum a, Datum b, HnswSupport * support)\n{\n"
             "\tif (support->query_scored != NULL)\n\t{\n"
             "\t\tif (*support->query_scored == PG_UINT64_MAX)\n"
             '\t\t\telog(ERROR, "HNSW query counter overflow");\n'
             "\t\t++*support->query_scored;\n\t}")
    texts["hnswutils.c"] = u
    scan = texts["hnswscan.c"]
    scan = once(scan, "\tHnswInitSupport(&so->support, index);",
                "\tHnswInitSupport(&so->support, index);\n"
                "\tso->query_scored = 0;\n"
                "\tif (hnsw_trace_scored)\n\t\tso->support.query_scored = &so->query_scored;")
    scan = once(scan, "\tMemoryContextDelete(so->tmpCtx);",
                "\tif (so->support.query_scored != NULL)\n"
                '\t\telog(NOTICE, "HNSW query distance calls=" UINT64_FORMAT, so->query_scored);\n'
                "\tMemoryContextDelete(so->tmpCtx);")
    texts["hnswscan.c"] = scan
    # Compute and validate every edit before changing any source file.
    for name, text in texts.items():
        (src / name).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    apply(parser.parse_args().tree)
