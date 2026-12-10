# Crash recovery, WAL completeness and MVCC visibility: local engineering tests, 10–11 December 2026

**Local engineering tests on disposable WSL clusters, not benchmarks.** PostgreSQL counterparts of Qdrant A15 (crash
injection) and A16 (snapshot/restore), asked for in the Qdrant side's overnight brief of 10 December. No MetaCentrum
job. Proposals for MetaCentrum-scale versions: [A15-PG / A16-PG draft](architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md).

## Build under test
- **Sealed Task 4.3 runtime 26336463**, the one every Task 4.3 job ran: `runtime.tar.gz` SHA-256 `48b51ab1…`,
  fetched from the D-PG stage and unpacked locally; `vector.so` `9cf5bbcb…` and `lmi.so` `8c490536…` checked against the
  stage's `binaries.sha256` by the runner. Extensions dli 0.12, lmi 0.1, vector 0.8.7. Its DLI is the combined
  DLI-best build (engineering branch `75b2318` plus counters), not this branch's `native/dli/fork`.
- One test (§3) also ran on this branch's own build (`run_wsl.sh --learned`), as stated there.

## 1. Crash recovery on the sealed build (A15 counterpart) — 100 of 100 trials passed
`native/dli/tests/run_task43_build_trials.sh RUNTIME TRIALS SEED OUT` → `crash_trials.py`. Fixture: 60,000 seeded rows
of `halfvec(32)`, a temporal DLI index with DLI-best's options (`temporal, recycle_postings, track_live`,
`dli.temporal_consolidate = on`), published with seeded shape-correct routers through `dli_research.compact_temporal`
(the bucket count read from the index's training header). Each trial draws from its seed an operation (bulk insert of
2,000–10,000 rows, bulk delete, insert+delete transaction, VACUUM, publication), a kill (SIGKILL of the working
backend, after which the postmaster resets every backend and replays WAL, or an immediate stop and restart) and a
delay inside the operation's measured uncrashed duration. After recovery: the server accepts connections; the page
census completes; the live set read through the index at the exhaustive budget equals the heap's (count, distinct
count, id sum); for 5 fixed queries the index's 30 best scores equal a sequential scan's; then VACUUM and a
publication complete and the checks pass again.

| Run | Seed | Trials | Passed | Kills (backend SIGKILL / immediate) | Interrupted mid-operation | Longest recovery | Evidence (SHA-256) |
|---|---|---:|---:|---|---|---:|---|
| A | 20261211 | 40 | 40 | 25 / 15 | 19 (insert+delete 9, insert 7, delete 2, publication 1) | 1.05 s | `engineering/crash-wal-20261211/runA-…jsonl` `3106cef7…` |
| B | 20261212 | 40 | 40 | 27 / 13 | 24 (insert+delete 13, insert 9, delete 2) | 0.82 s | `runB-…jsonl` `c95fbca8…` |
| C | 20261213 | 20 | 20 | 13 / 7 | 5 (insert+delete 2, insert 2, delete 1) | 0.64 s | `runC-…jsonl` `dd10007c…` |

**Coverage limit:** a publication on this fixture took about 14 ms and VACUUM about 46 ms uncrashed (debug run, seed 2), so random kills landed
inside a publication only once and never inside VACUUM; those paths are covered by the existing hand-placed
interrupted-consolidation and interrupted-publication fixtures (`run_wsl.sh --learned`, research build) and are the
reason A15-PG proposes hook- or progress-timed kills. The census's `unclassified_unreachable_pages` (2–447 after a
crash) is the known page leak of this build, not a failure.

## 2. MVCC visibility under a writer and a publishing maintainer — 0 violations in 3,200 reads
`concurrency_visibility.py` (run by the same runner with `CONCURRENCY_SECONDS=60`) on the fixture left by the crash
trials: one writer commits transactions inserting 200 and deleting 100 rows; one maintainer alternates a publication
and VACUUM; R readers each repeat a REPEATABLE READ transaction reading the full live set twice under one snapshot,
through the DLI index at the exhaustive budget and by sequential scan; a difference (lost, phantom or duplicated row;
count, distinct count, id sum and id-list md5) is a violation.

| Run | Readers | Reads | Violations | Writer commits | Publications + VACUUM |
|---|---:|---:|---:|---:|---:|
| B | 1 / 4 / 8 | 271 / 436 / 584 | **0 / 0 / 0** | 1,673 / 167 / 97 | 23 / 55 / 36 |
| C | 1 / 4 / 8 | 380 / 692 / 837 | **0 / 0 / 0** | 569 / 258 / 148 | 189 / 86 / 53 |

Run B's 1-reader configuration recorded one maintainer error and stopped its maintainer: the writer changed the
model shape the index required between the maintainer's header read and its publication, and the access method
refused the mismatched model ("requires a trained model for level 1 with 10 buckets", fail-closed). That is a race in
the test, fixed in run C (re-read the header and retry, at most 3 times); run B's runner then exited before its WAL
check.

## 3. WAL completeness and physical replication (A16 counterpart) — no inconsistency, identical pages
A primary with `wal_level = replica` and **`wal_consistency_checking = 'all'`** streams to a standby made by
`pg_basebackup -R`: every WAL record carries a full-page image, and the standby compares it with the page it replayed
and stops on any difference. Both DLI and CLI write their WAL through PostgreSQL's generic WAL, which this setting
covers. After the run: the standby must have replayed the primary's final position with no inconsistent page or
PANIC; both clusters are shut down cleanly and every index file of the dli, cli, lmi, ivfflat and hnsw access methods
is compared page by page (only the free-space hole between `pd_lower` and `pd_upper` masked; trailing all-zero pages
that a crash left unextended on one side are counted, any other extra page fails) by
`native/lmi/tests/wal_check_compare.py`.

| Run | Build | Workload replayed | Result |
|---|---|---|---|
| `run_wsl.sh --learned` with `WAL_CHECK=1` | this branch's build | the whole learned suite (41 PASS lines: LMI, CLI, DLI, temporal, recovery, crash cases) plus a rebuilt CLI fixture | **PASS**: no inconsistency; 19 indexes (cli 1, dli 11, lmi 7), 1,049 pages identical |
| C (sealed build) | sealed Task 4.3 build | 20 crash trials and 3 minutes of writer + maintainer + readers, standby on a replication slot | **PASS**: no inconsistency; replayed to 2/E8BF6920; 1 DLI index, 5,557 pages identical (this run's message did not yet print the trailing-page count) |
| A (sealed build) | sealed | 40 crash trials | **not evaluated**: without a replication slot the standby fell behind early (WAL segment removed; 256 MB `wal_keep_size` too small with full-page images); its log shows no inconsistency |
| B (sealed build) | sealed | 40 crash trials and the concurrency run | **not evaluated**: runner stopped after the concurrency race (§2); its standby log shows no inconsistency and no removed segment |

A first sealed-build debug run without the trailing-page rule failed on a size difference: the primary's DLI file
had 2 more pages than the standby's after crashes; the comparator then compared common pages only for that file. The
rule now checks such extra pages are never-initialised (all-zero), which is ordinary PostgreSQL behaviour after a
crash between file extension and the first WAL record; any initialised extra page would be a WAL defect.

## 4. Logical dump and restore loses the learned state
On the sealed build (20,000 rows, one publication): the source index was at generation 2 with a model page and 175
active posting pages. After `pg_dump -Fc` / `pg_restore` the index is rebuilt by `CREATE INDEX`: generation 1, no
levels, no model page, all 20,000 rows in the mutable buffer (`temporal_status` "ready" for training) and the same
training request (32 dimensions, 10 buckets). **A logical restore must retrain and republish** before the index routes
again; physical backups, replicas and PITR keep the learned state (§3).

## 5. Not done tonight
- CLI and C-CLI crash trials on the sealed build (CLI recovery is covered by `native/cli/tests/recovery.sh` with a
  never-crashed twin, on this branch's build; CLI WAL by §3's learned-suite run).
- Point-in-time recovery to an LSN between two publications (proposed in A16-PG).
- Scale: 60,000 rows of dimension 32 locally; the A15-PG / A16-PG drafts use the 1M plans.
