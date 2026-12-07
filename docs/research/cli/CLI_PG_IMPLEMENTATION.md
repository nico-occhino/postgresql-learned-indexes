# PostgreSQL CLI implementation checkpoints

28 November 2026. The author approved the native design
[`cli/CLI_PG_DESIGN.md`](CLI_PG_DESIGN.md) at
`e17cd31640dedb27e4221b6af18800c9879ecc00`, SHA-256
`ee990f2bf747fd4e8bf8fbad8c996340bd8fa2af5f97c1d70c67c2b0fb0d4741`.
The approval is recorded in Qdrant's
`research/dli/cli/CLI_SPEC_QDRANT_RESPONSE.md` at
`9f6391051ba237906f7b5d95a37c3da2c44cc153`, SHA-256
`cb1f0bcc530966279a73ceb4c9baf935cda08acb7651781ffc4e2719f7eb60c9`.
The approval covers native correctness work. Freezing the shared spec
and collecting data remain separate decisions.

## Mutable posting chains

[`cli_postings.c`](../../../native/cli/fork/cli_postings.c) implements
TID-only chains in the logged index relation. A handle pairs the stable
bucket ID with the anchor block. Each page validates that handle,
index OID and physical locator, page role, bounds, links and checksum.
The strictly decreasing data-page links exclude cycles without a
visited set. Chain anchors are never recycled by this implementation.
Router outputs can change ordinals without changing the identity of
an untouched bucket's posting chain.

An append locks the anchor before the head. One Generic WAL record
updates the slot and physical count, and a new head also gets a full
page image in that record. A reader captures the head and its slots
while the anchor is held, then drops both content locks before
visiting the copied TIDs. Older pages can be tombstoned but cannot
grow. The pruning API tombstones only the TIDs supplied by the
caller's dead-TID callback. It retains physical slot counts and
recomputes checksums for changed pages.

The visit operation enumerates non-tombstoned TIDs. G2 still needs
table-AM visibility before spending the search budget or computing
the live census. A TID can remain in these pages after an aborted
heap insert. SQL visibility and VACUUM handle that lifecycle, and a
maintenance publication must preserve or defer any still-protected TID.

## Verification and remaining gates

- The local test build links a fixture-only SQL shim. Empty btree
  relations provide a reserved block zero so the fixture can call the
  native posting functions without depending on unfinished CLI DDL.
  The fixture checks post-checkpoint append and prune replay after
  immediate stop, cross-page traversal, separate buckets, wrong
  handles, and data-page checksum rejection.
- An initial crash run lost the post-checkpoint changes because the
  posting-only fixture transaction had no WAL-logged heap mutation
  to make its commit flush the index records. The corrected fixture
  commits a heap marker in the same explicitly synchronous
  transaction and checks the marker and posting contents after
  recovery. Normal AM appends accompany heap DML. Future maintenance
  requires the design's synchronous, WAL-logged selector change.
- Run the focused native fixture with
  `bash native/lmi/tests/run_wsl.sh --cli-storage`. The full
  `--learned --corruption` suite exercises the same fixture alongside
  the existing native index tests. The ordinary Python suite still
  covers the G1 algorithm rules.
- Next, persist the metapage and directory, LMI1 model and
  output-row map, then connect the serial build, insertion and
  VACUUM callbacks. Snapshot-visible scans and membership remain
  G2 work. This posting replay fixture covers part of G3. Generation
  publication faults, MVCC deferral, concurrent SQL and G4 remain open.

## Generation metadata and SQL access method

The metapage checks relation identity and fixed dimensions. Each
manifest commits to one LMI1 SHA-256 digest and a directory linking
output ordinals to stable bucket IDs and posting anchors. Directory
and model pages carry generation and relation identifiers, bounded
chunk offsets and checksums. The reader checks strictly descending
links and fails closed on a missing or invalid selector. The initial
selector row is written by the same transaction as the serial index
build.

The SQL extension registers `USING cli` with a halfvec cosine
operator class. A build requires an explicit LMI1 payload plus a
digest of the heap identity, visible TIDs and stored vector bits.
The build rechecks that digest under PostgreSQL's build lock and
checks the initial bucket/sample rules. Ordinary insert routes by
argmax. VACUUM alone identifies removable postings through its
index callback. The ordered scan probes the heap using the SQL
snapshot before counting a candidate, completes each selected
bucket, and scores with the same stored-halfvec cosine function
as the exact SQL control. The executor still receives root TIDs
for its standard HOT lookup.

The fixture [`native_am.sql`](../../../native/cli/tests/native_am.sql)
uses a multi-page hand-authored LMI1 model. It checks a named CLI
index scan, independent exact ordering, a one-bucket known answer
and clean-restart reopening. Exact command on PostgreSQL 18.6 under
WSL:

```sh
bash native/lmi/tests/run_wsl.sh --cli-storage
```

The initial engineering scan keeps its candidate array in memory.
The planner estimate remains conservative. The extension requires
a non-null query vector and one plain, logged halfvec index key.
Serial REINDEX requires fresh explicit inputs. Mutable publication,
membership stress, native-concurrency coverage and an external
trainer remain separate checkpoints. When a trainer is integrated,
replay size and fine-tune epochs will be explicit inputs pending the
author's shared-spec decision.

## G2 snapshot-visible membership

The [`mvcc.sh`](../../../native/cli/tests/mvcc.sh) fixture runs a named
CLI scan with an older repeatable-read snapshot and a current snapshot.
The current snapshot finds no visible members in the highest-ranked
bucket after the delete and key update. With a budget of one, the
scan proceeds to the next bucket and scores all five visible rows.
The older snapshot still finds two live members in the first bucket
after concurrent VACUUM. The fixture separately confirms a HOT
update, an insert visible before rollback, exact order after VACUUM
and reuse of the deleted row's original TID by the next insert.
It asserts that the exhaustive CLI result agrees with independent
stored-halfvec SQL after reuse. The second VACUUM tombstones three
postings, and the exhaustive scan counts six live vectors.

Exact command on PostgreSQL 18.6 under WSL:

```sh
bash native/lmi/tests/run_wsl.sh --cli-storage
```

This covers G2 for ordinary SQL mutations and snapshot-visible budgets.
G2 also requires membership after each maintenance publication. That
part is exercised with the selector in the following checkpoint.

## Transactional publication and G2 after maintenance

Preparation takes heap ShareLock then index AccessShareLock and
takes a fresh snapshot. It independently compares each visible heap
TID with the complete index census, rejecting missing and duplicate
membership. The preparation digest binds the stored vector bits,
visible and root TIDs, stable assignments, generation, chain anchors
and current LMI1 digest. An external trainer can release its
transaction before training.

Publication acquires heap ShareLock then index AccessExclusiveLock
and keeps both through the commit. It repeats the census and returns
`stale` on a digest mismatch. It returns `deferred_invisible` if
any non-tombstoned posting has no visible version in that census.
A later VACUUM can make the same visible preparation publishable.
An empty index retains its current shape. For a valid publication,
the caller supplies LMI1, the sorted output IDs, affected old
bucket IDs and the recluster flag. The backend reroutes affected
rows under the new model, preserves other assignments, and writes
replacement chains only for changed membership or newly allocated
buckets. Any destination receiving a moved row is included in those
replacements. One WAL-logged selector update publishes the new
root. PostgreSQL forces a synchronous commit for it.

[`publication.sql`](../../../native/cli/tests/publication.sql) checks
a stale token after a same-count HOT update, deferral on an aborted
insert, successful retry after VACUUM, a 2-to-3-output model change,
unchanged membership of the untouched chain, and exhaustive SQL
results and census after publication. The first publication test
found that PostgreSQL's fast builtin array decoder does not handle
`bigint[]`. The corrected implementation uses the declared
PostgreSQL type metadata and generic array decoder.

Exact command on PostgreSQL 18.6 under WSL:

```sh
bash native/lmi/tests/run_wsl.sh --cli-storage
```

The fixture supplies hand-authored model bytes. The client-side
trainer and its replay/epoch settings are still pending.

## G3 selector crash recovery and corruption rejection

[`recovery.sh`](../../../native/cli/tests/recovery.sh) drives four
immediate PostgreSQL stops with restart. A selector-row lock first
holds the publisher after it has written replacement metadata and
before the selector can change. PostgreSQL reports a transaction-ID
lock wait and the test verifies that new index pages exist before
flushing WAL and stopping. The second stop interrupts a publisher
that already changed the selector inside an uncommitted transaction.
Both recover the previous preparation digest and named query result.
An explicit rollback selects the same old generation.

The third stop follows a committed three-to-two-output publication.
The test verifies the committed router and membership digest after
recovery. The fourth stop follows a normal heap insert that targets
the new generation. Recovery preserves that append and its query
order. The crash fixture compares before/after digests and known
answers in the same disposable cluster.

For torn-state rejection the test temporarily points the selected
generation to a valid earlier manifest, then injects a payload fault
separately into the selected manifest, directory and LMI1 pages.
Each scan must raise the PostgreSQL index-corruption error. The
earlier storage fixture exercises the posting checksum independently.
No fault-injection wrapper is compiled into the production overlay.

Exact command on PostgreSQL 18.6 under WSL:

```sh
bash native/lmi/tests/run_wsl.sh --cli-storage
```

## G4 prepared reads, inserts and VACUUM across publication

[`concurrency.sh`](../../../native/cli/tests/concurrency.sh) holds
an older repeatable-read snapshot before it accesses the indexed
table. A later index-key update and concurrent VACUUM leave a version
that snapshot can still see. Publication defers, the old snapshot
can still query that version through CLI, and a later VACUUM
unblocks the maintenance path.

The fixture then runs an admitted prepared query twice while the
publisher waits for the index's AccessExclusiveLock. Both executions
trace generation 3. After the publisher updates the selector inside
its still-open transaction, a new reader waits for index AccessShareLock
and an insert waits for heap RowExclusiveLock. An independent VACUUM
gets the expected lock-timeout SQLSTATE 55P03. The fixture observes
the waits in `pg_locks` before releasing the publisher. The queued
reader uses generation 4 with its previously established heap
snapshot. The writer appends to the new generation. A fresh scan sees
all three rows in the highest-ranked bucket, and the exhaustive
known answer and visible heap/index census agree.

Exact commands on PostgreSQL 18.6 under WSL:

```sh
python -m unittest discover -s tests -p test_cli_policy.py
python -m unittest discover -s tests
bash native/lmi/tests/run_wsl.sh --learned --corruption
```

G1 passed 10 tests, and the full offline suite passed 60, including
those 10. The full native suite exited successfully. The CLI cases
exercise a hand-authored model, bounded SQL fixtures and recorded
lock states. They do not establish scientific parity, scaled stability
or crash recovery against a separate never-crashed twin.

The Qdrant [centroid control](https://github.com/nico-occhino/qdrant/blob/b7fe26547457d7b0976ceb8dc2ab7f49766d7ad8/research/dli/cli/RESULTS_CENTROID_CONTROL.md)
was read at commit `b7fe26547457d7b0976ceb8dc2ab7f49766d7ad8`,
SHA-256 `6baf45660281f2736fedf0933309b58f8426175891d537d67a1f0fa4e9d6cc24`.
It is a descriptive validation-panel result. It prompts no change
to this native gate. Replay size and fine-tune epochs belong in
the later external trainer's configuration, with the realized
parameters recorded in the training manifest. The native SQL
boundary accepts prepared model bytes and has no fixed replay size
or fine-tune epoch count. The shared spec remains unfrozen.

## G3 never-crashed twin

The PostgreSQL 18.6 WSL runner clones the cleanly stopped fixture
cluster immediately before the recovery scenarios. The twin runs
the same statements and unpublished attempts, replacing the first
two immediate shutdowns with PostgreSQL query cancellation. It
keeps running through the committed publication and later append.

The test compares the emitted generation fields, exact LMI1 bytes,
every directory entry including anchor block, and SHA-256 for each
posting walk with its physical slot and tombstone totals. The two
evidence files were byte-identical and had SHA-256
`6de93a8204d505e4e380f1f05f52f0ea1c9b3ad242208889ea94e00f01637197`.
The fixture command is `bash native/lmi/tests/run_wsl.sh --cli-storage`.

## Draft v3 trainer and G5 reference comparison

The trainer follows `CLI_SHARED_SPEC.md` from the Qdrant snapshot
`e525aecfaf183a31c50714fd6eefaa1a8304d448`, SHA-256
`6dfc5aa25060dabb268c744a260a914e369224090780f77f6ffcc7b52aa4f45e`.
This incorporates the PostgreSQL stored-halfvec exact gold wording
and replay of floor(0.02 × live) rows per maintenance. The updated
centroid diagnostic, `RESULTS_CENTROID_CONTROL.md` at
`58631ded8`, SHA-256
`24811a402900bec694f32d84bea901ff26267a10e228362d0988f3a9993b533f`,
is descriptive and motivates the replay decision. No comparative
performance was collected here.

[`trainer.py`](../../../native/cli/trainer.py) uses spherical FAISS
k-means for 20 iterations and fits the two-layer ReLU router using
fresh Adam at 1e-3 with batches of 256. It defaults to 30 build and
20 fine-tune epochs. Fine-tuning starts from the old router, copies
the parent output row and bias for splits, and routes true k-means
centroids through the old router to choose donors for new DEDRIFT
outputs. Replay draws are without replacement and use the persisted
bucket assignment of each sampled row. The replay fraction and both
epoch counts are explicit settings.

The native census exports the LMI1 bytes, stable map and snapshot
visible TID membership under preparation locks. The client releases
those locks before training, then submits the LMI1 payload and the
original preparation digest. The native code revalidates the digest,
reassigns with its serving kernel, and removes empty outputs using
actual final membership. It preserves stable IDs and never recycles
the high-water mark. PostgreSQL's candidate scorer and exact gold
continue to use the stored heap halfvec.

The [G5 receipt](../CLI_G5_EVIDENCE.json) records the exact reference
source hashes, per-stream seeds, sample counts and sorted sample-ID
hashes. It has 13 deterministic policy cases and three repeat
training cases across build, split and DEDRIFT. Each training case
produced identical LMI1 bytes and sampling manifests on rerun.
The reference harness runs the original ablation statements and
policy bodies from the pinned read-only files, with k-means input
capture at the policy/training boundary. It compares decisions and
counts. The thesis build floor and minimum-bucket guard produce
two expected differences. Replay agrees on a balanced control.
In the capped case, the ablation floor quota leaves replay slots
unused, and the v3 trainer redistributes them. It records the
explicit difference. The first harness runs caught a missing enum
binding and a wrong total in the capped replay fixture. Both were
corrected before the final comparison.

Exact local commands with the pinned Python 3.12.14 runtime and
`native/cli/requirements.txt` installed:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
  python -m native.cli.tests.reference_gate --ablation "$ABLATION_ROOT" --output "$G5_RECEIPT"
python -m unittest discover -s tests -p test_cli_policy.py
python -m unittest discover -s tests
```

The replay tests bring G1 to 11 and the offline suite to 61 passing
tests. The engine-local pin uses NumPy 2.2.6, FAISS 1.11.0, and
PyTorch 2.7.1+cpu. The receipt records one FAISS, Torch intra-op and
Torch inter-op thread. Cross-library weights and RNG sample
identity are outside the deterministic policy comparison.

## G6 local W1/W3 and delete smoke

The W1 and W3 inputs are batches 0–2 of the actual seed-20261202
plans. All 12 reconstructed insertion/deletion files matched the
archived byte hashes before ingestion. The two source plan ledger
SHA-256 values are:

| Ledger | SHA-256 |
|---|---|
| W1 | `985cd223cd12bc2445d03dcc8c19fcb7ece6d53efcec0f3c483d318f50674afb` |
| W3 | `9f56abe212fd0bcdbb146b4c016014f133af8abd020402f3c4230e491e3b2f18` |

The planner sources come from Qdrant commit
`e525aecfaf183a31c50714fd6eefaa1a8304d448`.
`research/dli/final_benchmark/fb_plan.py` has SHA-256
`86e3c68079b19d453496e0fa3d784e9dbe9912733fb94460c43ca81d7d269b75`.
`research/dli/emma_path/phase3_plan.py` has SHA-256
`b6d46be1d646a41e8a16849fa10c461f70dd908739a6a3db34d082eb5408bec4`.
Only mutations were regenerated. Queries were fixed correctness
queries drawn from each fixture's live IDs. No benchmark panel
or latency was evaluated.

| Fixture | Batch 0, 1, 2 live rows | Selected generations | Receipt SHA-256 |
|---|---|---|---|
| W1 | 100,000 / 145,000 / 190,000 | 1 / 2 / 3 | `4181b12114d7fa5b9d41021c06ecf15292c54ad3282cef183d46d1d73cd753b5` |
| W3 | 46,117 / 92,234 / 138,352 | 1 / 2 / 3 | `f21d058b0fc7e2fdcaa1a81595044ffc365d44b16989641267016f45293f279d` |
| Small delete | 120 / 120 / 97 | 1 / 1 / 1 | `6ecce84c4e798eedacb15f92f5f1df3f6ff0cb4ac3a7086534f38566d0e3be60` |

W1 and W3 each published two real trainer-produced split
generations. The small fixture exercised delete/insert and
delete-only batches with VACUUM, with no maintenance publication
needed. All nine batch checks validated live IDs, named index use,
stored-halfvec exhaustive parity, and monotone returned candidate
sets as the budget increased. All three final snapshots retained
their preparation digest, model digest and known answers after
restart. DEDRIFT training was exercised by G5. Neither W1 nor W3
triggered DEDRIFT in these two maintenance batches.

The full PostgreSQL 18.6 WSL suite passed 43 checkpoints, including
10 CLI checkpoints. The nine G6 batch checks and three restart
checks are grouped under one G6 checkpoint. All receipts and
the checksum manifest are archived in
`Research-Results/2026-11-28-pg-cli-v3-correctness`.

Exact fixture commands, with the source planner exported at the
pinned revision and the trainer runtime available:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
  python -m native.cli.tests.prepare_smoke --planner "$PINNED_PLANNER" \
  --corpus "$CLI_SMOKE_CORPUS" --w1-ledger "$W1_LEDGER" --w3-ledger "$W3_LEDGER" \
  --out "$CLI_SMOKE_PREFIXES"
export CLI_SMOKE_PYTHON CLI_SMOKE_PREFIXES CLI_SMOKE_CORPUS CLI_SMOKE_OUT
bash native/lmi/tests/run_wsl.sh --learned --corruption
```

Spec v3 remains a draft awaiting the author. The local gates do
not authorize a benchmark or a cluster run.

## Frozen v3 and native DEDRIFT path gate

The author froze the shared CLI v3 algorithm on 28 November 2026.
The [frozen shared spec](https://github.com/nico-occhino/qdrant/blob/2261ddded71a438baccd1aa1858d6ebe5a80a382/research/dli/cli/CLI_SHARED_SPEC.md)
is at Qdrant commit `2261ddded71a438baccd1aa1858d6ebe5a80a382`,
with verified SHA-256
`8ad6afc0f3180001230fc5c0e040e28c5e2754dc23dd41d6a017a3b0e695de03`.
The freeze commit is the parent of the pinned selection preregistration.
The PostgreSQL replication protocol is a separate author decision.

The trainer defaults to 2/100 of the current live census and 20
fine-tune epochs. Each maintenance record now carries the spec pin,
replay fraction and uncapped target, eligible and sampled counts,
and configured and executed epochs. A no-training batch records zero
executed epochs. The replication runner must verify the frozen
settings even though the trainer still supports explicit settings
for local fixtures.

The two-arm [DEDRIFT publication receipt](../CLI_DEDRIFT_PUBLICATION_EVIDENCE.json)
was produced by:

```sh
CLI_DEDRIFT_PYTHON="$PINNED_PYTHON" CLI_DEDRIFT_OUT="$RECEIPT" \
  bash native/lmi/tests/run_wsl.sh --learned --corruption
```

Both arms used a deliberately constructed initial router and real
post-build inserts. The entropy arm had 125 live points and observed
1 bit on the insert batch against H_init = 0.01. CLI-I had 1,005
live points across ten allocated buckets, with 915 in the largest.
Its entropy stayed below its trigger threshold. Growth was false
in both cases. Both trained for 20 epochs and published generation
2. Each checked stable membership, the trained argmax of every
affected row, untouched assignments, the reset bucket baseline,
canonical cosine order through a named plan, and candidate coverage.
DEDRIFT selected all populated buckets in these fixtures, so the
replay targets of 2 and 20 yielded no eligible stored-label replay
rows. Earlier G5 and G6 fixtures exercise replay with eligible rows.

The full native suite passed 43 checkpoints, including both trigger
cases grouped under one DEDRIFT checkpoint. These are correctness
fixtures. No test panel or benchmark job was run.

## Constant-R maintenance cohort correction

The first W2 jobs at release `6510d07cc1ca051ae3c99913f4054a41a1550a32`
each built batch 0 and stopped at batch 1 with the trainer's
model/map or snapshot membership error. PBS recorded exit 1.
The failed archives were preserved for diagnosis. They do not
contribute measurements to the frozen replication.

The mutation ledger inserts rows before drawing random deletions
from the resulting population. A newly inserted ID can therefore
also be deleted in the same batch. The runner passed the complete
insert-event list to `maintain`, which accepts only members of
the post-delete visible census. In primary W2 batch 1 (seed
20261201), 14,124 of 45,000 insert events were also deleted, so
only 30,876 new IDs were visible. In pilot W2 (seed 20261202),
the corresponding quantities were 14,107 and 30,893. The pilot
reproduced the exception through the primary maintenance entry
point for all three arms on the exact hook-free release binary.
The heap ledger and posting census both contained 100,000 IDs
and the same 100,000 assignments. There were 400 model outputs
and 400 ordered map rows in each arm, with no unmapped assignments.
The model was LMI1 for CLI and CLI-I and CLC1 for C-CLI.

Intersect the input insert-event list with the independently
verified visible census, retaining its original order, before
calling the trainer. Use that same visible cohort in the
insert-logit diagnostics. The strict trainer check stays in place.
Visible population sizes, allocated bucket rows, empty-bucket
handling, triggers, seeds, publication, WAL and the frozen
replication design keep their existing definitions.

The earlier G6 delete smoke selected every deletion from rows
that existed before the batch. It exercised VACUUM and posting
pruning while leaving the insert-event list a subset of the
post-delete census. Its first mixed batch now deletes six
freshly inserted IDs. The three-arm driver fixture also uses two
Constant-R maintenance batches, with deletion samples drawn
from both previous rows and new rows. The new fixture reproduces
the original error on the old driver and exercises the repaired
primary and independent validator entry points.

W1 and W3 have zero deletions in their frozen ledgers. Filtering
preserves their entire insert sequences, including event order,
so the correction is confined to W2 for this study. See the
[replication launch record](CLI_PG_REPLICATION_LAUNCH.md) for the
failed attempts, replacement job IDs and evidence fingerprints.

The rerun passed 66 offline tests, 13 G5 reference cases and
three byte-identical training repeats. The full native suite
passed 46 checkpoints, including the corrected G6 delete and
restart path, recovery twin, and concurrent publication. The
three-arm driver/validator fixture checked 144 search settings
and nine independent Float64 audits. All three exact-binary W2
pilot replays published generation 2 and retained the pinned
100,000-row census. Each agreed with the exhaustive SQL
correctness query and passed monotone candidate coverage.
