# ADR — Recycle retired sealed DLI posting pages

## Decision

Extension 0.7 keeps temporal relation format v6. Index owners can opt
in with `WITH (temporal=true, recycle_postings=true)` or enable the
reloption on an existing temporal index. Eligibility starts with the
components that subsequently retire through this allocator. Historical
unknown pages are left outside its pool. Append-only maintenance remains
the default. The allocator extends the main fork whenever it exhausts
eligible pages. The existing file is never truncated by this mechanism.

## Pointer and ownership audit

| Reference | Writer and reader | Allocation rule |
|---|---|---|
| Block zero and initial root | `Initialize`, `ReadMeta` | Fixed metapage and append-only fallback |
| Serving hierarchy | `PublishGeneration`, `ReadCurrent`, `DliReadHierarchy` | Transactional selector keyed by index OID and relfilenode |
| Mutable buffer | `DliAppendMutableBuffer`, `LockBufferState` | Append-only anchor/head; head above anchor |
| Learned models and directories | `DliWriteLevelModel`, `DliWriteLevelDirectory`, validated readers | Append-only; old router can be shared with its replacement |
| Sealed bucket chains | `DliSealPostingsRecycled`, `ReadPostingPage` | Pages carry relation, component, bucket, model digest, block, CRC and strictly descending links |
| Vacuumed TIDs | `DliBulkDelete`, `DliPrunePostings` | Slot invalidation under Generic WAL; no permission to recycle a physical block |

The separate fixture stamping code in `dli_generation.c` does not select
serving hierarchies. The serving root comes from the metapage and the
transactional catalog. The metapage's initial graph contains just the
mutable buffer. Recycling checks that this invariant still holds.
It never assigns a mutable, model, directory or hierarchy page.
The fallback is the initial graph when a selector is absent. An invalid
current selector or component does not select that fallback.

## Retirement, reservation and WAL

Maintenance takes the heap ShareLock and index AccessExclusiveLock in
that order and keeps them through transaction end. This is a reader
barrier. A subsequent transaction with an older heap snapshot reads
the current physical hierarchy using SnapshotSelf. The compactor
preserves every index TID that VACUUM has not certified dead.

1. The ordinary traversal checks and records the sealed blocks of the
   replaced learned levels. It excludes retained deeper roots and all
   mutable pages.
2. The writer builds the private replacement and updates the selector.
   It records replaced blocks in a logged SQL pool as disjoint physical
   extents, tagged with their old component, replacement generation,
   and retiring top-level XID. The selector and retirement metadata
   commit together. The allocator excludes all grants written by its
   current top-level XID, including across savepoints and multiple
   publications in one transaction.
3. A later maintenance transaction holds the same lock barrier and uses
   a fresh SPI snapshot at READ COMMITTED. It reserves a prefix of the
   ordered eligible extents by deleting them or advancing the lower
   bound of a partial extent. All reserved blocks are consumed by this
   one publication.
4. Before overwrite, the writer checks the old sealed-page header and
   CRC, verifies its location and known ownership, and rejects any
   active component or mutable identity. A reserved page may contain
   an orphan image from an earlier aborted attempt. Recycling uses a
   disjoint, sequence-assigned physical component namespace, independent
   of the logical generation and shared router identity.
5. The tail-to-head writer consumes reserved blocks in ascending block
   order. Appended blocks follow the reserved prefix above the current
   relation extent. Entries retain their original order within each
   bucket and chain. New metadata still appends above all referenced
   roots. Rewritten pages are logged with Generic WAL full images.

Generic WAL redo can retain an aborted replacement image. Correctness
does not require physical undo. Such an overwrite can only target a
block that was already unreachable before the publishing transaction.
On abort or crash recovery the old committed selector remains valid
and SQL rollback restores the old free grant. A durable replacement
preserves the new images and consumes the grants transactionally.
A later page image cannot be flushed ahead of preceding WAL for the
superseding selector commit. Sequence allocations precede their page
images in WAL. Skipped IDs and unreachable private appends are normal.
[PostgreSQL Generic WAL](https://www.postgresql.org/docs/18/generic-wal.html)
· [PostgreSQL sequences](https://www.postgresql.org/docs/18/functions-sequence.html)

The read-only census independently marks live and protected roots and
checks that neither intersects the recorded pool. It reports reusable,
same-transaction pending retirement and unclassified pages separately.
Unclassified blocks, including unexplained aborted append-only images,
cannot enter the allocator. Each publication visits replacement sources
only and processes a reserved prefix of pool extents. The census is a
separate diagnostic and need not run on every flush. Pool bookkeeping
scales with ranges, with fragmentation as the main uncertainty.

There is no physical format conversion. A 0.6 installation can be
upgraded with the 0.7 binary and `ALTER EXTENSION dli UPDATE TO '0.7'`.
The first recycled publication on a fresh physical file discards stale
pool grants for that index OID. Other old dropped-index catalog rows
remain inert pending catalog cleanup. Indexes using the pool should
retain the 0.7 catalog and the matching binary. Recovery is physical,
using the existing PostgreSQL WAL contract.

## Validation

    DLI_RECLAIM_TEST_BUILD=1 bash native/lmi/tests/run_wsl.sh --learned --corruption
    bash native/dli/tests/run_recycle.sh "$test_runtime"
    bash native/dli/tests/run_recycle_restore.sh "$runtime" "$python" "$stopped125k" "$prior_evidence" "$new_restore"

The test-only binary compiles pause hooks for exact fault boundaries.
A regular build has no active pause hooks. The fault harness flushes
WAL from a separate committed transaction, shuts PostgreSQL down
immediately, then validates the selector, census, fallback and exact
SQL before retrying. It tests rollback and savepoint ineligibility,
a forged grant, an older heap snapshot, VACUUM and REINDEX. Reproducible
scale results are recorded separately from the ADR.

## Measured canonical 300K

Both arms used the same native binary, canonical ordered halfvec input,
sampled exporter, router configuration, and independent exact references.
They ran sequentially in fresh local clusters, recycling first. Both
passed 60 publications, seven fresh routers, 53 router reuses, 35 plan
checks, 4,140 query observations and 14 exhaustive searches. Every
recorded ordered query ID list and every fresh source, sample and model
hash matched between the arms.

| Observed during ingestion | Append only | Recycling |
|---|---:|---:|
| Final index | 3.94 GiB | 1.29 GiB |
| Sealed blocks recycled | 0 | 346,320 |
| Pages appended during publication | 455,937 | 109,617 |
| Maintenance time | 85.93 s | 78.13 s |
| Maintenance WAL | 3,595,364,656 bytes | 3,595,514,904 bytes |
| Pool SQL WAL LSN delta | 0 bytes | 148,784 bytes |
| Pool reserve and retirement wall time | 0 s | 0.073 s |

The post-mutation recycling census found 49,039 reusable blocks, 1,002
fallback-protected blocks and 59,426 unclassified blocks. The reusable
stock independently agrees with 395,359 recorded retirements minus
346,320 allocations. The file grew by less during maintenance. Free
space remains inside the relation. The controlled query lists and phase
evidence establish storage savings and preserved ranking. Elapsed times
from a single job per arm are descriptive.

On the same corpus and frozen exact reference, run the normal 300K
launcher once per arm and append `--recycle-postings` only on the
recycling arm. For a fresh canonical 1M pair, run the resource pilot
launcher once per arm with the same option. The independent validators
cross-check extent growth, publication counts, and eligible stock
against the final PostgreSQL page census.
