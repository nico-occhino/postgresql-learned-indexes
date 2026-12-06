"""Diagnostic-only observability on top of the pinned distance-counter overlay.

Adds scan-local counters at existing branches, without changing traversal,
candidate emission or on-disk state. Never install this build as an F-PG
measurement runtime. The production overlay and runtime remain unchanged.
"""
from pathlib import Path
import argparse
from native.dli.experiments.hnsw_query_counter_overlay import once


def apply(tree):
    src=Path(tree)/'src'
    h=(src/'hnsw.h').read_text();scan=(src/'hnswscan.c').read_text()
    h=once(h,'\tuint64 query_scored;',
           '\tuint64 query_scored;\n\tuint64 diag_returned, diag_skipped;\n'
           '\tbool diag_tuple_limit, diag_memory_limit, diag_exhausted;')
    init='\n\tso->diag_returned = so->diag_skipped = 0;\n\tso->diag_tuple_limit = so->diag_memory_limit = so->diag_exhausted = false;'
    scan=once(scan,'\tso->query_scored = 0;','\tso->query_scored = 0;'+init)
    scan=once(scan,'\tso->previousDistance = -get_float8_infinity();',
              '\tso->previousDistance = -get_float8_infinity();'+init)
    # Record limit entry before checking whether the discarded frontier is
    # empty; otherwise the final limit-exhausted branch would be ambiguous.
    before='\t\t\t\tif (pairingheap_is_empty(so->discarded))'
    scan=once(scan,before,
              '\t\t\t\tso->diag_tuple_limit |= so->tuples >= hnsw_max_scan_tuples;\n'
              '\t\t\t\tso->diag_memory_limit |= MemoryContextMemAllocated(so->tmpCtx, false) > so->maxMemory;\n'+before)
    scan=once(scan,'\t\t\tif (sc->distance < so->previousDistance)\n\t\t\t\tcontinue;',
              '\t\t\tif (sc->distance < so->previousDistance)\n\t\t\t{\n\t\t\t\tso->diag_skipped++;\n\t\t\t\tcontinue;\n\t\t\t}')
    scan=once(scan,'\t\treturn true;','\t\tso->diag_returned++;\n\t\treturn true;')
    scan=once(scan,'\treturn false;','\tso->diag_exhausted = true;\n\treturn false;')
    marker='\tMemoryContextDelete(so->tmpCtx);'
    scan=once(scan,marker,
              '\tif (so->support.query_scored != NULL)\n'
              '\t\telog(NOTICE, "HNSW diagnostic returned=" UINT64_FORMAT " skipped=" UINT64_FORMAT '
              '" tuple_limit=%d memory_limit=%d exhausted=%d", so->diag_returned, so->diag_skipped, '
              'so->diag_tuple_limit, so->diag_memory_limit, so->diag_exhausted);\n'+marker)
    (src/'hnsw.h').write_text(h);(src/'hnswscan.c').write_text(scan)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('tree',type=Path)
    apply(p.parse_args().tree)
