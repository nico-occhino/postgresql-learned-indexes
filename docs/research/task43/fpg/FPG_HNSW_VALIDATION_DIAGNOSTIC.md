# Validation-wide HNSW coverage diagnostic

## Validation-wide HNSW diagnostic — 6 December 2026

26336710 failed before graph construction: the diagnostic passed the full
corpus to the loader with payload arrays defined for the 100K plan prefix.
All seven archive hashes passed; this was a diagnostic bookkeeping defect,
not evidence about strict or relaxed ordering. No comparison exists from it.
The regression now demonstrates the old shape error and the plan-prefix fix.

The author requests broader evidence before any decision. The new diagnostic
includes **all 21 snapshots and all 64 validation queries per set**, for W1's
six independent and two correlated sets and W2's five independent sets.
The W2 0.003 cell remains excluded under A10.7a. This is 34,944 mode/query
observations on the shared 100K smoke plans; no test rows are used. Both modes
use the same graph at each snapshot and the original insert/delete lifecycle,
with no extra rebuild or VACUUM. The cap, ef_search=1000 and scan limits stay
fixed. HNSW is built serially; byte identity with the failed historical graph
is not claimed.

A separate diagnostic-only runtime adds scan-local returned/skipped counters,
tuple-limit/memory-limit flags and exhausted-frontier evidence at existing
branches. It does not change traversal or emission decisions. A cap stop is
reported when the executor receives L rows; otherwise native flags distinguish
limit and exhaustion. Limits and exhaustion are not inferred from short row
counts. Per-mode flags are retained even when the final outcome is cap.
The runtime is rebuilt inside the pinned R3 container and must pass the native
four-arm gate before this diagnostic. Production binaries/stages are untouched;
this instrumented runtime is **not** authorized for performance measurement.

The bounded request is 8 CPUs / 96 GB / 40 GB scratch / 4 h, including build.
It is a diagnostic resource ceiling, not a primary walltime projection. Any
incomplete run remains incomplete; no setting is selected from partial data.
Per-query work, coverage, missing IDs and native stop evidence remain on
MetaCentrum; only small aggregate evidence comes back.

After complete validation, prepare a dated amendment for author approval:
(a) relaxed_order with mandatory exact rerank and the unchanged coverage gate;
or (b), if both modes still fail correlated coverage, retain the independent
hard gate and describe correlated failures separately as exploratory. Neither
option is implemented by this note. No F-PG rehearsal or test-row use proceeds
until the author decides. No cap, grid, threshold or gold definition changes.
