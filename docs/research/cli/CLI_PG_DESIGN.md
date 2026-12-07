# Native CLI in PostgreSQL — design before code

28 November 2026. Draft for author and peer review. The proposed
access method follows Jakubík's flat Continually Learned Index
(thesis §2 and §3), with one CLI-I trigger variant. The unit functions
are the only implementation in scope before review. No pilot data,
preregistration freeze or cluster submission is part of this task.

## 1. Facts this design rests on

References in this section target the pinned files in §8. These are
facts about the existing code. Sections 2–6 describe proposed CLI
behavior.

| Fact | Source checked | Consequence for CLI |
|---|---|---|
| F1. DLI intercepts normal index build, insert and VACUUM through an AM handler. The temporal insert path appends to a buffer before later compaction. | `native/lmi/fork/apply_overlay.py:360–371`; `native/dli/fork/dli_am.c:238–257` | CLI needs its own flat bucket dispatch, using standard PostgreSQL index callbacks. Existing DLI semantics remain independent. |
| F2. The mutable buffer logs head and anchor changes together. A sealed posting visitor validates its chain and VACUUM prunes only callback-approved TIDs. Sealed posting keys include a model digest. | `native/dli/fork/dli_postings.c:333–389,491–571`; `native/dli/fork/dli_am.c:291–338` | Reuse the page structure and locking pattern. Give CLI chains a stable identity outside the router digest so a new router can still reference an untouched chain. |
| F3. DLI model chains store explicit byte lengths and check model identity, page bounds and digests. The decoder uses a supplied bucket count and checks the tensor size. | `native/dli/fork/dli_directory.c:204–284`; `native/lmi/fork/lmi_router.h:131–166,329–368` | LMI1 can represent different output counts in distinct chains. CLI must publish the new output-row map with those weights. |
| F4. DLI writes replacement pages before switching a relation-identity-keyed MVCC selector, reads it with SnapshotSelf and locks heap then index for maintenance. | `native/dli/fork/dli_am.c:101–139,441–456,658–671,844–872` | The selector offers a transactional visibility point for a multi-page maintenance publication. Reading a current root under an old heap snapshot is safe only if valid older TIDs remain findable. |
| F5. PostgreSQL captures the index scan snapshot, provides table-AM index fetching for that snapshot, and gives the AM concurrent reader/updater lock types. | Upstream `src/backend/access/index/indexam.c:256–275`; `src/include/access/tableam.h:1150–1222`; `doc/src/sgml/indexam.sgml:1070–1086,1170–1176` | Use visible tuple fetches before counting candidate work. The AM needs its own page-level protection and must retain normal predicate-lock behavior. |
| F6. Existing DLI scores physical postings before heap visibility. The Constant-R audit proved one ordinary VACUUM can leave safely retained physical work around cleanup contention. | `native/lmi/fork/apply_overlay.py:454–494`; `docs/research/r3_replication/DLI_BEST_CONSTANT_R_TID_AUDIT.md` | The CLI soft budget needs a live-candidate path. Never infer the live census or eligibility for removal from slot counts alone. |
| F7. DLI already exports LMI1 and uses pinned, seeded external FAISS/PyTorch training. Its trainer has its own epochs and sample policy. | `native/dli/train_router.py:19–45,68–116` | Reuse the process, numeric format and dependency seam. Implement CLI build and fine-tune settings separately. |

## 2. Placement

Propose a separate opt-in logged index AM, `USING cli`, with a
`halfvec` cosine opclass, flat bucket namespace and persistently
stored CLI/CLI-I mode. It operates on one ordinary PostgreSQL relation
and its index fork. Begin with one non-null finite, nonzero halfvec
key, unfiltered ordered SQL and serial non-concurrent build. No
unlogged relations, filter-specific fast path, parallel indexing,
logical-replication special path or online conversion of DLI indexes
in the first milestone. Reject unsupported DDL explicitly and
leave standard sequential SQL available outside the measured path.
Retain PostgreSQL's ordinary AM predicate-lock contract.

Batch 0 loads the private benchmark heap. The trainer takes the
sealed input digest and prepares the initial router and H_init.
The owner imports this validated payload in the build transaction.
Build checks the heap identity and population against the pinned
input under normal writer-excluding build locks, then routes all
build tuples. Reject an empty or mismatched initial build. Version 1
needs an explicit fresh trained build for SQL rebuild operations;
automated concurrent REINDEX would otherwise lose assignment history
and must be rejected in the research version. The same known-answer
test exercises the standard SQL build/search/insert entry points.

An insert follows argmax of the current router, with ties by stable
bucket ID. The sole authoritative data version is the heap tuple.
Routing uses a normalized Float16 image widened to Float32. Scoring
uses the actual stored halfvec cosine semantics with the scan's
visible vector and original query. Ordinary index callbacks allow
non-HOT updates to create new postings. An indexing-preserving HOT
chain is resolved through the table AM.

## 3. State and WAL

| Piece | Design |
|---|---|
| Identity | Relation format/version on a metapage. Own by index OID and physical locator. A current manifest binds generation, router identity and digest, output row → stable bucket ID, bucket anchors, H_init, B_last, mode, b_max and next stable ID. |
| Posting lists | One mutable anchor and linked posting pages per allocated bucket. Each entry carries the heap TID. Stable chain identity and the locator guard every page. Bucket ordinals in the neural output are dense and may change; stable IDs and chain ownership are independent. The anchor has physical slot counters, while live counts come from a snapshot census. |
| Router | Reuse the LMI1 decoder/page pattern with a new chain for each changed shape. The header stores d, h and b; tensor order is W1, b1, W2, b2. Positive b is checked against the decoder's list and byte limits. Growing or shrinking b changes the byte length and output-row map. Each reader checks shape, digest and map before use. A first release may defer empty-all-bucket removal to avoid an LMI1 zero-output model. |
| Publication | Use an extension-owned MVCC selector row keyed by locator, analogous to DLI. Keep one discoverable committed root. The initial root is bound during build. Active page roots come from the selector; never choose a prior committed graph after detecting damage to the current one, since later ordinary inserts may exist only in the current graph. |

**WAL matrix.** Ordinary heap DML uses core heap/index transaction
semantics. New posting page, written slot, and anchor state use
Generic WAL. A head extension registers its initial full image and
its anchor in one record, with exclusive content locks. VACUUM uses
Generic WAL to tombstone callback-approved slots. A maintenance
publication writes Generic WAL for private replacement bucket,
directory and model pages, with full images for newly initialized
pages. It changes the selector with ordinary WAL-logged catalog
DML in the same top-level transaction. Core WAL logs and flushes
the transaction commit before the maintenance locks are released.
Force synchronous local durability for this transaction. A custom
rmgr and a user-level operation-log entry for maintenance are both
unnecessary. Generic page records are physical WAL and can survive
abort; the selector gates reachability.
[PostgreSQL Generic WAL API](https://www.postgresql.org/docs/18/generic-wal.html)

**Physical mutability.** Appends update active buckets in place.
Maintenance stays within the index relation and replaces only
chains whose membership changes, plus the routing metadata.
Retained chains remain at their existing roots. There is no second
heap, full replacement index, or overwrite of old reachable pages
during preparation. Hold physical reclamation until the reachability
and crash gates pass. An aborted preparation may leave unreachable
pages, which must be classified and reported. A later reclamation
feature needs a separate ownership/recovery gate.

**Recovery.** Crash before durable selector commit reopens the
previous complete graph and previously committed heap data. New
physical pages can exist unreachable. After commit recovery opens
the complete new graph; subsequent insert WAL targets that graph.
Bind router, map, directory and posting identities to the selected
generation, permitting explicitly shared chain identities.
Reject checksum, ownership, shape or link mismatches with an index
corruption error and explicit repair. Checksums detect certain
failures; WAL ordering and transactional reachability provide the
atomicity guarantee. Test before and after the commit, including
after new-router writes, plus abort and torn-page injection.

## 4. Maintenance and concurrency

1. **Prepare.** An external maintenance client opens a READ COMMITTED
   transaction, takes heap ShareLock before an index AccessShareLock,
   and takes a fresh snapshot after locking. Capture a canonical
   digest of all live point identities, indexed vector bytes and
   membership. Capture the generation and active root identities,
   live/physical census, inserted-batch entropy input, affected
   pools, current weights and replay sample. Persist a tagged
   preparation record. Release both locks at transaction end.
2. **Train.** In an external process, use pinned CPU libraries,
   deterministic canonical point/bucket order, seed 42 plus a
   frozen labeled RNG stream, logged trainer version, thread count,
   sample digest and model digest. Spherical k-means, labels, output
   remap/copy and replay run outside the backend. Initial build
   uses 30 Adam epochs and maintenance uses 20 with fresh Adam
   from the existing weights. Freeze the common PRNG derivation and
   deterministic-settings manifest first. Fixed-runtime training
   must repeat; cross-library bitwise model identity is a separate
   question. Failed training makes no database changes.
3. **Commit.** As index owner acquire heap ShareLock then index
   AccessExclusiveLock, hold through a synchronous top-level
   commit under READ COMMITTED. Take a fresh snapshot, match
   locator, generation and canonical digest and compare the full
   eligible TID set with the visible heap before making any
   publication. Reject stale prepared work and re-prepare. A live
   count match alone cannot prove identity. Defer if any currently
   invisible, unpruned TID remains. An older snapshot need not
   have opened the index yet. Prune only VACUUM-approved TIDs.
   Re-route the affected set under the new router; preserve
   untouched assignments. Include any destination that receives a
   moved point in the changed-chain set. Validate candidate
   membership, build new pages, then update the selector. A runner
   times prepare, revalidation and lock waits separately.
4. **Persist.** Once durable commit completes, later operations read the
   new graph. A crash or abort before commit leaves the old selector.
   A no-op is recorded without pretending training or publication ran.

A search acquires standard index AccessShareLock and reads one
committed graph. It holds anchor/page locks only to read stable
posting chunks. It uses the caller's scan snapshot through the
table AM; only snapshot-visible distinct indexed versions consume
budget and get scored. Release buffer content locks before probing
the heap to avoid reversing VACUUM's lock order. Pin/copy candidates
using the table-AM contract; retain the usual heap recheck visibility
at the executor. A writer holds the normal heap/index RowExclusiveLocks,
binds the current router and locks its bucket anchor then head to
append. Normal VACUUM supplies safe TIDs and follows the same bucket
lock order. A search already admitted pins its chosen graph through
the index relation lock. A search waiting on the maintenance
commit sees the new graph, while its heap snapshot still governs
visibility. Leftover versions needed by older snapshots may delay
maintenance. A transaction that mixes reads and later writes can
also encounter lock contention. Use bounded lock acquisition,
abort/retry the maintenance transaction if required, and measure
the waits rather than assuming a bounded stall.

For unfiltered ANN, rank by logits, finish each chosen bucket and
stop after the visible-candidate soft budget. Count every exact
stored-cosine evaluation. Use the ordered scan's distance contract.
The harness applies the stable point-ID tie rule to comparison at
the top-k boundary, with raw and tie-classified outputs retained.
Exclude filtered/planner claims until they have separate gates.

## 5. Benchmark integration

Call maintenance once after each committed shared plan batch,
including delete-only batches, before the frozen snapshot query
sweep. Capture the inserted-batch logits with the pre-maintenance
router and a separate post-mutation census. Record any deferred
cleanup as blocked and discard no required snapshot. Expose the
measured scan as an ordinary named index plan. Compare exact SQL
on the same heap and snapshot, match the accepted panel bytes and
live-ID digest, and keep training/serving measurements separate.

Maintain the shared §7 record per batch: allocated count, max/mean
and histogram, path/trigger flags (H_batch and H_init), buckets
split/created/removed, points reassigned, training seconds/epochs and
sample size, full membership and correctness checks, recall/work
frontier, W@0.90 and R@30 at nominal 50K. Record PostgreSQL-specific
publication ID/model digest, physical slots/visibility probes,
tombstones, routing and score counts, WAL and lock durations in
additional fields. Measure **vectors actually scored** across
engines; latency is within-engine. A separate untimed trace must
reproduce timed IDs and work. No selection pilot or benchmark
admission until both design notes are reviewed and the author freezes
the agreed inputs, thresholds, sampling and gates.

## 6. Gates before pilot data

- **G1 — Unit known answers.** Eqs. 2.1–2.4, floor-before-division
  regression, capped sample and tiny build boundaries. Output
  expansion copies parent weights and bias; shrinking preserves the
  exact surviving rows. DEDRIFT vector numerator, empty/median and
  tie cases. Entropy in bits, empty batches and strict equality
  thresholds. Overflow-safe CLI-I exact integer rule, including
  allocated empty buckets and the all-zero case.
- **G2 — Membership after every maintenance.** Unique visible
  ID/TID representation, clean live totals, correct argmax on moved
  points, untouched assignments and oracle exact coverage. Exercise
  repeated inserts, non-HOT updates, HOT where eligible, DELETE,
  incomplete VACUUM, eventual cleanup, held snapshots and TID reuse.
- **G3 — Crash, WAL and torn state.** Fault after new index WAL
  but before selector commit, then after durable selector commit and
  after a later append. Compare each recovery with the appropriate
  pre/post snapshot and a never-crashed twin, including point-to-bucket
  mapping, router bytes and results. Exercise abort, truncation and
  corrupted directory, model or posting pages. The current selector
  must either resolve one valid graph or fail closed.
- **G4 — Concurrent reads and writes.** Pause immediately before
  and after selector change while searching and inserting with a third
  connection. An admitted search sees one complete graph. A later one
  sees one complete new graph, with the same heap-snapshot rules.
  Cover prepared/repeatable-read scans, VACUUM contention, stale
  preparation and recorded lock timeouts.
- **G5 — Reference parity.** Run a small read-only fixture against
  `cli_ablation`. Match deterministic counts, split k, weight copying,
  DEDRIFT choices where conventions agree, and entropy/growth decisions
  with equivalent inputs and units. Keep explicit expected differences
  for thesis bucket floor, an even-size median and tie ordering.
  Require canonical seed/sample manifests. Do not require bitwise
  learned logits across training libraries.
- **G6 — Local smoke.** Disposable W1 and W3 prefixes, batches 0–2,
  proposed seed 20261202, plus a small delete fixture. Named scans,
  no fallback, clean membership, known answer and committed restart
  parity. Check work monotonicity on fixed snapshots. This gate produces
  correctness evidence only and its exact input must be approved.

## 7. Plan and estimate

| Elapsed engineering time after approval | Work |
|---|---|
| Week 1 | Persisted flat directory and mutable posting mechanics, versioned LMI1, normal SQL entry points, G1 finish. |
| Week 2 | Snapshot-visible search/budget, selector and WAL publication, correctness for old snapshots, G2–G4. |
| Weeks 3–4 | External trainer and deterministic ABI, transition between splits and DEDRIFT, CLI-I, G5 and expanded G2–G4. |
| Week 5 | Batch harness, full §7 record, local W1/W3 and delete smoke G6, review resource and admissibility evidence. |
| Week 6, conditional | Shared preregistration review and explicit authorization before any pilot. Staging and cluster queue time are separate from the engineering estimate. |

The critical risks are heap probe cost, writer wait across a commit,
deferred cleanup under an old snapshot, test coverage for aborted WAL
and router training parity. The author must approve the publication
and support scope, settle the shared selection/replay/seed conventions,
and agree with Qdrant before either engine freezes. The estimate is
roughly **five engineering weeks to local gates**, leaving research
time before the 10 March 2027 deadline if the risks clear.

## 8. Source pins

PostgreSQL research sources at
`d56aeff582686fc14a385f84a4b3c398aeee9fe8`.

| File | SHA-256 |
|---|---|
| `native/dli/fork/dli_am.c` | `6d69d82d970e4d3fb6a2c4624cd91a2917460dfb563aeadbc009dd53a5788244` |
| `native/dli/fork/dli_directory.c` | `69b8c7e0f3fb919f4d15dc9273cbea902768b120bf11d85bf3db596813ed7b3d` |
| `native/dli/fork/dli_postings.c` | `596ca85d60c13552b358334dad909cc4c92a7330bf5a2ebcfd164a6dd08ff272` |
| `native/lmi/fork/apply_overlay.py` | `c83b439f7e009c69a26a92bf8c84d026d7394658b8c3a2323b5ec77f5530d2be` |
| `native/lmi/fork/lmi_router.h` | `a07d00ced2d1ef5a5960374a2000cbd4536feb534b5dc4464b3de42c7f47a75a` |
| `native/dli/train_router.py` | `fb0e5065b19dc99376249d5c678295e4b144e821b4ecda352ebfd839c810ef59` |
| `docs/research/r3_replication/DLI_BEST_CONSTANT_R_TID_AUDIT.md` | `defefe831551b0c9a9e275fb40f54d810b36d80e48dbca32df12ac7175afa187` |

PostgreSQL upstream 18.6 at
`724edf9bde9d356724ad384a2e196edc3c9f80f7`.

| File | SHA-256 |
|---|---|
| `src/backend/access/index/indexam.c` | `d12584ff54de0eb609ce6a7b1461ac0973c7eab113148b11f52aad0aa2a2b1e5` |
| `src/include/access/tableam.h` | `0bdb9812e179ca9decc367927ff2abc7c453ad12b3c699adcba463432442caa4` |
| `doc/src/sgml/indexam.sgml` | `a77aff8295eb7b5449563427e88b3bbc1b29c639dbf51bb19635e99e87d7b327` |
| `src/backend/access/transam/generic_xlog.c`, GenericXLogRegisterBuffer and Finish at lines 299–409 | `c2d7170f895a2e57fb63fbe4dd201bfaefe7a3b033de84464e23b98396c675ad` |
| `src/backend/access/transam/xact.c`, transaction WAL flush at lines 1480–1520 | `75b012c0b047d1dc905a30975c244beec366e45eac0dbf109fd21bcd611a8e39` |

Peer design and algorithm at Qdrant
`cfa345383dc06c821b1cacc6baf9050292c4602d`.

| File | SHA-256 |
|---|---|
| `research/dli/cli/CLI_SHARED_SPEC.md` | `083c2598dbc18afc8560ba4ced2dbe2d4f131e55f67f553d26af8f4d8898b73f` |
| `research/dli/cli/CLI_QDRANT_DESIGN.md` | `a9d9aa4c621851ba14959fcbaf0a2d02d603469b6130bbe666cdcd7b7c83023b` |

Jakubík's [Masaryk University thesis](https://is.muni.cz/th/o3x7i/)
and reference distribution, supplied as local files without Git revisions.

| File or archive member | SHA-256 |
|---|---|
| `CLI.pdf`, equations in printed pp. 9, 13–14, DEDRIFT p. 26 and Algorithm 4 p. 33 | `0095221e4b08dea1905d1c5e206db16558b7718fa429f37bb9bc33cc080d4f00` |
| `cli.zip` | `8ebfc9a591f7b809f46fc2fb9fe82632360ec05b51ad8fa0e8c8869d210df2b2` |
| `cli_ablation/cli/reclustering.py`, lines 44–61, 119–129, 142–182 and 285–319 | `953cfe4f35671b810405f183105cc16f85ea7f76d4c68d7ed8588a7ad2d48b5c` |
| `cli_ablation/cli/models.py`, lines 57–105 | `b55a58089f5d2a914144cc8b8b4ad1850b1a051d5096cc55df5b93eaf22839c8` |
| `cli_ablation/cli/retrain_policy.py`, lines 42–66 and 138–213 | `1d7ce9d50a2b1bd091ac88bda73765fbd279e2e21ca24133b73cd6aca15b4960` |
