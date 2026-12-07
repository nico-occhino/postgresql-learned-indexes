# PostgreSQL native LMI/DLI correctness gate — November 2026

**CONDITIONAL PASS — tested paths correct; explicitly identified guarantees remain unproven.**

## Scope and provenance

Windows checkout `feature/native-dli` at base `1a63b16ce9d019e25fcdc841be450f30373ad7c0`, initially clean and one commit ahead of the local origin tracking ref. The separate WSL checkout was clean at `d8d4bc7`. To test the actual changes, the Windows native source was staged in a fresh WSL directory. Ubuntu 26.04 under WSL2, PostgreSQL 18.6 (`18.6-0ubuntu0.26.04.1`), pinned pgvector overlay base `f37c13f68b57d2c3472b2214fbcff699d6d34876`, DLI upgrade 0.6 to 0.7. Private Unix sockets, disposable clusters, and the existing compile-time test flag were used. No production database or frozen experiment artifact was edited.

Read alongside the [engineering audit](AUDIT_2026-11-22.md), [quality preregistration](../PREREGISTRATION_TEMPORAL_QUALITY.md) and [quality results](../DLI_10M_QUALITY_RESULTS.md). The 10M quality job used the previously validated native binary and supplies quiescent query evidence. Its 2,024-publication replay does not exercise an interrupted 10M publication.

## Publication and recovery state machine

| Transition | Authoritative state and source | Required invariant |
|---|---|---|
| Initialize or rebuild | [dli_am.c](../../../native/dli/fork/dli_am.c), `DliBuild`, `Initialize`, `ReadMeta`. Main-fork metapage at block 0 identifies generation 1, its hierarchy and initial buffer. It is protected even after later commits. | A new relation file starts with its own roots. A selector from the old physical file cannot serve the replacement. |
| Construct privately | `MaintainTemporal` takes heap ShareLock and index AccessExclusiveLock. [dli_directory.c](../../../native/dli/fork/dli_directory.c) writes model chunks, a level directory and the hierarchy. [dli_postings.c](../../../native/dli/fork/dli_postings.c), `DliSealPostingsRecycled`, builds sealed chains tail to head. The new buffer has a separate anchor. Retained deeper levels intentionally keep their existing roots. | Blocks may enter WAL before commit. No root reachable by the currently committed graph is overwritten by construction. A retained level is intentional sharing across generations. |
| Persist page images | New or rewritten posting and directory pages use Generic WAL full images under buffer locks. Mutable appends register the anchor and posting head in the same record in the two-buffer append path in dli_postings.c. | WAL replay can restore physical pages from interrupted attempts. Page images alone do not establish a committed generation. PostgreSQL's WAL protocol orders log durability before data writes, and a Generic WAL record need not cover the whole new graph. |
| Publish transactionally | `PublishGeneration` upserts `dli_research.temporal_generations` by index OID and physical file after constructing the hierarchy. Retirement grants are recorded in the same SQL transaction. `ReadCurrent` uses SnapshotSelf for that keyed selector under the index relation lock. | The publishing session can see its own staged selector. Other sessions acquire the index lock after the publisher finishes. On commit, the selector points at the complete new graph. On rollback or recovery without a commit, the prior selector remains visible. On generation 1 the metapage supplies the root. |
| Serve or reopen | `DliVisitServingCandidates`, `DliReadHierarchy`, `DliReadLevelDirectoryWithPages`, `DliReadLevelModelWithPages` and the posting readers validate relation, file, page kind, identity, geometry and checksums as applicable. The executor owns heap MVCC visibility. | A scan holding the relation lock postpones compaction. An older heap snapshot whose first index scan happens later uses the current index graph but still sees the heap versions allowed by its snapshot. VACUUM must respect that visibility horizon. |
| Retire and reuse | [dli_recycle.c](../../../native/dli/fork/dli_recycle.c), `DliRecordRetiredPostings`, `DliReservePostingPages`, and `PostingBuffer` in dli_postings.c. The optional pool grants sealed extents keyed by OID/file, component, retirement generation and top-level XID. A fresh SPI snapshot under the exclusive lock reads grants and excludes the current XID. | Reservation and retirement metadata roll back transactionally. Written page bytes may survive an abort. Retry accepts a validated private high-component image only under an existing grant, with active components and pages without a model digest rejected. Drained buffers, obsolete metadata and the fallback have no reuse grant through this path. |

The static LMI and legacy rebuild-based DLI use a different publication path. The [pgvector overlay](../../../native/lmi/fork/apply_overlay.py) writes the imported model into index-local pages via `WriteLmiModel` and uses `LmiLoad` from the indexed relation for scan/insert routing. The relation/catalog switch for REINDEX is PostgreSQL's transaction boundary, not the temporal selector. Existing interruption tests verify that an uncommitted replacement leaves the prior index queryable. Static model corruption tests verify checksum rejection. Neither result transfers automatically to a temporal hierarchy.

Contracts consulted: [PostgreSQL 18 Generic WAL](https://www.postgresql.org/docs/18/generic-wal.html), [WAL ordering](https://www.postgresql.org/docs/18/wal-intro.html), and [index locking and heap visibility](https://www.postgresql.org/docs/18/index-locking.html).

## Failure boundaries and dynamic evidence

The existing [native entry point](../../../native/lmi/tests/run_wsl.sh) and [recycling runner](../../../native/dli/tests/run_recycle.sh) cover the boundaries below. Reused fixtures were rerun from the staged source.

| Boundary | Existing coverage or source argument | Evidence this gate |
|---|---|---|
| Before new posting reservation | `before_reservation` is after some staging and before writing reserved postings. Replacing the selector has not begun. The entry/lock boundary before *any* allocation follows from source order. | Existing probe passed. No separate pre-allocation crash was added. |
| Mid-construction | `page_image` and `page_wal` cover the first recycled page before and after Generic WAL finish. | New compile-time-only `append_chain_tail_wal` pauses after a logged append-only tail with further pages still required. Forced flush and immediate restart left generation 3 readable with all 15,000 IDs, unchanged reusable-grant count and unchanged protected bytes. |
| Constructed, selector still old | `before_selector` occurs after postings, directory, new buffer and hierarchy construction. | Uncommitted construction survived restart physically while the prior graph served. Existing real temporal publication fixture also passed. |
| Selector written, transaction not committed | `before_retirement` and `after_retirement` bracket the grants after selector upsert. | Both forced-flush probes recovered the old graph and checked exact results. The native suite separately reopened committed hierarchy/model state. No hook inside the PostgreSQL commit record write was used. |
| Published, prior reader or snapshot | The scan keeps an index relation lock, while an older heap snapshot can exist without taking that lock yet. | Existing barrier observed a waiting AccessExclusiveLock. Older snapshot, concurrent VACUUM and writer fixtures passed; after reuse, current full scan matched the exact heap live ID set. |
| Reuse and cleanup | Reservation before/during/after catalog write, page image/WAL, VACUUM, and partial extent split. | Existing probes passed. After interrupted split, exact extent tuples matched the prior grants and retry consumed part of the same extent. Protected model-page grants were rejected. Actual heap TID reuse and REINDEX passed. |

The strengthened [recycle_check](../../../native/dli/tests/recycle_postings.sql) asserts a sequential reference plan and a named DLI scan, compares exact top-30 distances at the stored halfvec precision, and compares complete ID multisets at exhaustive budget. Score ties can yield different IDs at the cutoff, so the score test is complemented by exhaustive live-ID equality and the native suite's ordered fixture checks. Duplicate, missing or obsolete visible IDs cannot be hidden by a matching count. This check is independent of ANN recall at finite budget.

Commands in WSL, from a staged source copy:

```bash
DLI_RECLAIM_TEST_BUILD=1 bash native/lmi/tests/run_wsl.sh --learned --corruption
bash native/dli/tests/run_recycle.sh /tmp/lmi-stage1.DMT06dqg/root
```

The first command exited 0, including named scans, rollback, clean restart, interrupted static and legacy REINDEX, temporal publication, concurrency, TID reuse and physical corruption rejection. The initial invocation of the second runner hit CRLF in the staged Bash script before starting PostgreSQL. After LF normalization it exited 0, including the new append-only probe and the existing recycle probes. Both runners used isolated clusters. Logs: `/var/tmp/pg-correctness-source.kcYziGqh/{native,recycle}.log`. The first harness intentionally corrupts selected pages in its disposable cluster. Expected rejection messages are part of its passing evidence.

## Ownership census

The server census runs at READ COMMITTED with heap/index locks and a block bitmap. `CensusHierarchy` follows current and protected fallback roots, verifies model and directory links, and checks posting counts. `MarkCensusBlock` rejects out-of-range or duplicate claims across all visited graphs and pool extents. Pool validation checks ranges, generation and page ownership. The offline classifier reads physical header types from a stopped relation and reconciles totals against the server result. Its header counts do not independently establish reachability or grant ownership.

| Ownership (8,192 B/page) | Fresh recovered fixture | Preserved 1M stopped index | Archived 10.12M retry |
|---|---:|---:|---:|
| Metapage | 1 | 1 | 1 |
| Current hierarchy / directory / model | 1 / 1 / 1 | 1 / 4 / 220 | 1 / 23 / 861 |
| Current mutable buffer / sealed postings | 1 / 9 | 1 / 200,440 | 40 / 2,028,519 |
| Protected fallback graph | 32 | 1,002 | 1,002 |
| Committed reusable grants | 59 | 85,039 | 835,400 |
| Pending retirement | 0 | 0 | 0 |
| Unclassified by server graph/pool ownership | 22 | 200,551 | 2,039,405 |
| Total pages / bytes | 127 / 1,040,384 | 487,259 / 3,991,625,728 | 4,905,252 / 40,183,824,384 |

Multiply each count by 8,192 for bytes. In the small fixture, the 22 unreachable pages are **18 superseded buffer pages (147,456 B)** plus **four stale hierarchy/directory/model pages (32,768 B)**. In the stopped 1M index, the 200,551 are **199,199 superseded buffer pages (1,631,838,208 B)** and **1,352 stale metadata or model pages (11,075,584 B)**. Both scans left zero sealed posting pages outside current postings and the pool, and the active buffer count matched the selector census. The recovered fixture came from `/var/tmp/dli-recycle-faults.rtTA7obk/db/base/5/24584`; the 1M scan read `/var/tmp/dli-reclamation-runs.eyNsq2GP/1m-recycle/db/base/5/16821` and its three segments, with the matching archived driver census. Neither file was rewritten by the classifier.

The 10.12M archived total of **16,706,805,760 bytes (15.56 GiB, 41.6% of the index)** is verified from the [retry census](../../../native/dli/experiments/verified_temporal_full10m_reclamation.json). The 100K audit and physical 1M scan support the same explanation at larger scale. The full 10M relation file was not scanned here, so its split between buffer and metadata remains inferred. The active/fallback/pool traversal could reject inconsistent claims in the tested fixtures, but unreachable-page headers cannot distinguish a superseded generation from every possible aborted staged allocation. Page type and lack of reachability do not constitute authorization to recycle.

## Defects, limits and corrective actions

1. **High, future reclamation gate.** For any proposed reclamation of buffer/metadata pages, design explicit per-kind ownership and retirement evidence first, then repeat the crash and reader fixtures. The tested pool covers sealed posting extents only. The audit found no unsafe reuse in the exercised paths.
2. **High, durability claim boundary.** Immediate postmaster shutdown after an independent synchronous commit exercises PostgreSQL recovery with flushed WAL. It does not cut power, test storage flush failures, or enumerate every WAL prefix. Crash replay of a committed or uncommitted fixture is not proof for arbitrary devices, filesystem faults or standby/replica modes.
3. **Diagnostic defect fixed.** The classifier used `2*g-1` for the active buffer and reported nine pages for the previous buffer in the recovered fixture. `MaintainTemporal` increments the generation before assigning `2*g+1`; generation 1 uses component 1. With that correction, both offline classifications match one live buffer page. This did not affect the server's root traversal or aggregate attribution.
4. **Evidence consolidation.** Retain selected WAL and census artifacts if a future study requires third-party replay. No 10M crash, filtered-query or performance claim follows from this gate.
