# Constant-R posting identity audit and post-fix pilot

28 November 2026. The failure mechanism is **ordinary heap VACUUM
skipping pruning under cleanup-lock contention**, combined with the
pilot's assumption that one cleanup pass always reconciles all
non-tombstoned postings with the visible heap. A controlled test
reproduced the original retry's exact **135 extra postings** on its
frozen Constant-R prefix. The two original PBS archives contain
neither heap bytes nor a VACUUM contention report. Their specific
heap-page blockers and original TIDs cannot be recovered from them.

## Diagnosis and per-posting evidence

The original pilot 26074468 stopped in E1 batch 11 with 130 more
non-tombstoned postings than heap-live IDs. Retry 26074838 finished E1
and stopped in DLI-best batch 4 with 135 extra. Both had exact
pre-audit top-30 results for the first failing query, and neither
recorded the final failing 2M result.

The local audit used the released `vector.so` and verified the
original plan, its payloads and the entire input corpus (SHA-256
`f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5`).
The replay used single-session mutation with autovacuum disabled,
matching the pilot. The forensic harness shortened query evaluation
and forced checkpoints before decoding index pages. For each active
bucket it decoded sealed pages, checked component, bucket, model
digest and counts against the native census, joined every TID to
the visible heap and preserved pre-delete TID-to-ID mappings. The
publication ledger binds every written component to its operation
and generation. This is diagnostic work on disposable instances.

| Replay | Batch | Postings after first ordinary VACUUM / visible heap | Identity at observed boundary |
|---|---:|---:|---|
| DLI-best, natural local run | 4 | 100,000 / 100,000 | No excess or missing TIDs. |
| DLI-best without threshold rebuild | 4 | 100,000 / 100,000 | No excess or missing TIDs. |
| DLI-best without consolidation | 4 | 100,000 / 100,000 | No excess or missing TIDs. |
| E1, all three switches off | 11 | 100,014 / 100,000 | Fourteen distinct, batch-11-deleted rows. All arose in the L2 insert-compaction component, publication 120. |
| DLI-best with controlled pins | 4 | 100,135 / 100,000 | Exactly 135 distinct deleted IDs on the 27 pinned pages. No duplicates or missing live TIDs. |
| Same controlled case, checked cleanup | 4 | 100,135 / 100,000 → 100,000 / 100,000 | Second VACUUM before rebuild removed every excess, with no lost live TID. |

The controlled pin is held after the delete commits. PostgreSQL's
verbose report counted **135 dead tuples missed on 27 pages because
of cleanup-lock contention**, with zero tuples reported dead but
not yet removable. All 135 excess TIDs were already present before
threshold rebuilding in the L2 insert-compaction component
(publication 58). The rebuild rewrote them into its new L2 component
(publication 62). Both allocation modes scored the same 100,135 on
the uncorrected snapshot and returned the same exact top 30.
After pin release an ordinary follow-up VACUUM removed the excess.
The corrected replay removed them before rebuilding; both allocation
modes then scored exactly 100,000 and matched the exact top 30.

The switch checks distinguish roles. Proportional allocation only
changes the search traversal. Threshold rebuilding copied the
already retained TIDs, and consolidation was unnecessary for the
natural E1 observation. The AM correctly leaves removal authority
with PostgreSQL. A TID that is invisible to the current query can
still be physically present. The harness now tests consistency
before using physical score counts in a controlled delete benchmark.

## Fix and gates

The [dated post-fix amendment](https://github.com/nico-occhino/postgresql-learned-indexes/blob/75b23188974eaefe802a39299c4cc818401bc654/docs/research/DLI_BEST_CONSTANT_R_POSTFIX_AMENDMENT_2026-11-28.md)
records engineering commit
`75b23188974eaefe802a39299c4cc818401bc654`. Both Constant-R pilot
arms record the post-VACUUM count and allow one logged ordinary
follow-up cleanup when the count is high. A shortage or unresolved
mismatch stops the run. The exhaustive scored-work and exact recall
gates are unchanged.

| Local gate | Evidence |
|---|---|
| Offline suite on engineering branch | 41 tests passed. |
| Live pin regression | Retained five deleted TIDs under contention; the unresolved retry failed closed; the retry after pin release restored parity and exact top-30. |
| Original batch-4 plan, controlled post-fix | All 135 identified excess TIDs removed before threshold rebuild; zero duplicates and zero missing live TIDs; both allocations exact. |
| Native SQL, corruption, WAL | 34 PASS markers. |
| Reuse and crash injection | 15 legacy, 17 drained-buffer, 19 buffer-anchor, 21 metadata PASS markers. |
| 125K stopped-cluster restore | Three additional publications, retained page roots, exact query and WAL recovery passed. |
| Interrupted vacuum and consolidation | Both mid-publication crash suites passed, including committed recovery. |

No native C code or frozen R3 runner changed. The post-fix stage uses
the byte-identical release
`942be0a8b9466b334d2291baf2aaa3656b4fd8d3b607d658298eb7fe850f3400`
so the harness is the only treatment-independent change. The repeat
fault-disabled build from the same native source produced
`eccb88ae933b8b363cbeb98b0974919213ba722393af2670eafe40cfd7d8af5b`.
Both releases were checked for absence of the fault-injection GUC.

The workload concern applies to E1 as well. No frozen R3 Constant-R
primary windows have passed or been submitted. The older three-snapshot
pilot 25889138 passed its own known-answer and bracket gates, and
remains evidence for that prefix. Existing accepted delete fixtures
retain their specific scope. There is no basis to extend their claim
to a new workload whose physical-count gate fails. R3 Constant-R
stays held pending a separate author-approved change to its runner.

## Artifact and job pins

- `Research-Results/2026-11-28-pg-constant-r-audit` contains the
  per-posting CSV, raw ledgers, reproduction scripts and recovery logs.
  `POSTING_IDENTITIES.csv` contains 284 observed rows across the
  natural E1, controlled and pre-cleanup post-fix cases, with TID,
  source ID, heap visibility/line-pointer flag, component, level,
  bucket, publication generation, operation and writer batch.
  Its SHA-256 is
  `c0814a89504b9e38254799985c80f947c9f9509530676b129057e43167367df0`.
  The verified manifest SHA-256 is
  `53b5fab6e26d98f8ed6e8ae9614c7a54f2338c7f21085dcba9265f2e97d85776`.
- Post-fix PBS job `26077108.pbs-m1`, queued at 11:33 CET on
  28 November. Stage `stage-pg-best-const-postfix.IXkGC25o`,
  deployment SHA-256
  `8338f0ad78d6337d9f2fcf7d6659748ed9fbc2ef3a6a5fbf35464268e9f43430`;
  source bundle SHA-256
  `7cc8a8effb1448a15e4430202c9c22a30bf8fd7562c67c92f5fc23cf19a0e161`.
  Request 8 AMD CPUs, 96 GiB RAM, 100 GiB SSD and 24 h. Report no
  Constant-R delete result until the full archive and validator pass.
