# DLI engineering log

> **Historical working record (November 2026).** Kept for provenance; it does not describe the present state. Read
> [STATUS.md](../STATUS.md) for that and [README.md](../README.md) for the index.

## 2026-11-20 — initial static audit and DLI branch

- Confirmed the PostgreSQL static branch was clean at `4c94905742d7f33a8ff8991e0db211bea4aa1e8b` and left it unchanged. Created `feature/native-dli` from that commit.
- Read the accepted PostgreSQL 300K and 10M reports, manifests, source tree, offline fixtures and ignored raw archives. No results archive or dataset was moved into Git.
- Read Qdrant's DLI architecture, search, compaction, generation/publication and recovery specifications from its clean research worktree at `42ef487377e13a1542849f91ba6fd04b6f86a217`.
- Reanalyzed existing Qdrant and PostgreSQL raw results for 120 shared source query rows. The summary is deterministic and generated without contacting either server.
- Static comparison found the PostgreSQL exact-versus-official top-10 differences and an unresolved Qdrant router-file-hash relationship. No engine timing ratio is claimed.
- Static gap decision: no duplicate 10M campaign is currently justified. A bounded model/data provenance audit is needed only before claiming cross-engine same-weight parity.
- Verified the pre-DLI native baseline suite and four existing offline tests before changing DLI code. This is a regression floor, not a DLI pass.

### 2026-11-20 — DLI v0.1 buffer/search implementation

- Added extension `dli` with separate access-method and cosine operator-class identities. Existing `lmi`, pgvector IVFFlat and HNSW definitions remain separate.
- Implemented one reserved final physical list as the insertion buffer; build-time rows remain in model-selected learned buckets, and later inserts go only to the buffer. `dli.probes` selects learned buckets while the full buffer is always searched.
- Candidate vectors are scored with pgvector cosine distance, sorted together, and returned as heap TIDs for PostgreSQL snapshot visibility.
- Added a deterministic SQL fixture proving named index-plan use, buffer participation, exact all-bucket output, rollback invisibility, VACUUM removal of the aborted posting and committed-buffer visibility after clean restart.
- The existing native static LMI suite plus the DLI fixture passed on PostgreSQL 18.6/pgvector 0.8.7 in disposable WSL. One initial model-name collision and a wrong hard-coded restart order were diagnosed from actual output; the corrected fixture then passed.
- Follow-up DLI regressions passed: indexed update/delete and VACUUM; committed buffer WAL replay plus interrupted insert invisibility; repeatable-read visibility across concurrent delete/insert and VACUUM; two concurrent writer backends followed by full-route row uniqueness; crash during an unpublished REINDEX preserving the old relfilenode and all live IDs; and 875 reused heap TIDs with 2,000 distinct live IDs.
- Additional DLI fixtures verified empty-index initialization followed by batch insertion, equal-score membership without requiring a deterministic tie order, and a non-indexed HOT-eligible column update.
- The first extended attempt exposed a stale expected ID array after update/delete; corrected expected order passed. Another attempt exposed SQL test-harness quoting, then a tie-sensitive full list assertion; the final test checks complete membership/uniqueness and confirms the named DLI path without imposing an arbitrary ordering among equal-distance rows.
- Known limits: callback/page implementation still shares pgvector IVF code/layout; long-duration high-contention concurrency, DLI posting/directory corruption and mixed-generation fault injection, multiple learned levels and compaction remain open. No benchmark result is accepted from these fixture checks.

### Next engineering slice

Prove generation/model/posting integrity with DLI-specific page corruption and catalog/model mutation tests, then inspect whether metapage format 5 can identify an unambiguous generation boundary. Only after those checks should work proceed to a multi-level hierarchy and an explicit replacement-build compaction transaction.

### Independent oracle and halfvec regression

- The earlier vector fixture could use DLI for some expected results because the session discouraged sequential scans. The exact helper now disables index paths, asserts the heap scan in the JSON plan, and restores the caller's settings on return. The first plan check assumed the scan was a direct child of the aggregate. The corrected check walks the plan, including its Sort.
- The earlier crash check put the checkpoint after the committed insert. The updated test commits after the checkpoint, interrupts another insert, and independently checks both IDs before verifying the DLI scan.
- The DLI halfvec test returned IDs [1, 2], matching SQL captured before the index existed. The legacy expression returned [2, 1]. The named DLI scan scored one buffer posting and one learned posting with zero fallbacks.
- The four offline tests and the complete native harness with corruption checks passed.

### Geometric planner and matched workload

- Read the Qdrant 300K benchmark at its run revision and hashed the archived manifest, publication events and summary. The original and post-update rerun have different fallback behavior and remain distinct reference runs.
- Implemented the offline geometric buffer-drain planner. Its six outputs match the recorded Qdrant levels and counts, including 750,000 cumulative output vectors. The tests also check partial refill, carry across empty levels, invalid populations and bigint overflow.
- Eight offline tests passed. The native AM and runtime files are unchanged by this checkpoint. The scheduler plans from occupancies supplied by a caller. Native multi-level storage, training, publication and PostgreSQL dynamic measurements remain open.

### Controlled single-level rebuild

- Ran a halfvec fixture with two pinned models. The first rolled-back rebuild restored the original physical relation and model options. Two committed rebuilds drained the buffer. One-probe membership tracked the replacement routing, and the final full-route scan returned all four IDs with zero buffer postings.
- The last replacement committed after a checkpoint. After immediate shutdown and WAL recovery, the named DLI scan returned the expected narrow and full-route results.
- The full native harness with corruption injection and eight offline tests passed. Whole-index rebuild establishes a publication control. Keeping unaffected learned levels requires a multi-level format and selective replacement.

### Temporal policy and routing

- Audited the supplied Sommerová ZIP and immutable Qdrant commits. The source
  uses the zero-based geometric priority exponent, retains occupied routers,
  and raises the sample count to 40 per bucket when this exceeds the
  preferred threshold.
- The PostgreSQL backend routing kernel validates input groups, implements
  geometric and density priorities, and selects whole buckets deterministically.
  It passed the native fixture and existing PostgreSQL lifecycle suite.
- The offline E1/E1R control reproduces planned empty versus occupied actions
  and keeps logical work distinct from physical writes. Twelve offline tests
  passed.
- PBS job 25794264 was observed running on turin9 at walltime 04:34:52. Its
  persistent log showed a complete input load and the start of the native
  bootstrap build. A first status attempt was blocked by an expired Kerberos
  ticket. Authenticated access was restored. The live job was left intact.

### CPU trainer and PostgreSQL import

- Implemented spherical FAISS labeling and seeded 128-hidden-unit model fitting
  with a sample manifest and the native LMI1 representation.
- Two independent fits emitted identical weights under the recorded versions.
  The native evaluation matched independent calculation, and a pinned v5
  halfvec index returned the same ordered fixture IDs as sequential SQL.
- No physical occupied-level merge has invoked or skipped this trainer yet.
  The new temporal campaign remains gated on native multilevel storage and
  verified selective publication.

### Native generation publication control

- Wrote checksum-bound index pages through Generic WAL and selected them
  with transactional PostgreSQL metadata from a lock-protected backend reader.
- Verified explicit rollback, older SQL snapshot behavior, mixed-generation
  rejection and foreign page rejection.
- Forced WAL durability before interrupting a publishing transaction. After
  recovery the committed descriptor remained selected and the old and staged
  pages were independently readable. The full native regression passed.
- The 10M baseline's initial index build completed. At last recorded PBS
  walltime 04:39:44 the job had entered the exact bootstrap measurement.

### Immutable halfvec posting components

- Added index-local halfvec posting chains with physical relation, component,
  bucket and model identities. Each new page uses Generic WAL. Sealing writes
  tail-to-head so referenceable pages remain immutable.
- The fixture matched physical posting cosine scores and TIDs to independent
  heap SQL. Replacing one chain left the other chain's three pages
  byte-identical through immediate shutdown and recovery. Mixed identities
  and a payload bit flip were rejected.
- The full native regression with corruption injection and all 12 offline
  tests passed. Ordinary DLI scans still use v5. A serving directory and
  maintenance integration are needed to exercise these postings at 300K.

### Persistent hierarchy directories

- Added immutable WAL-backed hierarchy, level directory and model pages. A
  level binds physical relation identity, component ID, dimensions, bucket
  roots, populations and its model digest.
- Verified a two-level hierarchy against heap SQL, including a 548-bucket
  directory spanning pages and a multi-page model. Replaced the shallow level
  while preserving the deep level's model and directory references. Both
  old and new roots reopened after immediate shutdown and recovery.
- Ran the full native harness with corruption checks and the offline suite.
  This fixture reads explicit hierarchy roots. Serving, mutable-buffer
  rotation, occupied-destination scheduling and VACUUM remain open.

### Temporal candidate sources

- Inferred real stored level models and used their logits for geometric bucket
  selection. A one-entry budget selected a complete 12-entry posting chain.
  Both bounded and exhaustive results matched the expected heap scores after
  recovery.
- Added a separate mutable index anchor, backed by Generic WAL. It updates the
  head page and count in the same WAL record. A shared anchor lock keeps the
  physical traversal consistent with concurrent appends.
- Two concurrent fixture writers crossed page boundaries, and immediate
  shutdown replayed a committed and an interrupted append. The recovered
  buffer held 63 physical postings; the heap join saw all 61 committed rows
  and neither of the two aborted tuples.
- The full native fixture and 12 offline tests passed. The serving AM still
  needs to select these roots and compose the sources, rotate the buffer
  under a maintenance lock and handle dead TIDs through VACUUM.

### Temporal posting pruning

- Added WAL-backed removal of entries selected by a PostgreSQL-shaped dead-TID
  callback. Pruning preserves physical chain links and records a removed TID
  in its original slot. Scans skip that slot before scoring. Slot counts stay
  stable and are separate from the number of candidates actually scored.
- The fixture pruned 25 entries from each of a 100-entry learned chain and
  100-entry mutable chain. Repeating the callback removed zero. After VACUUM,
  a later insert reused freed heap TIDs. The fixture matched all 250 live
  heap IDs and distances before and after immediate shutdown and recovery.
- The full native suite with corruption checks and 12 offline tests passed.
  The fixture supplies the known-dead array explicitly. Temporal serving
  VACUUM must wire the actual AM callback and generation locks. Reclamation
  of empty space and stale generation roots remains open.

### Serving compaction and local SISAP23

- Implemented transactional serving selection, native scheduling, an external
  trainer handshake, occupied-target assignment reuse and rotation through
  the real PostgreSQL index access method. The extended suite checks real
  publication rollback and interruption, older heap snapshots, VACUUM and
  identical page bytes for an untouched learned level.
- The initial 300K attempt stopped after AUTO VACUUM skipped its index
  pass. It produced 300,128 scored postings for 299,872 visible rows.
  Explicit INDEX_CLEANUP ON removed the 256 dead index entries in the
  isolated reproduction. The corrected 300K E1 rerun passed all 4,140
  timed results, 35 plan samples and 14 exhaustive audits. The failed
  run and its ordinary and forced VACUUM logs were preserved in WSL.
- The 10M append-only projection exceeds the prior scratch allocation.
  The level-four source additionally exceeds the training transport
  limit. A measured resource pilot and a separate HPC preflight are
  required before a new 10M submission.

- The E1R SQL driver wrote COMPLETE and all expected query records before
  the shell's checksum step stopped with a quoting error. The launcher
  had been rewritten during the run. A fresh bash syntax check passed,
  and a direct independent validator invocation verified the sealed
  archive after computing its checksums. The run was kept intact.
- Extension 0.3 range export reproduced the whole-source hash, sampled
  order and trained bytes on the 5K fixture. The resulting router
  published through the same locked maintenance path.

- Verified extension 0.4's external worker with a disposable cluster.
  It stayed idle at 4,999 entries. The next SQL insert triggered a bounded
  training exchange, publication and buffer rotation, followed by a named
  ordered index scan. The SQL and Python driver ran as separate processes.

### 2026-11-21 — canonical one-million-row resource pilot

The isolated WSL benchmark exited 0 and shut down PostgreSQL cleanly.
A separate archive replay verified SHA-256 digests, all 200 native
publications and exact ordered top-30 agreement for all three named scans.
The run measured 650.73 seconds for ingestion and maintenance, 16.77 GiB
of index, 14.67 GiB of cumulative maintenance WAL and 22.35 GiB of
sampled work-directory usage. The first level-three merge took 176.68
seconds. The harness, binary and raw archive identities are in the
[1M manifest](../../../native/dli/experiments/verified_native1m_resource.json).
The full run still needs a measured level-four event and a verified
MetaCentrum preflight and scratch reservation.

### 2026-11-21 — bounded sampled export and read-only reclamation census

The baseline trace implied 55 repeated payload walks at level four. The
native sample stream moved the raw values to a PostgreSQL-owned spool in
one payload traversal. The target-list query uses ProjectSet. Early
integration found an INT8 array decoder mismatch and a launcher that
resolved the Python virtual environment symlink. Both were corrected.
The resulting 120K A/B fixture matched source, sample and model bytes.
A cold-start experiment reproduced first-router variation in the legacy
mode with identical source and sample hashes. The optimized 300K replay
passed. The page census, clean-stop physical clone, sampled continuation
and immediate restart passed. See the [scaling report](DLI_SCALING_OPTIMIZATION.md)
for measurements and provenance.

## Opt-in posting reclamation

0.7 passed opt-in fault recovery at eight publication boundaries and after forced VACUUM interruption. A blocked reader held the reservation barrier. The fixture reused 3,498 heap TIDs. The restored 125K run retained its deeper roots and fallback across three new publications, reused 1,004 sealed blocks, and reopened after immediate shutdown.
[Reclamation ADR](DLI_POSTING_RECLAMATION.md)

Matched release runs now verify 346,320 recycled blocks at 300K and
1,710,290 at 1M. Their final append/recycle sizes were 3.94/1.29 GiB
and 16.77/3.72 GiB. The 1M recycled index reopened after immediate
shutdown, and the separately interrupted partial-extent split restored
its original free-space grant. The optimized 5.5M deployment is staged
with a verified checksum manifest.

## Audit and 10M quality preparation (22 November)

CI had failed on every recent PR #2 run because the container lacked
`psycopg`, so the native suite never ran there; the workflow now installs
it. The census's unclassified pages were decoded page by page: on a 100K
recycled run they are exactly 19 drained mutable buffers (19,019 pages)
plus 87 stale hierarchy, directory and model pages, with no leaked learned
posting. The fix (retiring drained buffers) is scheduled after the quality
job so the validated native binary stays unchanged. The router hash
mismatch was two separate Qdrant trainings; PostgreSQL's imported model is
bit-identical in function to the accepted router (0 ULP on 128 probes).
A preregistered quality phase now measures the final 10M temporal
hierarchy on the Qdrant Emma-path cohorts, gold and budget grid.
[Audit](AUDIT_2026-11-22.md), [preregistration](../PREREGISTRATION_TEMPORAL_QUALITY.md)

## Publication, recovery and page ownership gate (November 2026)

The native and recycling suites passed in disposable PostgreSQL 18.6
clusters. The new append-only interruption probe recovered the previous
committed graph after WAL flush, and exhaustive scans matched the complete
live ID set. Physical classification reconciled the recovered fixture and
the existing stopped 1M relation. The 10M archive confirms 15.56 GiB outside
the current graph, protected fallback and pool, with its page-type split
inferred from smaller runs. No new reclamation is authorized by the evidence.
See [the correctness gate](POSTGRESQL_CORRECTNESS_GATE_2026-11.md).

## R3 PostgreSQL pilot results (23 November)

The local replay reproduced the cluster summaries. Shift verified the gold
tie order in exhaustive scans. Default HNSW remained above the target at
minimum effort; the separate m=4 arm bracketed it. Constant-R passed
three snapshots with index-cleanup VACUUM. See [the report](../r3_replication/R3_PILOT_RESULTS.md).

## R3 freeze package for author review (24 November 2026)

The late Shift archive and the earlier Insert-only and Constant-R pilots
now supply a planning model for each workload. Insert-only and Constant-R
use contiguous windows selected under a 50% maintenance and evaluation
stress scenario in addition to the 20% job contingency. Their late
costs remain extrapolations. The checklist records the earlier author
decisions and the review and release gates.
See [the freeze checklist](../r3_replication/PREREGISTRATION_R3_REPLICATION.md#7-freeze-checklist-and-submission-gate-2026-11-24-pre-data).

## R3b export and primary rehearsal (24 November 2026)

The owner-only census reads the committed hierarchy under heap and index
locks. It exports every allocated bucket, including empty buckets, with
physical slots, non-tombstoned entries and router identity. The opt-in
scan notice records the actual ordered purchases and generation. It is
enabled for the untimed 50K trace. Timed scans avoid trace formatting.

The release 60K Shift replay ended with 54,304 live rows per arm across
four snapshots. All eight SQL bucket censuses matched the independent
offline posting-chain decoder and the ownership census. Bucket slots and
non-tombstoned counts matched scan accounting for all 768 recorded 50K
selections. The independent replay validator passed known answers and
bracketing across 9,984 query-setting observations. The final 60K level-1
largest-to-mean ratios were 6.576 for E1 and 1.877 for E1R. This fixture
has no level 2 and cannot validate the 1M mechanism.

- Fixture plan SHA-256: `65959d9746716d81ad74a7a8915e31bafd6a872d3cf722b93d81faa62cdf4243`.
- Bucket census and selection SHA-256: `f4ab70b0a45332129c74d9053079e974ca6d1ab14c0503a098fb065fbeb72f3b` and `1b6ba47ef046ce90b640baca0e64e8ec2d1c0762c08427720efebdd055f70ae9`.
- Release vector.so SHA-256: `d12671f7fe2226f318474f65d1bd2190285f963600619293c7cf9c1bf5e32164`. Built without the test macro. Disassembly confirmed the fault function returns immediately.
- Native and corruption suite: 33 PASS lines. Posting reuse and recovery suite: 15 PASS lines. The release binary also reopened a disposable 125K fixture, published three more generations and passed WAL recovery.
- Primary-window rehearsal: both local Shift arms replayed their prefix and evaluated only batch 1 on MQ and MQ validation. The final archive-schema rehearsal independently checked 1,360 measurements and 80 purchased-bucket traces with archived timed and traced IDs. Only the scope check was substituted in the fixture to admit the reduced plan and windows. Offline tests checked the actual frozen scope and grids.
- The first 60K diagnostic attempt stopped on the offline decoder's end-of-chain marker. The corrected decoder interprets PostgreSQL's invalid block number as the terminator, and the four-snapshot rerun passed.

### Frozen Shift MQ analysis known answer

The confirmatory contrast requires all 20 batches and all 1,000 paired
MQ queries per batch. The Qdrant job 25859944 reference archive reproduced
+11.4425 pp with a 95% interval [11.2018, 11.6845] pp at 50K using the
preregistered seed and resample count. The shared-query-index sensitivity
interval was [10.9628, 11.9110] pp. These are Qdrant checks of the
analysis code. No PostgreSQL primary measurements enter them.

## Temporal planner costing in the isolated engineering branch

The 300K serial and parallel controls both switched to the named DLI
index at the tested 2K and 32K budgets and retained sequential search
at 200K and exhaustive effort. Forced ordered IDs and scores were
unchanged. Native, recovery and offline suites passed. The frozen R3
implementation is separate. See [the planner milestone](DLI_PLANNER_MILESTONE.md).

The filter probe verified underfill and recall loss against a Float64
heap oracle, so the new estimator keeps the previous costing for
residual predicates. The 25K plain IVFFlat parallel build failure
reproduced with two workers. Initializing the overlay's model pointer
in shared build state fixed that reproducer and the native regression.
See [the planner milestone](DLI_PLANNER_MILESTONE.md).

## Drained buffer posting-chain reuse

The opt-in engineering change grants drained buffer posting chains at
selector commit and preserves their anchors and the protected fallback.
The focused crash-after-WAL test and both recycling suites passed. The
paired 60K fixture saved 9,000 physical blocks while maintaining the same
active and protected pages. See [the ownership proof and measurement](DLI_DRAINED_BUFFER_REUSE.md).

## Typed drained buffer anchor grants

Extension 0.9 adds opt-in, one-block grants that authorize reuse of
an obsolete anchor as a sealed posting page. Legacy grants and the
protected fallback survived the upgrade and fault suites. The 60K
paired storage fixture saved another nine blocks. See [the ownership
and measurement report](DLI_DRAINED_BUFFER_REUSE.md).

## Filtered reranking and larger drained-buffer fixture, 26 November 2026

The bounded reranking and exact fallback fixture passed, including
96 query captures and four custom/generic plan captures. A 150K paired
replay reused 20,000 drained-buffer pages and reduced physical index size
27.25% with matching exact-search checks. See
[DLI_FILTERED_SEARCH_DESIGN.md](DLI_FILTERED_SEARCH_DESIGN.md).

## Sustained maintenance evidence race, 26 November 2026

Job 26000119 completed both database workloads but failed archive
validation because termination raced the unlocked worker's committed
publication log. Local fault injection reproduced the original failure.
Waiting for the relay's generation acknowledgement preserved the
event in both arms and passed the independent recovery validator.
The failure diagnostics and after-data correction are recorded in
[the sustained protocol](PREREGISTRATION_DLI_SUSTAINED_MAINTENANCE.md).

## Sustained maintenance repeat, 26 November 2026

Job 26001647 passed archive validation and the independent exact,
restart and recovery checks. The unlocked worker did not lower writer
service p99 in this pair. It reached 56,000 sampled buffer entries and
discarded 75 fits, accounting for 152.52 seconds of trainer walltime.
See [the locked-first results](DLI_SUSTAINED_MAINTENANCE_RESULTS.md).
