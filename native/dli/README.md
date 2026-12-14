# Native PostgreSQL DLI prototype v0.1

The first implementation milestone registers a separate `dli` access method in the pinned pgvector 0.8.7 overlay. It currently supports **one immutable learned base level plus one persistent insertion buffer**:

- `WITH (lists = B, model_name = ...)` identifies the learned router's B buckets.
- The DLI relation has B learned postings plus a reserved final physical list for the mutable insertion buffer.
- Build-time rows are assigned to the frozen learned buckets. Every later `aminsert` is assigned to the buffer list.
- `SET dli.probes = P` scans P model-selected learned buckets **and the entire buffer**. The selected candidates are scored together with pgvector's cosine function before PostgreSQL receives their heap TIDs.
- PostgreSQL heap snapshots remain the visibility authority. An aborted insert may remain as a physical candidate until VACUUM, but cannot appear as a visible result.
- `SET dli.trace = on` reports selected learned buckets, buffer candidate count, total scored candidates and the explicitly zero fallback count.

This is a buffer/search prototype, not the full temporal learned hierarchy. It has no geometric level scheduler, no retraining, no multi-level router merge, and no selective compaction. It still uses pgvector's IVF directory/posting-page format and shared callback implementation behind a separate AM identity. The metapage format version is 5; PostgreSQL's index relation/relfilenode is the physical boundary for the copied model and its posting lists. A hash validates model bytes, but is not a substitute for crash-boundary tests.

## Offline buffer drain

A regular REINDEX builds a new physical index from the live heap, including rows that were in the buffer. The resulting buffer starts empty. For a model change, register a new immutable model row with the same dimension and bucket count. Set its name and trusted SHA-256 pin in the same transaction that rebuilds the index:

    BEGIN;
    ALTER INDEX research.corpus_dli
      SET (model_name = 'router-v2', model_sha256 = :'router_v2_sha256');
    REINDEX INDEX research.corpus_dli;
    -- Run an ordered scan with a known expected result before publication.
    COMMIT;

The example uses psql and assumes the model and hash are already verified. Use ROLLBACK if validation fails. The rebuild requires a maintenance window. Ordinary REINDEX blocks writes to the parent table and takes an exclusive index lock that can also block readers during planning. [PostgreSQL 18 REINDEX](https://www.postgresql.org/docs/18/sql-reindex.html)

The executable fixture runs an explicit rollback and then two committed rebuilds using two pinned models. It checks the physical relation and reloptions after rollback, verifies one-probe membership changes with the learned routing, requires an empty buffer after the second rebuild, and rechecks results after immediate shutdown and recovery. Every rebuild rewrites the whole index. Selective compaction will need a multi-level generation and a way to preserve unaffected levels.

## Local regression

From the project root in Ubuntu 26.04 WSL:

```bash
bash native/lmi/tests/run_wsl.sh --learned
```

The script builds a disposable PostgreSQL 18.6 cluster and runs the existing static LMI regression plus the DLI fixtures. `--learned` exercises buffer/search and lifecycle behavior; adding `--corruption` additionally corrupts a stopped test index page and confirms DLI format v5 rejects the model checksum mismatch. The checks never open the installed Windows service or research database.

## Current evidence and limits

The exact vector oracle checks for a heap sequential scan in the JSON plan and restores planner settings on return. The halfvec fixture freezes its exact order before creating the DLI index. DLI then returns the two rows in the same order even though the legacy scoring expression reverses them. The crash test commits a buffer insert after the checkpoint and checks that row explicitly after recovery.

The current native suite passes on PostgreSQL 18.6/pgvector 0.8.7 in a disposable cluster. In addition to the focused fixture, DLI-specific checks cover empty-index build followed by batch inserts, equal-score membership without imposing a tie order, indexed update/delete, a non-indexed HOT-eligible update, and VACUUM; committed-buffer WAL replay and hiding an interrupted insert, a repeatable-read scan during concurrent delete/insert and VACUUM, two concurrent writer backends, query independence from a changed model-registry payload after build, immediate shutdown during an unpublished REINDEX, format-v5 model-page corruption rejection, and 875 recycled heap TIDs with 2,000 distinct live IDs. The full static LMI regression also passes, but its evidence is not used as a substitute for DLI checks.

This is still a small deterministic correctness suite, not sustained concurrency or performance evidence. Posting/directory corruption and mixed-generation fault injection, long-running writer contention, multiple learned levels, native scheduling, selective compaction and search during maintenance remain unimplemented or untested. Do not use this prototype for SISAP or compare it against Qdrant DLI yet. Complete the relation-generation and corruption gates before implementing multi-level rebuild/compaction with a safe publication boundary.

## Temporal implementation checkpoint

The temporal fixtures now write actual halfvec posting chains and model bytes
inside the index relation. They exercise a real two-level directory, retained
component roots, a transactional selector, narrow and exhaustive learned
routing, and concurrent appends to a separately tested mutable anchor. Recovery
tests cover committed and interrupted hierarchy publications and buffer writes.

The same AM supports an explicit temporal format for logged halfvec cosine
indexes in the pinned native runtime:

    CREATE INDEX corpus_temporal ON research.corpus
      USING dli (embedding dli_research.dli_halfvec_cosine_ops)
      WITH (temporal = true);

The initial temporal generation puts build-time and inserted rows in the
WAL-logged buffer. Ordered scans read the generation root and score stored
vectors. VACUUM runs the PostgreSQL dead-TID callback and skips removed slots
on subsequent scans. Historical scans and concurrent writers passed the
disposable regression. Existing indexes use the v5 format by default.
Changing the format of an existing index requires REINDEX. The temporal
option requires a logged index and a regular build. Extension 0.2 enables
committed learned-level publication and buffer rotation. An external
maintenance client calls temporal_training and compact_temporal with the
same logged index and the same transaction. The former holds the snapshot
locks while the CPU model is trained. The latter schedules the target based
on eligible postings, retains an occupied E1 router, and commits the active
generation. The Python experiment driver calls it after every 5K batch.
Ordinary inserts continue into the active buffer if the maintainer lags.
Extension 0.4 adds a supervised external maintainer that polls eligible
buffer occupancy and applies the same locked native maintenance:

    python -m native.dli.experiments.maintain_temporal research.corpus_temporal

It uses libpq connection settings and the recorded CPU trainer dependencies.
Run one maintainer process per index. The poll is advisory and publication
rechecks occupancy under the maintenance locks. The integration fixture
started at 4,999 rows and an ordinary insert triggered maintenance. The
worker published generation two, rotated to an empty buffer, and the named
path answered the ordered query. Page reclamation remains open.
The [test matrix](tests/matrix.json) gives the verified scope.

The optional trainer needs NumPy, CPU PyTorch and FAISS. Invoke it from the
repository root with an ordered stored-halfvec matrix from an audited source
snapshot:

    python -m native.dli.train_router SNAPSHOT.npy OUTPUT --buckets N --seed 42

The output contains router.bin and training.json. Verify the fit and the
current native import with a disposable runtime from the native suite:

    bash native/dli/tests/run_trainer.sh /path/to/pinned/runtime /path/to/python

This sanity check uses four clusters and 400 training vectors. It exercises
the trained-model contract and exact all-bucket control through the named v5
index. See [model training and reuse](../../docs/research/architecture/DLI_MODEL_REUSE.md)
and [source fidelity](../../docs/research/architecture/SOMMEROVA_CODE_FIDELITY.md).

Extension 0.5 adds a full and a sampled streaming training export. Existing
maintainers can keep using the bounded range exporter. After installing
the new binary and upgrading the extension, enable sample transport with

    ALTER EXTENSION dli UPDATE TO '0.5';

    python -m native.dli.experiments.maintain_temporal research.corpus_temporal --training-export sample

The resource and 300K runners select sample transport by default. Use
`--training-export range` for the previous bounded exporter or
`--training-export full` for a complete single payload traversal.
[Scaling report](../../docs/research/architecture/DLI_SCALING_OPTIMIZATION.md)

### Posting-page recycling in extension 0.7

Install the updated binary and SQL extension before enabling recycling.

    ALTER EXTENSION dli UPDATE TO '0.7';
    ALTER INDEX research.corpus_temporal SET (recycle_postings=true);
    SELECT dli_research.temporal_page_census('research.corpus_temporal');

Maintenance in this mode uses READ COMMITTED. Existing indexes keep
their v6 on-disk page layout. The allocator enrolls sealed posting pages
retired by subsequent opted-in publications. It preserves the fallback,
the retained graph, and previous unidentified blocks. This changes
physical growth during later compaction. Relation truncation is separate.
Use the experiment runners' `--recycle-postings` option to compare modes.
[Reclamation ADR](../../docs/research/architecture/DLI_POSTING_RECLAMATION.md)

## Robustness evidence: local engineering tests (11 December 2026)

Status of the gaps listed above, for the sealed Task 4.3 build unless stated; **local engineering tests, not
benchmarks** ([record](../../docs/research/ENGINEERING_CRASH_WAL_TESTS_2026-12-11.md)). Qdrant's counterparts: A15
(crash injection) and A16 (snapshot/restore).

| Capability | PostgreSQL status (local engineering test) |
|---|---|
| Crash recovery (backend SIGKILL / immediate stop during insert, delete, VACUUM, publication) | 100/100 seeded trials recovered: live set = heap, exhaustive answers = brute force, maintenance completes (`tests/run_task43_build_trials.sh`); kills inside a publication rare (1) |
| WAL completeness / physical replication | streaming standby with `wal_consistency_checking = 'all'`: no inconsistency; identical index pages (sealed build: 5,557 DLI pages; this branch's learned suite: 19 indexes, 1,049 pages). **At 1M (A16-PG, 12 Dec): 10/10 jobs passed for E1, DLI-best, CLI, C-CLI, HNSW, PITR exact** ([results](../../docs/research/engineering/A16_PG_RESULTS.md)) |
| Search during maintenance, writer contention (MVCC) | 0 visibility violations in 3,200 snapshot-checked reads with 1, 4 and 8 readers, a continuous writer and a publishing maintainer |
| Posting/directory corruption | existing `run_wsl.sh --learned --corruption` fixtures fail closed (hierarchy, level directory, stored router, buffer anchor; CLI posting damage); not re-run tonight |
| Logical dump/restore | DLI index rebuilt by `CREATE INDEX`, learned state lost (retraining needed); **a CLI index is not restored** (its build needs a trained model in the session) |
| [A15-PG](../../docs/research/engineering/A15_PG_RESULTS.md), 1M cluster | Complete for all five arms. C-CLI never reached publication. Independent recount agreed on 14 December across all 24 applicable cells. |
| [A16-PG](../../docs/research/engineering/A16_PG_RESULTS.md), 1M cluster | Physical replication and PITR complete. Logical dumps lose learned state. |
