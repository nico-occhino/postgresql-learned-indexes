# PostgreSQL DLI architecture and implementation gates

**Status:** one-level DLI buffer/search prototype implemented; sustained lifecycle, generation integrity and compaction gates remain open.
**Current code base:** PostgreSQL 18.6 + pgvector 0.8.7; static LMI plus DLI v0.1 buffer/search prototype.
**Design scope:** one index relation, cosine vector ordering, one appendable insertion buffer plus immutable learned levels, explicit maintenance first.

## 1. Existing implementation boundary

The current extension registers an `lmi` index access method by cloning pgvector's IVFFlat `IndexAmRoutine` and replacing a narrow set of callbacks in an overlay on pinned pgvector 0.8.7. The static LMI stores one frozen model in index-owned pages, points to a fixed bucket directory, routes build/insert vectors to one bucket, and lets PostgreSQL fetch heap tuples and apply MVCC visibility. The model is copied at index build time from a schema-qualified registry table and validated against a relation-local digest. A separate `dli` catalog AM now adds one reserved physical list for a mutable insertion buffer while retaining one frozen learned base level. Its small fixture passes the initial buffer/search gate. This is **not** yet a full temporal hierarchy or separately implemented page engine.

The active LMI and DLI prototypes both use pgvector list-directory and posting-page structures through the patched callback implementation. DLI v0.1 has a distinct AM identity and metapage version 5, but not a standalone custom posting-page format or multi-level manifest. Its DLI insertion buffer is a real index-relation list, not a backend-memory array. Future levels and compaction still require a versioned generation descriptor and explicit publication/recovery proof.

## 2. Qdrant DLI audit translated to PostgreSQL constraints

The reviewed Qdrant DLI worktree (`research/dli-cross-segment-20261112`, checkpoint `42ef4873…`) describes a hierarchy with an appendable buffer, one-based learned levels, capacity `C_i = b·a^i`, and arity `a ≥ 2`. It has research-only planning, route, private-build and publication experiments. The later continuations in that worktree also document restricted experimental LocalShard routing, ordinary-update scheduling, native publication and descriptor loading. The 300K run observed six native publications, and a separate rerun restored learned routing across the measured post-update queries. These restricted controls guide the PostgreSQL design. See the [dynamic protocol](../dli_10m/DYNAMIC_EXPERIMENT_PROTOCOL.md) for the exact evidence boundaries.

The transferable contract is:

1. A model, posting set, tuple locator space and membership descriptor belong to one physical generation.
2. New levels are built privately and validated before publication.
3. Search views enumerate the complete active hierarchy, including the buffer; stale or incomplete descriptors cannot silently omit a segment.
4. Updates/deletes that occur during construction must be incorporated or the construction must reject/retry. The current bounded design will avoid this race by using PostgreSQL's write-blocking regular index build for explicit maintenance.
5. Old generations remain valid until PostgreSQL has atomically selected the replacement and no scan can reference the old one.
6. A digest can detect some bytes mismatch; it does not provide WAL atomicity, MVCC semantics or a safe generation switch.

## 3. Proposed PostgreSQL relation model

A DLI index is a PostgreSQL index relation, not a separate vector database and not a sidecar file. Every durable object is addressed through PostgreSQL relation blocks and updated using buffer locks plus WAL. The initial dynamic layout is:

```text
DLI index relation (single relation OID / relfilenode generation)
┌──────────────────────────────────────────────────────────────┐
│ metapage: format, generation, dimension, metric, root pointer│
├──────────────────────────────────────────────────────────────┤
│ immutable level directory: level → model pages + bucket roots│
├──────────────────────────────────────────────────────────────┤
│ learned postings: vector payload + heap TID per entry         │
├──────────────────────────────────────────────────────────────┤
│ mutable insertion buffer: appendable posting pages + heap TID│
└──────────────────────────────────────────────────────────────┘
```

The actual on-disk format must be designed against PostgreSQL 18 page invariants and tested before it is treated as stable. A generation manifest binds:

- AM format version and index-generation UUID/monotonic generation number;
- dimension, operator class, distance semantics and stored-vector representation;
- level IDs, level capacities, bucket counts and per-level model byte ranges;
- posting directory roots and buffer roots;
- complete model hashes and manifest checksum;
- build options and model source identity.

Each referenced model/posting page also carries or is verifiably associated with the same generation identity. Validation fails closed on a mixed generation, malformed bounds, bad dimensions, missing pages or checksum mismatch. Registry rows are immutable build inputs; scans and inserts use only relation-local copied bytes.

## 4. Search contract

For one query, the AM must produce a ranked stream from:

- every live candidate in the mutable buffer; and
- the query-selected buckets from each active learned level.

Per-level router scores are not comparable probabilities by default. A budget policy must state how it allocates work across levels, how it breaks ties, and how whole-bucket overshoot affects candidate counts. The first implementation should use a conservative bounded policy selected from Qdrant's tested research design and record actual scored candidates. It must not merge levels by raw logits as if they shared calibration.

PostgreSQL remains authoritative for heap visibility. Index entries store heap TIDs, not logical row IDs. Scans return TIDs; the executor fetches heap tuple versions and checks the active snapshot and predicates. Old/dead postings can therefore consume search budget until VACUUM removes them. A search implementation must handle this effect explicitly: either continue/widen its candidate work until enough visible results are produced or declare a typed underfill/fallback condition that appears in plans and metrics. It may not silently claim ANN recall for an exact fallback.

Ground truth is a separate sequential exact SQL path over the same snapshot and stored values. ANN indexes are never used to generate their own truth.

## 5. PostgreSQL lifecycle obligations

### Build and insert

`ambuild`/`ambuildempty` produce a complete valid generation. The build must bind all model and posting objects before the catalog makes the index usable. `aminsert` is called as part of table writes and must atomically publish a new buffer entry with WAL; aborts can leave dead physical entries but must not expose aborted heap tuples. Concurrent insertion needs page-level synchronization or a deliberately conservative lock protocol. Each insert needs both correct TID handling and correct vector-version routing.

### MVCC, updates and deletes

PostgreSQL updates normally create a new heap tuple version. The AM may receive the new TID/vector while the previous TID remains in index pages. The old version must stay visible to snapshots that can see it and must not leak to newer snapshots after deletion. Non-indexed-column updates, HOT updates, indexed-vector updates, delete/rollback and REPEATABLE READ all need tests. TID reuse after VACUUM is a required stress case, not a special DLI identifier scheme.

### VACUUM

`ambulkdelete` is given PostgreSQL's `IndexVacuumInfo` and dead-TID callback; the AM must remove only entries PostgreSQL says are dead. `amvacuumcleanup` may reclaim empty pages, but cannot reclaim a model/posting generation still reachable by a scan. Concurrent VACUUM and DML tests must verify lock ordering, tuple removal and search correctness. Any persisted occupancy counters are advisory unless transactionally maintained.

### WAL and recovery

Every page mutation uses supported PostgreSQL buffer/WAL APIs. Multi-page generation build may leave unreachable orphan pages after abort, but the published root must always identify either the prior complete generation or the new complete generation. Tests must interrupt before/after WAL publication boundaries, restart, replay and verify that committed inserts survive, aborted inserts remain invisible, and model bytes remain paired with the matching postings. SHA-256 is a validation aid only. Never write an ordinary model sidecar and assume it is committed atomically with the index relation.

### Rebuild and compaction

The single-level control now drains the buffer with a regular REINDEX in the same transaction as any change to the pinned model options. The fixture verifies repeated drains, explicit rollback and restart after a committed replacement. Regular REINDEX can block readers and writers. The [DLI guide](../../../native/dli/README.md) gives the operation and limits.

For the first temporal compaction prototype, seal private replacements inside
the existing index relation and carry through unaffected component roots.
Select the new hierarchy in a transactional, WAL-logged extension catalog
while holding the required heap and index locks. A whole-index shadow or
REINDEX would rewrite unaffected levels and answers a different benchmark
question. Validate generation and source populations under the maintenance
lock. Old roots must stay available to any readers still allowed to use them.
See [publication design](DLI_GENERATION_PUBLICATION.md).

## Verification record — DLI v0.1

`native/dli/tests/buffer.sql` creates a two-bucket learned base plus the extra buffer list. It confirms named index-plan use, buffer inclusion at one learned probe, all-bucket equality with the fixture SQL oracle, rollback invisibility, dead-posting cleanup, indexed and non-indexed updates, indexed delete, and successful REINDEX with active buffer rows. A separate empty-built index fixture checks batch insert and equal-score membership while leaving tie order unspecified.

The expanded `bash native/lmi/tests/run_wsl.sh --learned --corruption` suite passed on 2026-11-20 in a disposable PostgreSQL 18.6/pgvector 0.8.7 cluster. DLI-specific checks additionally passed committed-buffer WAL replay after immediate shutdown, interrupted-insert invisibility, repeatable-read visibility during concurrent delete/insert plus VACUUM, two concurrent writers with a full-route completeness check, interrupted uncommitted REINDEX retaining the old relfilenode and live IDs, heap TID churn (875 reused slots, 2,000 distinct live IDs), query independence from a changed model-registry payload after build, and format-v5 model-byte corruption rejection. These are bounded regression checks, not sustained concurrency or full corruption testing. DLI posting/directory corruption and mixed-generation fault injection, long-running contention, multiple levels and compaction remain open. See [DLI test matrix](../../../native/dli/tests/matrix.json).

## 6. Milestone gates

| Gate | Work | Pass evidence |
|---|---|---|
| A — Evidence/design | Static comparison audit, PostgreSQL AM audit, Qdrant DLI mapping, ADR | accepted artifacts preserved; source references; explicit unresolved claims |
| B — Relation format | Separate DLI handler/AM identity and versioned metapage/manifest | compile; format corruption rejected; build/reopen; generation-bound model/postings |
| C — Buffer/search | Insert to WAL-backed buffer; learned-level + buffer candidate stream | exact fixture oracle; commit/rollback; buffer-only and mixed search; recall/work counters |
| D — Lifecycle | updates/deletes, snapshots, VACUUM, TID reuse, REINDEX, restart, recovery, concurrent ops | focused matrix passes; long-run concurrency, corruption, and full generation-binding checks remain open |
| E — Controlled compaction | explicit private rebuild and catalog switch, no live in-place overwrite | failure before/after publication leaves one valid index; restart after success and abort |
| F — Dynamic evaluation | matched Qdrant 300K workload and pgvector controls | identical checkpoint rows/queries, exact checkpoint truths, immutable manifests and validated artifacts |

The work does not pass a gate from successful compilation or one small fixture alone. The 10M dynamic campaign is outside the initial implementation gate.

## 7. Immediate engineering decision

Keep existing `lmi`, IVFFlat and HNSW user-visible definitions unchanged. The DLI v0.1 slice is isolated under its own AM/opclass identity and format version 5, with one immutable model and an extra persistent buffer list. The callback and page layout are still inherited from patched pgvector IVFFlat, which is an explicit prototype limitation. The bounded DLI fixtures now cover MVCC snapshots, two concurrent writers, indexed updates/deletes, TID reuse, REINDEX and immediate-shutdown recovery. Do not add multiple levels or compaction until long-running concurrency, physical corruption and complete relation-generation validation pass; the current matrix marks those gates open.

## 8. PostgreSQL references

- [Index Access Method Functions, PostgreSQL 18](https://www.postgresql.org/docs/18/index-functions.html)
- [Index Locking Considerations, PostgreSQL 18](https://www.postgresql.org/docs/18/index-locking.html)
- [Generic WAL Records, PostgreSQL 18](https://www.postgresql.org/docs/18/generic-wal.html)
- [CREATE INDEX, PostgreSQL 18](https://www.postgresql.org/docs/18/sql-createindex.html)
- [REINDEX, PostgreSQL 18](https://www.postgresql.org/docs/18/sql-reindex.html)

## Temporal milestone

The PostgreSQL routing kernel and E1/E1R policy pass their independent
fixtures, and the CPU trainer produces pinned LMI1 bytes. Immutable index
pages hold actual halfvec postings, per-level model bytes and directory
roots. The hierarchy tests verify selective root reuse and the transaction
boundary across rollback and WAL recovery.

The default callbacks continue to serve the v5 layout. The opt-in temporal
format serves a native initial buffer through actual PostgreSQL inserts,
ordered scans and VACUUM. It passed the named path, older snapshot, TID reuse,
concurrent append, REINDEX and immediate recovery checks. Extension 0.2
connects the selector to all temporal callbacks, publishes the selective
merge and rotates the buffer under transaction-held locks. The real 300K
E1 run passed all 60 publications and query checkpoints. The remaining
scale limits are retention of physical generations, the training exchange,
and maintenance lag outside a serialized client.
See [source fidelity](SOMMEROVA_CODE_FIDELITY.md),
[publication](DLI_GENERATION_PUBLICATION.md), and
[selective compaction](DLI_SELECTIVE_COMPACTION.md).

## Scaling follow-up

Extension 0.5 adds a bounded, sampled training export. It hashes the full locked source in canonical order and returns frames from a PostgreSQL-managed temporary spool. The client preserves the original deterministic training order.
[Scaling report](DLI_SCALING_OPTIMIZATION.md)

## Opt-in posting reclamation

Extension 0.7 adds opt-in sealed posting-page reuse to temporal relation format v6. The current hierarchy and fallback keep their original readers. The allocator records retirement in a logged catalog and preserves the ordering of bucket contents.
[Reclamation ADR](DLI_POSTING_RECLAMATION.md)
