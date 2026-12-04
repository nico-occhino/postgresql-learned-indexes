"""Opt-in IVFFlat posting-distance counter for the pinned research overlay.

Counts candidate tuple distance calls over the life of one scan descriptor.
Centroid routing and executor projections are reported separately, not folded
into this candidate-vector figure.
"""
import argparse
import hashlib
from pathlib import Path

from native.dli.experiments.hnsw_query_counter_overlay import once

PINS = {
    "ivfscan.c": "5dc11895fdcbdf8bd2c7c832508cafecbfa1dc5cc5809148dc7b9d4dfb8a69f6",
    "ivfflat.h": "d2a374c67de52d70a3da271cc04d995ad5a419e8d4004cfabcace71cefd302c1",
    "ivfflat.c": "c3b92a3e16580bb549ca1c1dd034fd27bacc7b5fb5c356bec82cfeb2fecc7f21",
}


def apply(tree):
    src = Path(tree) / "src"
    texts = {}
    for name, digest in PINS.items():
        raw = (src / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"unrecognized source: {name}")
        texts[name] = raw.decode("utf-8")
    h = once(texts["ivfflat.h"], "extern int\tivfflat_probes;",
             "extern bool ivfflat_trace_scored;\nextern int\tivfflat_probes;")
    h = once(h, "typedef struct IvfflatScanOpaqueData\n{",
             "typedef struct IvfflatScanOpaqueData\n{\n\tuint64 query_scored;\n\tbool query_trace;")
    texts["ivfflat.h"] = h
    c = once(texts["ivfflat.c"], "int\t\t\tivfflat_probes;",
             "bool ivfflat_trace_scored;\nint\t\t\tivfflat_probes;")
    c = once(c, '\tDefineCustomIntVariable("ivfflat.probes",',
             '\tDefineCustomBoolVariable("ivfflat.trace_scored", "Report candidate distance calls per scan",\n'
             '\t\t\t\t\t\t\t NULL, &ivfflat_trace_scored, false, PGC_USERSET, 0, NULL, NULL, NULL);\n\n'
             '\tDefineCustomIntVariable("ivfflat.probes",')
    texts["ivfflat.c"] = c
    scan = once(texts["ivfscan.c"], "\tso = palloc_object(IvfflatScanOpaqueData);",
                "\tso = palloc_object(IvfflatScanOpaqueData);\n"
                "\tso->query_scored = 0;\n"
                "\tso->query_trace = ivfflat_trace_scored && !LmiIsIndex(index) && !DliIsIndex(index);")
    scan = once(scan, "\t\t\t\tscored++;",
                "\t\t\t\tscored++;\n"
                "\t\t\t\tif (so->query_trace)\n\t\t\t\t{\n"
                "\t\t\t\t\tif (so->query_scored == PG_UINT64_MAX)\n"
                '\t\t\t\t\t\telog(ERROR, "IVFFlat query counter overflow");\n'
                "\t\t\t\t\tso->query_scored++;\n\t\t\t\t}")
    scan = once(scan, "\t/* Free any temporary files */",
                "\tif (so->query_trace)\n"
                '\t\telog(NOTICE, "IVFFlat candidate distance calls=" UINT64_FORMAT, so->query_scored);\n\n'
                "\t/* Free any temporary files */")
    texts["ivfscan.c"] = scan
    for name, text in texts.items():
        (src / name).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tree", type=Path)
    apply(p.parse_args().tree)
