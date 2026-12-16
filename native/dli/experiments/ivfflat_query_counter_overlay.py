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

# The independently pushed DLI-best source has different reloptions and
# costing, while its IVFFlat scan is byte-identical. Treat each triple as
# an inseparable profile: never accept a mixture of the two source trees.
DLI_BEST_PINS = {
    "ivfscan.c": "5dc11895fdcbdf8bd2c7c832508cafecbfa1dc5cc5809148dc7b9d4dfb8a69f6",
    "ivfflat.h": "2a6824c66e170d9d7fa321bbdd6b40997345f55266950a237850e81ecd07d88b",
    "ivfflat.c": "7d8fa6154e93af79f0a2ad3a7a832f655b658875723de62261dcb8807e378e84",
}

# The metric extension changes only the DLI part of ivfscan.c (16 December 2026).
METRIC_PINS = dict(DLI_BEST_PINS, **{
    "ivfscan.c": "78ae8df695f9f09c7f30822ff1721b129e33470d26c03ac99ccb861ac2a397d0"})


def apply(tree):
    src = Path(tree) / "src"
    raw_files = {name: (src / name).read_bytes() for name in PINS}
    hashes = {name: hashlib.sha256(raw).hexdigest() for name, raw in raw_files.items()}
    if hashes not in (PINS, DLI_BEST_PINS, METRIC_PINS):
        raise ValueError("unrecognized or mixed IVFFlat source profile")
    texts = {name: raw.decode("utf-8") for name, raw in raw_files.items()}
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
