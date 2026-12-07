# Shift batches 10–12 under matched publication boundaries

26 November 2026 · Diagnostic on the completed Shift stream · 32 MQ validation queries

The frozen primary observed a −36.04 percentage-point PostgreSQL E1
difference at batch 11. To test the role of publication timing, replay the
same inserts in two disposable PostgreSQL schemas with the same native
release, code path and E1 policy. Keep the original 5,000-entry drains in
one schema. In the other, use the exact Qdrant drain boundaries inferred
from archived destination counts and predecessor publications. At each
publication, reconcile the target level and population with the Qdrant
ledger. At measured snapshots, also reconcile live ID digests, counts per
learned level, bucket counts and the remaining buffer. The query code,
training implementation and storage remain PostgreSQL's in both schemas.

The aligned replay reproduced 117 publication targets and populations
and matched the archived Qdrant aggregate topology at all three
snapshots. Validation used sequential exact SQL, the shared independent
gold at end-of-batch snapshots, named DLI scans and zero-fallback query
traces. The before/after measurements used matching live-ID hashes and
fresh exact SQL on each side of the publication.

| Batch | PostgreSQL original schedule | PostgreSQL Qdrant-aligned schedule | Archived Qdrant E1 |
|---:|---:|---:|---:|
| 10 | 71.46% | 72.29% | 61.88% |
| 11 | 68.85% | 91.15% | 91.35% |
| 12 | 92.60% | 92.92% | 93.96% |

The table is mean Recall@30 at a nominal budget of 50K on the **MQ
validation panel**. At batch 11 the absolute gap dropped from 22.50
percentage points under the original schedule to 0.21 under the
aligned schedule. Realized work at that snapshot was 75,369 vectors
under the original schedule, 51,497 under the aligned schedule, and
51,126 in the Qdrant archive. Batch 10 still differs despite matched
aggregate topology under the aligned schedule. Per-engine fitting,
bucket membership and candidate allocation can still differ.

| PostgreSQL replay and level-3 event | Same live rows before and after | Recall@30 before → after | Mean vectors scored before → after |
|---|---:|---:|---:|
| Qdrant-aligned, batch 11, publication 100 | 500,279 | 68.02% → 97.60% | 67,233 → 50,401 |
| Original drains, batch 12, publication 110 | 550,000 | 65.83% → 95.10% | 75,567 → 50,416 |

The aligned promotion combined 450,228 level-2 postings, 45,026
level-1 postings and 5,025 buffered rows, crossing the 500,000-entry
level-2 capacity at 500,279. PostgreSQL's original drains promoted at
550,000. The before/after results show that the publication itself
substantially changes the search frontier even when there are no
intervening inserts. Changing drain boundaries also changes when
and on which rows first-level routers are trained, so the end-of-batch
comparison cannot isolate every contribution. Both promotions trained
an initially empty level 3. No query-latency or engine-equivalence
claim follows from this validation-panel diagnostic. The frozen MQ
test result and the batch-11 equivalence outcome stay intact.

Run `python -m native.dli.experiments.replay_shift_topology` with the
verified batch-10–14 PostgreSQL plan and Shift reference, the corpus,
the read-only Qdrant Shift archive and a new output directory. Use a
fresh cluster on a private Unix socket and the pinned R3 release
binary SHA-256 `d12671f7fe2226f318474f65d1bd2190285f963600619293c7cf9c1bf5e32164`.
Archived capture rows, publication ledgers and their checksums are in
`2026-11-26-pg-r3-followups/shift-topology` under Research-Results.

[Replay source](../../../native/dli/experiments/replay_shift_topology.py) · [Frozen primary result](../R3_SHIFT_MQ_RESULTS.md)
