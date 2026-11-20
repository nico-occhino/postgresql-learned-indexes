# Native PostgreSQL DLI prototype v0.1

The first implementation milestone registers a separate `dli` access method in the pinned pgvector 0.8.7 overlay. It currently supports **one immutable learned base level plus one persistent insertion buffer**:

- `WITH (lists = B, model_name = ...)` identifies the learned router's B buckets.
- The DLI relation has B learned postings plus a reserved final physical list for the mutable insertion buffer.
- Build-time rows are assigned to the frozen learned buckets. Every later `aminsert` is assigned to the buffer list.
- `SET dli.probes = P` scans P model-selected learned buckets **and the entire buffer**. The selected candidates are scored together with pgvector's cosine function before PostgreSQL receives their heap TIDs.
- PostgreSQL heap snapshots remain the visibility authority. An aborted insert may remain as a physical candidate until VACUUM, but cannot appear as a visible result.
- `SET dli.trace = on` reports selected learned buckets, buffer candidate count, total scored candidates and the explicitly zero fallback count.

This is a buffer/search prototype, not the full temporal learned hierarchy. It has no geometric level scheduler, no retraining, no multi-level router merge, and no compaction. It still uses pgvector's IVF directory/posting-page format and shared callback implementation behind a separate AM identity. The metapage format version is 5; PostgreSQL's index relation/relfilenode is the physical boundary for the copied model and its posting lists. A hash validates model bytes, but is not a substitute for crash-boundary tests.

## Local regression

From the project root in Ubuntu 26.04 WSL:

```bash
bash native/lmi/tests/run_wsl.sh --learned
```

The script builds a disposable PostgreSQL 18.6 cluster and runs the existing static LMI regression plus the DLI fixtures. `--learned` exercises buffer/search and lifecycle behavior; adding `--corruption` additionally corrupts a stopped test index page and confirms DLI format v5 rejects the model checksum mismatch. The checks never open the installed Windows service or research database.

## Current evidence and limits

The exact vector oracle checks for a heap sequential scan in the JSON plan and restores planner settings on return. The halfvec fixture freezes its exact order before creating the DLI index. DLI then returns the two rows in the same order even though the legacy scoring expression reverses them. The crash test commits a buffer insert after the checkpoint and checks that row explicitly after recovery.

The current native suite passes on PostgreSQL 18.6/pgvector 0.8.7 in a disposable cluster. In addition to the focused fixture, DLI-specific checks cover empty-index build followed by batch inserts, equal-score membership without imposing a tie order, indexed update/delete, a non-indexed HOT-eligible update, and VACUUM; committed-buffer WAL replay and hiding an interrupted insert, a repeatable-read scan during concurrent delete/insert and VACUUM, two concurrent writer backends, query independence from a changed model-registry payload after build, immediate shutdown during an unpublished REINDEX, format-v5 model-page corruption rejection, and 875 recycled heap TIDs with 2,000 distinct live IDs. The full static LMI regression also passes, but its evidence is not used as a substitute for DLI checks.

This is still a small deterministic correctness suite, not sustained concurrency or performance evidence. Posting/directory corruption and mixed-generation fault injection, long-running writer contention, multiple learned levels, capacity scheduling, compaction and search during maintenance remain unimplemented or untested. Do not use this prototype for SISAP or compare it against Qdrant DLI yet. Complete the relation-generation and corruption gates before implementing multi-level rebuild/compaction with a safe publication boundary.
