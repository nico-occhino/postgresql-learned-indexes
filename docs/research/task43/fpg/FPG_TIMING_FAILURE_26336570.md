# F-PG timing coverage stop — 6 December 2026

**STOP:** job 26336570 exited 1 after 00:01:36 on the high-work
candidate-coverage gate. PostgreSQL started successfully; this is a real-plan
gate failure, not another runtime/ABI error. No replacement job was submitted.

## Provenance

- Rerun of 26327337; pushed source e0a8896a02cfa5522b733b054ebf986d894e922a.
- Stage: `$ROOT/a10-20261202/fpg-timing-rerun-26327337-e0a8896/`.
- Input-manifest SHA-256: `f59288539e624ffb6c2e157bfb5c06d598f42a39b7f3e7a719c289aa532c365f`.
- Output: `$ROOT/a10-20261202/fpg-timing-26336570.pbs-m1.metacentrum.cz/`.
- All 14 output hashes passed. SHA256SUMS SHA-256:
  `7a42012f9ea668d6e748f6db42ea82815278a01772eaab93217c0dd33ee99149`.
- Derived JSON: `../../FPG_TIMING_FAILURE_26336570.json`, SHA-256
  `ae64fbc5915d41f2b96a078c10f0ce81d72e49772a7aa6917b5dece7eb1d3364`.
- Runtime: admitted build 26336463 and smoke 26336500; binary/container pins
  remain in `task43/fpg/FPG_CLUSTER_RUNTIME_26336463.md`.
- Request: 8 CPUs, 96 GB, 100 GB scratch, 4 h. PBS whole-job peak memory:
  17,874,652 KiB. Server stopped before checksums.

Reproduce the read-only diagnosis with
`native/dli/experiments/audit_fpg_timing_failure.py`, passing the output
directory, sealed build stage's pgvector.tar.gz and a separate output JSON.
Only the small derived receipt is tracked; raw evidence stays on MetaCentrum.

## Failing gate

| Field | Observation |
| --- | --- |
| Workload / snapshot | W1, batch 0, 10,000 live rows |
| Arm / actual plan | HNSW, Index Scan on control_idx |
| Panel / query | validation val_cor_0.01, query 0 |
| High-work knob | ef_search = 1000 |
| Frozen scan settings | strict_order, max_scan_tuples = 100000 |
| Frozen memory settings | work_mem = 4 MB, scan_mem_multiplier = 64 |
| Candidate cap | min(10,000, ceil(120 / 0.01)) = 10,000 |
| Raw candidates returned | 9,939 |
| Exact filtered oracle | 30 neighbors; shared G1 check passed before coverage |
| Missing oracle IDs | 5238, 8178, 9686 |

Sixteen earlier coverage checks passed: eight each for E1 and DLI-best at
batch 0, including trained publication. The seventeenth check failed. Only 32
measured requests precede the stop. HNSW timed requests for this panel,
IVFFlat, batch 1 and W2 were not reached. No complete timing projection or
four-arm performance comparison is available.

## Source evidence and uncertainty

Pinned pgvector commit: f37c13f68b57d2c3472b2214fbcff699d6d34876;
archive SHA-256:
`83d673c3b287cddbf3879f86215f043f2c2b56c69d37b2a77504910db1ed6e56`.
In `src/hnswscan.c:317`–324, strict-order iteration skips a newly discovered
candidate whose distance is smaller than the previously emitted distance.
Increasing LIMIT cannot undo that emission. Strict order therefore does not
promise full enumeration even when LIMIT equals the live population.
Tuple/memory termination conditions also exist at `hnswscan.c:263`.

Verified: the named scan underfilled and excluded three oracle IDs. Plausible
but not isolated: strict-order suppression explains some or all of the 61
absent candidates. The log lacks skipped IDs, termination reason and full ANN
EXPLAIN JSON, so it cannot establish which branch excluded these specific
three IDs. No graph-corruption or scoring-contract defect is established.
Passing the 2K synthetic gate did not establish coverage on this real
correlated query; this is why the shared-plan gate is required.

## Required author decision

The cap, strict_order policy and fail-closed gate remain unchanged. The author
can retain the stop and report the limitation, or authorize a diagnostic and
amendment, such as a relaxed-order HNSW candidate path followed by the already
mandatory exact rerank. That is an option for review, not a validated remedy.
Simply increasing LIMIT is not a remedy: it already equals the live count.
No exact fallback, gate relaxation or silent retry is permitted.

The runtime deadline is met. The 15 December primary target now depends on
resolving this gate; no complete measured runtime projection exists. M-PG and
D-PG preparation can continue independently under their existing gates.

## Verification

- Actual archive: 14/14 hashes; failed coverage retained as STOP; shutdown recorded.
- Audit regression tests: 3 passed (integrity cannot override failed coverage;
  altered file rejected; escaping checksum path rejected).
- Focused filtering suite: 20 passed, 1 skipped because no disposable native
  server was attached to that local invocation. Native batch smoke passed
  separately; it does not erase this real-plan failure.
