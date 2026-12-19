# PostgreSQL learned-index research status

Newest checkpoint first; every section below the first is dated history. The document index is
[README.md](README.md); every job, rerun and stage is in the
[Task 4.3 manifest](task43/TASK43_FEASIBILITY_MANIFEST.md).

## Current state, 19 December 2026

**The primary campaign is complete: 674 of 675 windows are verified.** Llama W1 HNSW 26515988 stays failed on the sealed build
([diagnostic](task43/primary/LLAMA_DIAGNOSTIC_2026-12-15.md)).

| Study | Verified | Analysis | Released |
|---|---:|---|---|
| A9 | 377 of 378 | two analyzers agree | [16 December](task43/A9_PG_RESULTS.md) |
| W3–W5 | 226 of 226 | two analyzers agree | [17 December](task43/W3_W5_PG_RESULTS.md) |
| A14.3 | 71 of 71 | two analyzers agree, after one correction in the second | [17 December](task43/A14_3_PG_RESULTS.md) |

**Follow-up work from the separate branch `engineering/metrics-leak-20261216`** (protocol
`docs/research/task43/metrics/PROTOCOL_2026-12-16.md` there, frozen before its first measurement). This branch and the sealed
build do not change.

- **AG News and Llama:** Euclidean and inner-product support for E1, DLI-best and S-LMI/4, with HNSW measured again. All 46 windows
  are verified, two analyzers agree, and the [results](task43/METRICS_PG_RESULTS.md) are released (19 December). DLI-best needs 17–30% less work
  than E1 on AG News and no less on Llama, where HNSW never reaches 0.90. This follows the A9 results, so it is not an original A9 confirmation.
- **Page reuse:** two analyzers agree, and the [results](task43/PAGE_REUSE_RESULTS.md) are released. The index is 11–36% smaller, answers and
  work are identical, and latency stays within 5%. No released study needs a rerun.
- **Correction.** Earlier sections here say that the Task 4.3 runtime lacks the page-leak fix. Its DLI source `75b2318` contains
  the fix, but our runs never switched it on. For DLI-best with deletes the fix itself had a defect: the next publication
  after a vacuum publication stopped with an error. It is repaired on the separate branch (`0203ebd`). Page reuse was off
  in every released run, so no released result is affected.

**Second analyzer for Qdrant A13 (100M).** The [independent analyzer](a13_independent/README.md) applies A13.16 since 16
December. Its hash was committed before any A13 output was opened.

## History, 16 December 2026

On 15 December at 15:22 UTC all 675 [v5 windows](task43/primary/windows-v5.json) had PBS receipts. The plan follows the
[first recovery](task43/primary/RECOVERY_2026-12-15.md), the [AG News split](task43/primary/AGNEWS_RECOVERY_2026-12-15.md)
and [six later cuts](task43/primary/CUTS_RECOVERY_2026-12-15.md). The table counts the latest attempt per window at 13:11 UTC
on 16 December.

| Study | Verified | Running | Queued | Failed | Total |
|---|---:|---:|---:|---:|---:|
| A14.3 | 70 | 0 | 1 | 0 | 71 |
| A9 | 377 | 0 | 0 | 1 | 378 |
| W3 | 161 | 3 | 0 | 0 | 164 |
| W4 | 31 | 0 | 0 | 0 | 31 |
| W5 | 31 | 0 | 0 | 0 | 31 |
| Total | 670 | 3 | 1 | 1 | 675 |

- A [storage fault](task43/primary/STORAGE_RECOVERY_2026-12-16.md) on 15 December stopped eight W3 S-LMI windows before any
  measurement; their reruns are verified. It also damaged the rebuild logs of three more, resubmitted by author decision.
- The [A9 analysis](task43/primary/A9_ANALYSIS_2026-12-16.md) agrees between two analyzers.
  **[A9-PG results](task43/A9_PG_RESULTS.md) are released.**
- A14.3 C-CLI gate 26508944 passed. All 37 follow-up jobs were submitted.
  Four incomplete windows involving adan42 were resubmitted on other adan nodes.
- Llama W1 26515988 failed mutual tie containment. The [diagnostic](task43/primary/LLAMA_DIAGNOSTIC_2026-12-15.md)
  repeated it: float32 rounding at a near-tie. Llama W1 stays unavailable.
- The [IVFFlat admission amendment](task43/primary/IVFFLAT_EMPTY_2026-12-15.md)
  followed the failures. All ten attempt-2 jobs are verified. The
  [batch and probe report](task43/primary/IVFFLAT_EMPTY_COUNTS_2026-12-15.csv)
  is complete: 18 empty measured queries, all at 1 probe, at most two per batch. No new performance claims.
- [A15-PG](engineering/A15_PG_RESULTS.md) has independent agreement.
- **Released 15 December, descriptive, two analyzers agreed:** [F-PG matched cleanup](task43/fpg/FPG_MATCHED_CLEANUP_RESULTS.md),
  [M-PG used footprint](task43/mpg/MPG_USED_FOOTPRINT_RESULTS.md) and [A12-PG](task43/A12_PG_RESULTS.md).
  **With equal cleanup DLI-best no longer beats IVFFlat on work on W2.** Quote the released W2 control rows only with it.
- Analyzers for W3–W5, A9 and A14.3 are written and tested on synthetic data. Each study is analysed once, when
  all of its windows are verified ([analysis note](task43/primary/ANALYSIS_NOTE_2026-12-15.md)).

## History, 14 December 2026

[Primary freeze](task43/primary/FREEZE_2026-12-13.md) `84563d1` and
[amendment](task43/primary/AMENDMENT_2026-12-14.md) `fb7d604` use sealed build 26336463.
At 14:59:55 UTC, **613 of 650 windows had been submitted**, including 47 verified.
The author removed the local 106-node ceiling. PBS schedules the queue.
The five dispatch groups added 467 distinct windows requesting 512 nodes.
Across all active jobs, 46 nodes were running and queued jobs requested 569 nodes.
The table counts windows and excludes superseded attempts.

| Study | Planned | Verified | Running | Queued | Unsubmitted |
|---|---:|---:|---:|---:|---:|
| A14.3 | 71 | 2 | 0 | 32 | 37 |
| A9 | 368 | 30 | 44 | 294 | 0 |
| W3 | 149 | 5 | 0 | 144 | 0 |
| W4 | 31 | 5 | 1 | 25 | 0 |
| W5 | 31 | 5 | 1 | 25 | 0 |
| Total | 650 | 47 | 46 | 520 | 37 |

All three IVFFlat replacements passed with 8 GB during construction. The shorter
A9 HNSW and A14.3 CLI gates also passed. The [manifest](task43/TASK43_FEASIBILITY_MANIFEST.md)
retains the three failed builds and two walltime cuts. All 37 unsubmitted windows
depend on queued A14.3 C-CLI gate 26508944. After it passes archive and placement
verification, use the same approval-v2 with `dispatch_v5.py --queue-all`.
[Evidence and pins](EVIDENCE_INDEX.md).

- [A15-PG](engineering/A15_PG_RESULTS.md) completed every arm. HNSW 26494423 and 26494424 ended in PASS. Independent recount agreed on 14 December across all 24 applicable cells.
- F-PG matched cleanup (26505586) and A12-PG (26503971) finished analysis. M-PG used-footprint evaluations (26505456, 26505457, 26505459, 26505460) finished. All three await independent agreement.
- No open execution decision. PostgreSQL takes priority if independent checks overlap in January.

## History — 13 December 2026, 18:21 UTC

* Task 4.3 released values remain unchanged. [W2 control cleanup limitation](task43/fpg/FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md)
  affects 20 comparisons. Descriptive sensitivity 12/33 windows complete. Full admission and peer check pending.
* [A15](engineering/A15_PG_RESULTS.md) learned arms 160/160 checks passed. C-CLI publication never reached.
  HNSW checkpoints complete, insert/delete/VACUUM running. A16 complete with logical dump limitation.
* [A9](task43/a9pg/PROTOCOL.md) seven input validations passed. Five cosine candidates, two pending native support.
  [Feasibility](task43/PG_FEASIBILITY_2026-12-13.md) staged, awaiting author approval.
* Review [A12](task43/A12_PG_FREEZE_CANDIDATE.md), [cost note](task43/fpg/FPG_MATCHED_COST_PROPOSAL_2026-12-13.md),
  [audit](task43/PG_AUDIT_2026-12-13.md) and [capacity](task43/PG_CAPACITY_2026-12-13.md).
  Primary execution target 3 January 2027, results freeze 10 January.

## Historical checkpoint — 12 December 2026, 16:00 UTC

**Task 4.3 results: all three studies released** (M-PG, D-PG work and confirmatory latency plus the descriptive
single-cluster table, F-PG with 91 agreed comparisons).

**Robustness at 1M on the sealed Task 4.3 build:**
- **A16-PG complete, 10/10 passed** ([results](engineering/A16_PG_RESULTS.md)): streaming replicas under
  `wal_consistency_checking = 'all'` replayed batches 0–20 with 0 inconsistencies, 1,000/1,000 identical answers and
  identical index pages for E1, DLI-best, CLI, C-CLI and HNSW; point-in-time recovery exact for all five. A logical
  dump loses the learned state: DLI is rebuilt untrained, CLI and C-CLI indexes are not restored.
- **A15-PG** (recorded reruns 26476056–65 after a driver bug in the completion step, fixed and reproduced locally):
  E1 and DLI-best complete, 80/80 trials passed, kills proven mid-statement at every kill point including checkpoints;
  CLI publication+checkpoint passed 16/16; CLI, C-CLI and HNSW jobs running ([results](engineering/A15_PG_RESULTS.md)).

**Open author decisions:** none. A13 independent analyzer ready (`7927255`).

## Current state — 12 December 2026, 00:00 UTC

**Task 4.3 results: all three studies released (two-analyzer agreement).** M-PG (9 Dec); D-PG work and confirmatory
latency cells (9 and 11 Dec) plus the agreed descriptive single-cluster table ([§2b](task43/dpg/DPG_RESULTS.md));
**F-PG released 11 Dec** (91 comparisons, [FPG_RESULTS.md](task43/fpg/FPG_RESULTS.md)). Cross-engine table updated.

**Open author decisions:** none. **In progress:** A15-PG / A16-PG local rehearsals (HNSW A15 running; A16 and the
shortened-delay VACUUM/publication reruns queued); the 20 jobs (authorised) are submitted when they pass. A13
independent analyzer ready (`7927255`).

## Current state — 11 December 2026, afternoon

**Open author decisions (first).**
1. **A15-PG execution questions** (end of [A15_PG_A16_PG_PROPOSAL](architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md)):
   (a) the frozen W1 plan has no deletes, so the delete and VACUUM kill points cannot occur on it; proposal: the 1M W2
   plan for every arm; (b) HNSW oracle: no phantom ids, recall recorded; (c) base batch 18, two jobs per arm; (d)
   unreached kill points reported separately (or replaced with the next seed). No A15-PG job is submitted before these
   are answered.
2. **A16-PG:** the driver does not exist yet; it is written and rehearsed after A15-PG, then submitted.

**In progress.**
- **A15-PG driver** (`native/dli/experiments/a15pg.py`): local rehearsal on a 200,000-row fixture with 25% deletes per
  batch; every kill is classified (mid-statement proven / kill after completion / not proven / not reached) from the
  transaction's fate after recovery and WAL positions. Earlier rehearsal: DLI-best 40/40 passed, kills landing in
  insert 8, delete 4, vacuum 6, publication 8, checkpoint 0 (local in-memory /tmp makes checkpoints instant; a
  repeated-checkpoint method is being retested). Results skeletons written
  ([A15](engineering/A15_PG_RESULTS.md), [A16](engineering/A16_PG_RESULTS.md)).
- **Analysis jobs** 26457242 (D-PG rerun, descriptive) and 26457243 (F-PG + 9 rows): queued; hashes published when
  done; then the Qdrant checks, DPG_RESULTS §2b and the F-PG release.
- **A13 independent analyzer** updated (manifest admission, E-9, A13.13), 11 tests OK, hashes committed (`7927255`)
  before any A13 output.

## Update — 11 December 2026, 12:20 UTC (author decisions applied)

- **D-PG:** preregistered fallback applied (dated note `7c4f2d6`). **Confirmatory latency cells released** from the
  original runs with the cross-cluster limitation ([DPG_RESULTS.md](task43/dpg/DPG_RESULTS.md) §2); the single-cluster
  rerun is analysed as a descriptive sensitivity table by job 26457242 (queued), then cross-checked by the Qdrant side.
- **F-PG:** the 77 agreed decision comparisons are written up with an analysis ([FPG_RESULTS.md](task43/fpg/FPG_RESULTS.md)):
  DLI-best needs less work than E1 in 11/11 cells; against HNSW worse wherever decidable on W1, not decidable on W2;
  against IVFFlat better in 13 of 22 (all W2); C-CLI better than DLI-best in 11/11, CLI in 6. Job 26457243 (queued) adds
  the 9 descriptive correlated rows; release after their cross-check.
- **A15-PG / A16-PG: frozen** (protocol note `7c4f2d6`); jobs authorised (8 CPU, 96 GB, ≤ 24 h, by arm, zenon
  excluded). **Not yet submitted:** the frozen design needs a driver that replays the 1M W1 plan with real trained
  publications for E1, DLI-best, CLI and C-CLI, times kills from each publication's progress, and runs PITR; the local
  tests used a 60,000-row fixture without real training. The driver is built and rehearsed locally first; submission
  and its manifest record follow.
- Open: nothing for the author until the two jobs and the Qdrant checks return.

## Morning report — 11 December 2026 (overnight, author away)

Work followed the Qdrant side's overnight brief of 10 December. No push; no merge; no grid, threshold, family or
estimator change; no Qdrant output opened. Commits are local on `research/cli-postgresql-20261128` (from `10d1f1c`).

1. **Finished.** F-PG: every window done (rerun 26437703 exit 0); final input list
   `task43-fpg-inputs-20261210/fpg_inputs.json` `6c67d586…9ce8` (363 windows, 78/78 cells) published; first analysis
   job **26446733** running (see the manifest for its exit and `FPG.json` hash once it ends). D-PG single-cluster
   rerun: see the D-PG line below. Local engineering tests: crash recovery 100/100, MVCC visibility 0 violations in
   3,200 reads, WAL consistency PASS ([record](ENGINEERING_CRASH_WAL_TESTS_2026-12-11.md)).
2. **Failed, and reruns.** No job failed overnight. Local: two sealed-build WAL runs could not be evaluated (standby
   fell behind without a replication slot; a race in the test's maintainer) — fixed in the test and rerun (run C
   PASS); a `run_wsl.sh` CLI fixture step that assumed earlier state was removed. A first local run filled the 12 GB
   tmpfs `/tmp` with this session's own scratch clusters; they were removed.
3. **Engineering results.** See item 1 and the [record](ENGINEERING_CRASH_WAL_TESTS_2026-12-11.md); logical
   dump/restore loses the learned state (retraining needed); A15-PG / A16-PG drafts for freezing.
4. **Documents changed (commits).** `f558d7f` training-realisation addendum (25 split E1/DLI-best cells, committed
   while 26446733 was queued); `5c4f81a` D-PG rerun input builder; `bbc5579` F-PG results structure (placeholders);
   `0b075ab`, `625ad46`, `8f554bb` tests, engineering record, cross-engine table, A15-PG/A16-PG drafts, DLI README;
   this STATUS update.
5. **Waiting for the author.** See "Open author decisions" below.

## Current state — 11 December 2026

**Task 4.3 (PostgreSQL).**
- **F-PG:** all 363 windows admitted, 78/78 cells covered; input list published (`6c67d586…9ce8`). First analysis
  job 26446733 (stage `task43-analysis-stage-7332781`) running; its rebuilt list must equal the published one. The
  Qdrant side's independent job 26446734 (analyzer `13ece743…`, dated note `8e0321d32`) runs on the same list. Results
  structure only in [FPG_RESULTS.md](task43/fpg/FPG_RESULTS.md); the training-realisation limitation is
  preregistered (note and addendum).
- **D-PG:** work cells released (9 December). Single-cluster rerun: every multi-node part in one cluster; shard round
  trips 0.6–2.7 ms (before 37–67 ms). Its exact-work check fails for DLI-best parts whose shards changed CPU
  generation and for every HNSW part ([diagnosis](task43/TRAINING_NONDETERMINISM_2026-12-10.md)); under the dated
  note this stops the rerun before analysis. Latency cells pending; fallback on 2 January 2027 (latency as computed
  from the originals, stall as a stated limitation).
- **M-PG: released** (9 December; 859 values agreed).
- **Engineering:** [crash/WAL/MVCC local tests](ENGINEERING_CRASH_WAL_TESTS_2026-12-11.md) on the sealed build;
  [cross-engine table](CROSS_ENGINE_TABLE.md) of released values.
- **Page leak.** The fixed build re-measured at 10M (job 26407830): 0 unclassified unreachable pages (before the fix
  2,039,405), the 1,002 protected build pages remaining, index 40.2 → 25.7 GB, memory peak 93.4 of 96 GiB. **Every
  Task 4.3 run uses the leaking build.** The leak costs space (index size, and with it memory footprint F in M-PG and
  read volume under a cap); it does not change answers, recall or the work counts (leaked pages are unreachable, never
  scanned). The fix is on `engineering/page-leak-remeasure-20261208`, merged only after the freeze.
- **Merge policy:** no rebase ever; no merge into the research branch or `master` and no upstream update (PostgreSQL
  18.7, pgvector 1.0) before the results freeze (about 10 January 2027).

**Open author decisions.**
1. D-PG rerun: its exact-work check cannot pass across CPU generations (and never for HNSW). Choose: (a) fall back
   now (option 1); (b) replace the exact check by a noise-tolerant one under a dated note and analyse the rerun list;
   (c) rerun pinned to the original parts' CPU generations. Until then no rerun analysis job is submitted (the
   one authorised job is held). **Update 02:15 UTC:** all 25 parts done; work equal in 6 of 20 DLI-best parts,
   different in 14 DLI-best and all 5 HNSW parts; round trips 0.65–2.81 ms everywhere; rerun list published
   (`700da7bf…955c`).
5. F-PG coverage (descriptive, no decision affected; F-PG otherwise AGREED, 77 comparisons): add index-only ratios
   beside the 5 correlated work rows (protocol's literal reading), and correlated latency rows for DLI-best vs HNSW
   and vs IVFFlat (protocol unclear)? Either needs a dated note and both analyzers rerun on the same list.
2. A15-PG / A16-PG drafts: freeze, change or drop.
3. F-PG: once both analyses end, the comparison and release (no decision needed unless they disagree).
4. Kerberos: the frontend ticket from the 21:55 UTC login expires 07:55 UTC (11 December) and is not renewable;
   `kinit -r 7d` keeps the monitor alive.

## State — 10 December 2026, 10:00 UTC

**Task 4.3 (PostgreSQL).** No Task 4.3 number is reported before the independent analyzer agrees.
- **M-PG (memory): RELEASED** (9 December). Two analyzers agree: 859 values, 0 disagreements at 1e-9
  ([MPG_RESULTS.md](task43/mpg/MPG_RESULTS.md)). Under a quarter of F, p50 latency grows 1.85× (DLI-best) to 16.7×
  (CLI); answers are identical under every cap.
- **D-PG (distribution): work cells RELEASED; latency cells open.** Two analyzers agree on all 18 comparisons
  (618 values, identical decisions; [DPG_RESULTS.md](task43/dpg/DPG_RESULTS.md)). The original parts ran across
  clusters, which confounds latency. The author's single-cluster rerun (26424103–127; placement verified, every
  multi-node part in one cluster) **failed its exact-work check**: DLI-best's router training is not bit-reproducible
  across CPU generations (exact on the same Zen generation, 3 of 3 parts; different otherwise), and HNSW differs by
  design. Diagnosis: [TRAINING_NONDETERMINISM_2026-12-10.md](task43/TRAINING_NONDETERMINISM_2026-12-10.md). The ten
  S = 4 parts are held (`qhold`); the author chooses between the fallback (latency as computed, stall as a limitation;
  automatic on 2 January 2027), a noise-tolerant check, or a rerun pinned to the original CPU generations.
- **F-PG (filtering): all windows done except one rerun.** 362 windows admitted across wave 1 (51 complete, 18
  recovered at their walltime cut, 9 stopped by the delete-cleanup gate and resumed), continuation 1 (62),
  continuation 2 (2), continuation 3 (219, all exit 0) and one earlier rerun. 77 of 78 cells are fully covered
  (batches 0–20, query ranges tiling, no overlap). The last window, W1 HNSW `test_ind_0.01` batches 19–20, hung on an
  unreachable node (26399984, no output for 34 h) and is rerun as **26437703** (queued); then the F-PG input list,
  first analysis and cross-check. The delete-cleanup fix held: in 290 checked W2 batches, 24 needed the one VACUUM
  retry and none stayed unresolved. **Disclosure needed before the F-PG analysis:** 67 of 78 cells are split across
  windows, and E1/DLI-best replays train different models (training nondeterminism above); CLI/C-CLI replays
  reproduce theirs.
- **Analysis and cross-check:** see the [cross-check request](task43/TASK43_CROSS_CHECK_REQUEST.md).

**Merge preparation.** `engineering/merge-prep-20261209` (`9ddd7f3`): `run_wsl.sh` runs on the sealed 18.6 runtime
(`PG_RUNTIME`) because the pinned 18.6 Ubuntu packages left the archive; learned suite 41 PASS on the merged tree. No
merge before the freeze (merge policy below).

## State — 9 December 2026, 08:00 UTC

**Task 4.3 (PostgreSQL).** No Task 4.3 number is reported before the independent analyzer agrees.
- **F-PG (filtering):** wave 1 (78 windows) is over: 47 complete, 18 cut at 24 h and recovered at their cut (completed
  batches admitted, the half-written batch excluded), 9 W2 windows stopped by the delete-cleanup gate, admitted up to
  their stop and resumed on the fixed runner (one retry of VACUUM, gates unchanged). Continuations on stage
  `fpg-primary-74f4330`, zenon cluster excluded: continuation 1 (64 jobs, 37 done), the ninth resume (2), and
  continuation 3 (219 jobs, 26413146–26413365, planned from the real cut points: 2,586 node-hours, longest window
  16.0 h). Projected finish about 13–18 December. A 30-minute monitor recovers cut windows and reruns instant
  failures once. See the [re-plan](task43/fpg/FPG_REPLAN_2026-12-08.md) and the manifest.
- **M-PG (memory): all runs complete.** Final B = 423,067,648 bytes (peak anonymous + peak shared at 1M). All 18
  capped evaluations passed (limits verified, answers identical to uncapped). First-analysis output committed;
  waiting for the second analyzer.
- **D-PG (distribution): all 25 main parts admissible.** 24 passed outright; the rerun 26395824 of the instant failure
  26377809 has complete data and is admitted under the dated stop-check note (its launcher waited for hung pbsdsh
  workers although every server had stopped; the stop check is now robust). Analysis next.
- **Analysis and cross-check:** first analyzer `native/dli/experiments/analyze_task43.py`; input lists with batch ranges
  for partial windows (`tools/task43_make_inputs.py`); the Qdrant side's independent analyzer is committed
  (`68ee3ff7e`); see the [cross-check request](task43/TASK43_CROSS_CHECK_REQUEST.md).

**Page leak: fixed at 10M (engineering branch).** Job 26407830: 0 unclassified unreachable pages (before the fix
2,039,405), the 1,002 protected build pages remaining, index 40.2 → 25.7 GB; memory peak 93.4 of 96 GiB. The Task 4.3
runtime does not contain the fix ([result](architecture/DLI_PAGE_LEAK_REMEASUREMENT_PROPOSAL_2026-12-07.md)).

**Cross-checks of Qdrant results.** A14.1, A14.2 and A14.4 agree ([a14_independent/README.md](a14_independent/README.md));
A14.3: **agreed and released** (independent job 26413368: 16 rows, 720 values ≤ 4.0e-14, every decision identical;
Qdrant's `RESULTS_A14_3_DISTRIBUTED_CLI.md` at `5b0770b90`). The independent A13 (100M) analyzer is written and its hash committed before any
A13 output ([a13_independent/README.md](a13_independent/README.md)); its run needs the author's go.

**Local regression, 7 December 2026 (research branch at `5c343af`).** Python: `tests/` 238 passed (13 skipped);
independent analyzers, `recall_boundary`, `tools` and `native/dli/tests` 99 passed. Native SQL
(`native/lmi/tests/run_wsl.sh --learned`: PostgreSQL 18.6, pgvector f37c13f with the overlay): exit 0, 40 PASS lines
(LMI, CLI, DLI and temporal suites, crash and WAL-replay cases); the one `55P03` lock-timeout line is the expected
error inside the CLI deferred-publication case, which then passes.

**A13 (100M) in PostgreSQL: not run** (author, 8 December 2026). The 100M question is answered on Qdrant (A13);
PostgreSQL's scale evidence is its 10.12M studies. PostgreSQL's role in A13 is the independent analysis
([a13_independent](a13_independent/README.md)), run when Qdrant's A13 outputs exist.

**Open engineering.**
- **Merge policy (author, 9 December 2026):** no rebase, ever (job provenance cites exact commits); no merge of
  `engineering/merge-prep-20261209` into the research branch or `master`, and no upstream update, before the results
  freeze (about 10 January). Upstream stays PostgreSQL 18.6 and pgvector 0.8.7 (`f37c13f`); PostgreSQL 18.7 and
  pgvector 1.0.0 are future work (pgvector 1.0 likely breaks the overlay, which clones IVFFlat internals). The
  merge preparation (page-leak fix, planner, worker) is tested locally
  ([MERGE_PREPARATION](architecture/MERGE_PREPARATION_2026-12-09.md)); Task 4.3 stays on the unchanged research build.
- **Planner:** the default PostgreSQL planner does not choose the DLI index by itself; experiments force the named index
  plan and audit it (named-plan audits in every run). Planner work is on `engineering/dli-planner-20261124` (578cf16), not
  merged into the research branch.

## M-PG 1M builds (3 of 6 finished) and the A13 100M md5 check, 7 December 2026

**1M builds** (stage `mpg-build1m-0b1a2c6`): E1 26375533, DLI-best 26375534, HNSW 26375536 exit 0, every gate passed on
the 1,000-query test panel at batch 20, clean stop, archives verified. F (bytes): E1 5,684,077,882; DLI-best
6,278,718,778; HNSW 3,723,960,728. Knobs (C1 integer rule): E1 28,000 (0.9112), DLI-best 20,000 (0.9238), HNSW 30
(0.9042, first grid point). Budgets ceil_MiB(B + f·F), B = 318,783,488 bytes (f = 1 / 1/2 / 1/4): E1 5,725 / 3,015 /
1,660; DLI-best 6,292 / 3,298 / 1,801; HNSW 3,856 / 2,080 / 1,192 MiB. IVFFlat 26375535, CLI 26375537, C-CLI 26375538
running. Capped evaluations need a separate authorisation.

**A13 100M corpus.** David Procházka added the account to the `coda` project group. The SISAP 2024 file
`/auto/projects-du-praha/coda/datasets/sisap24/laion2B-en-clip768v2-n=100M.h5` (156,893,510,429 bytes; the same inode
as `sisap23/`) is readable; the group's records give md5 `9d8ee3347b1edf136b3ef38162ac05c3` (the A13.8 frozen value)
and sha256 `cdbac6d2…cfe5`. A record is not a verification: author-authorised job **26376629** (1 CPU, 4 GB, 3 h)
hashes the file in place and writes a receipt to `a10-20261202/a13-100m-md5/`. The A13 branch decision (A13.8,
deadline 2026-12-13 23:59 CET) is recorded on the Qdrant side from that receipt.

**A13 100M md5: VERIFIED** (job 26376629, elmo2-3, 920 s, finished 2026-12-07T18:37:07Z). md5
`9d8ee3347b1edf136b3ef38162ac05c3` = the A13.8 frozen value; sha256 `cdbac6d2cbc91cd0c78b01b0b869b58dce39aacced9767b57082c6e4ce63cfe5`
= the group's record; 156,893,510,429 bytes read in full. Receipt `a10-20261202/a13-100m-md5/receipt-26376629*.json`,
SHA-256 `18b92000d385d1411c843bf3916e273cac4b73a4243dd3ff474d98dae0c7a8d9`. The job's stderr shows "Cgroup memsw limit exceeded" (page-cache reclaim while streaming 157 GB under a
4 GB limit); the job completed and the hashes cover every byte. By A13.8's rule the corpus is readable with its md5
verified before 2026-12-13 23:59 CET; the branch is recorded once, on the Qdrant side.

## M-PG 1M builds submitted, 7 December 2026

Author authorised. Source `0b1a2c6` (pushed); stage `$ROOT/a10-20261202/mpg-build1m-0b1a2c6/` (inputs verified; config
check: mode mpg-build, test panel, batch 20, 1M W1 plan present). One node, 8 CPUs, 96 GB, 100 GB scratch, 24 h each
(projected about 12 h for C-CLI from the 1M timing run, 1.5x rule ~18 h): E1 26375533, DLI-best 26375534, IVFFlat
26375535 (lists 316; gate in its own measure), HNSW 26375536, CLI 26375537, C-CLI 26375538. Each replays the 1M W1
plan to batch 20 with the registered memory settings, evaluates the test panel there (knob: first grid point at
mean G1 recall >= 0.90, C1), stops cleanly and writes F and the snapshot. The capped evaluations use B =
318,783,488 bytes (`task43/mpg/MPG_MEMORY_BASE_B_2026-12-07.md`) and each snapshot's F; they need a separate authorisation.

## M-PG B diagnostic submitted, 7 December 2026 (author decision: B = peak anonymous memory + shared_buffers)

Author approved the B re-definition and authorised this round. Source `46e1008` (pushed; includes Codex's repair
branch `fix/mpg-eval-recovery-20261207` fast-forwarded). Stage `$ROOT/a10-20261202/mpg-bdiag-46e1008/`, input manifest
SHA-256 `af6048eb83d3caed299a267920f078d1e9ab5382638fa9f8d56bae702702fff0`; inputs verified, the staged driver records
anonymous and shared peaks separately, shell syntax checked. Six full-memory evaluations of the admitted 100K base
snapshots at the unchanged knobs (8 CPUs, 96 GB, 100 GB scratch, 4 h): E1 26375333 (20,000), DLI-best 26375334
(7,000), HNSW 26375335 (30), CLI 26375336 (10,000), C-CLI 26375337 (5,000), IVFFlat 26375338 (probes 8). Diagnostic
reruns of the admitted 26374185, 26375164, 26374328–31, whose measurements stand as recorded. B and the 18 budgets
follow from these, as a dated note, before any capped job.

**Results so far (7 December 2026).** DLI-best 26375334, HNSW 26375335, CLI 26375336, C-CLI 26375337, IVFFlat 26375338:
exit 0, archive checksums verified, consistency gate passed, registered settings (shared_buffers 256MB), 96 GiB limit.
Peak anonymous memory: DLI-best 50,348,032; HNSW 45,895,680; CLI 49,938,432; C-CLI 50,016,256; IVFFlat 49,508,352
bytes. **E1 26375333 failed** after 00:00:01 on zenon7 with no stdout/stderr returned (exit 1), the signature of
26374549 although the stage carries the launcher-identity fix; no output directory, no measurement. Author authorised
one recorded infrastructure retry: **26375428**, same sealed stage, snapshot and knob, with explicit `-o`/`-e` storage
paths (`a10-20261202/mpg-bdiag-e1-retry-logs/`) so an early failure leaves a trace. If it fails again: stop and report.
B is not computed until E1 is measured (provisional over five arms: 50,348,032 + 268,435,456 = 318,783,488 bytes,
not frozen).

## AUTHOR ACTION: six M-PG bases admitted; feasibility-guard review required

**Complete:** all six full-memory evaluations independently admitted, 1152/1152 consistent query-pass results. DLI-best retry 26375164 exited 0 after 00:02:14; its 12 archive hashes, host/container memory proof, sampling and shutdown passed. Failed launcher attempt 26374549 and cancelled original 26367090 remain disclosed. No further recovery job is needed.

**Measured B:** 246415360 bytes = 235 MiB (DLI-best sampled anonymous+shared peak). All six footprint metadata sums/checksums and evaluated snapshot hashes verified. The operational budget helper blocks because B < configured shared_buffers (256 MiB). No padding or bypass applied. Arithmetic proposals from the unchanged formula are documented in task43/mpg/MPG_MEMORY_BASE_REVIEW_2026-12-07.md; all complete caps exceed 256 MiB, minimum 293 MiB, but they are NOT approved caps. They describe the existing 100K validation snapshots, not a 1M result.

**Author decision:** approve the proposed guard correction (check each complete cap against configured shared_buffers, retaining measured B and the formula), or request a bounded accounting diagnostic. Startup/client headroom and 10-Hz sampling limitations are explicit. M-PG freeze and submission authorization still precede capped evaluations; no capped job submitted. The first read-only budget-tool invocation failed on isolated Python imports before data reads; corrected entrypoint and rerun preserved the same inputs and arithmetic. See the report and derived JSONs for source revisions and hashes.

Work remains isolated on fix/mpg-eval-recovery-20261207; Claude's active research checkout is unchanged. Raw results remain on MetaCentrum. Peer cross-check remains required before releasing memory-performance conclusions.


## DLI-best infrastructure retry 26375164 — final B still pending

26374549 failed after one second before measurement. Its missing output prevents a conclusive historical shell trace; a path-string stage-guard defect was independently reproduced in the pinned container using two bind aliases. See task43/mpg/MPG_DLI_BEST_LAUNCHER_FAILURE_26374549.md. No accepted evaluation is invalidated.

Recorded infrastructure retry 26375164 submitted from pushed 2a171e8b103e510180e5261785addc209aeaa3cd, stage `$ROOT/a10-20261202/mpg-dli-alias-retry-2a171e8/`, input-manifest SHA-256 `1108efebc540f3891db490a14b9dad5d934b19ae7d33922a340f707b214b8d57`. All 13 input hashes passed. Same DLI-best snapshot, knob 7000 and 8 CPUs/96 GB/100 GB scratch/4 h. Launcher compares directory identity, reports its failing line, and PBS stdout/stderr have explicit storage destinations. No measurement policy or native binary changed. Outcome pending. Another failure stops this recovery for author review; no silent further rerun.

Budget preparation is implemented and tested but not run without all six admitted evaluations: exact snapshot hash matching, checksum-verified F metadata and its file-size sum, registered settings, B=max sampled anonymous+shared memory, and exact ceil-MiB(B+fF). It preserves the feasibility stop if B/caps cannot accommodate fixed allocations; it never invents or pads B. No memory caps frozen or capped jobs submitted. Claude's research checkout remains untouched; work continues on the isolated repair branch.


## Five M-PG evaluations admitted; DLI-best replacement 26374549 pending

**Completed and independently admitted:** E1 26374185 (1m18s), HNSW 26374328 (47s), CLI 26374329 (1m14s), C-CLI 26374330 (1m19s), IVFFlat 26374331 (1m26s), all exit 0. Each archive passed 12 file hashes, verified host/container memory accounting at 103079215104 bytes, nonzero sampling, clean shutdown and all three 64-query passes with zero inconsistent results: 960/960 total. This is engineering admission, not a released memory-performance comparison.

**Author-approved cancellation/replacement:** original DLI-best 26367090 was rechecked as Q, then cancelled because its known-bad script would repeat the missing-cgroup failure. It is superseded, not reported as a measured failure. Replacement 26374549 uses the same snapshot and knob 7000, 8 CPUs/96 GB/100 GB scratch/4 h, from `$ROOT/a10-20261202/mpg-eval-dli-best-replacement-b52f515/`; all 13 input hashes passed, input-manifest SHA-256 `13a1f1fffbb7460c4711ca2fc6e7ef1c766e3ed39b09959b19364f05d2b3f623`, source b52f515ff0e427eaa9cdf9f22f797795b558f38b. Outcome pending. No other original job or Qdrant artifact changed.

Combined small receipt: MPG_FULL_MEMORY_ADMISSIONS_PARTIAL_2026-12-07.json, SHA-256 `68ba3fd44c0d376dfab96b49cea1231379b7951813f1dd1369587034286cc432`. Raw runs and counters stay on MetaCentrum. B and the 18 memory caps are not final until all six evaluations pass and the existing verification/freeze requirements are met. No capped job submitted. The isolated repair branch remains the handoff; Claude's active research checkout is unchanged at 88d5e58.


## M-PG repair validated; five failed evaluations resubmitted

**E1 canary 26374185 PASS:** exit 0, 00:01:18. Independent admission checked 12/12 archive files, the host/container accounting proof, 96-GiB limit, nonzero memory samples, server shutdown and all 192 query-pass results (zero inconsistent). Receipt: MPG_EVAL_ADMISSION_26374185.json; SHA256SUMS SHA-256 `fc912696f6847ec058476450f69219c0119eb8cc87ffd98e54d8eb13fd48fa37`. This is engineering admission, not released memory-performance evidence.

**Remaining recorded reruns submitted after that admission:** HNSW 26374328 (rerun of 26367091, knob 30), CLI 26374329 (26367092, 10000), C-CLI 26374330 (26367093, 5000), IVFFlat 26374331 (26367094, 8). Same pushed repair source b52f515 and sealed stage `$ROOT/a10-20261202/mpg-eval-recovery-b52f515/`; all 13 input hashes checked for each submission. Resources unchanged: 8 CPUs, 96 GB, 100 GB scratch, 4 h each. Their outcomes are pending. Full mapping and stage hash: MPG_EVAL_RECOVERY_JOBS_2026-12-07.json.

**Coordination:** repair branch `fix/mpg-eval-recovery-20261207` is pushed separately; Claude's active research checkout remains at 88d5e58 and is not modified. Do not duplicate these reruns. Original DLI-best 26367090 was queued and is left untouched; no DLI-best replacement submitted. Existing timing and Qdrant jobs/stages are untouched. Once all required full-memory evaluations pass, B/caps still need their existing verification/freeze process. No new capped jobs or performance claims in this recovery.


## M-PG recovery: E1 canary 26374185 submitted — other failed arms held

Codex reconciled Claude's clean checkout and GitHub at 88d5e58, then isolated this repair on `fix/mpg-eval-recovery-20261207`. The active research branch, watcher and existing jobs remain untouched. Five archives (26367089/91/92/93/94) passed checksums; every failure was the same in-container missing-memory-cgroup exception after server startup, before measurement. Details: task43/mpg/MPG_EVAL_RECOVERY_2026-12-07.md.

Corrected E1 rerun 26374185 submitted from pushed b52f515ff0e427eaa9cdf9f22f797795b558f38b; stage `$ROOT/a10-20261202/mpg-eval-recovery-b52f515/`, input-manifest SHA-256 `8d7129140166c7868652a4f1ec7fc621d7bb5e153e7886dcb5f9c90362cebfcf`. Thirteen stage hashes passed. Same E1 snapshot/knob 20000; 8 CPUs, 96 GB, 100 GB scratch, 4 h. This is a documented rerun of 26367089, not a changed treatment. Outcome pending. Host cgroup resolution/read-only bind is checked by identity and exact memory/swap limits before startup. Native binaries remain unchanged.

129 Task 4.3 tests passed, 9 skipped; real-image synthetic binding fixture passed. The other four failed arms await the E1 canary's binding, sampling, archive and three-pass query-consistency gates. DLI-best 26367090 remains queued and is not duplicated. No B value, memory caps or results released; no author action needed for the authorized recovery.









## M-PG full-memory evaluations resubmitted, 7 December 2026

26365956–60 failed at start-up (no measurement): the evaluation job did not bind the research storage at `/research`;
fixed in `df99d30` / `7b8c617` (pushed). Author authorised the resubmission. Stage `$ROOT/a10-20261202/mpg-eval-7b8c617/`
(inputs verified, the staged job binds `/research`, shell syntax checked). Jobs (8 CPUs, 96 GB, 4 h): E1 26367089
(knob 20,000; rerun of 26365956), DLI-best 26367090 (7,000; rerun of 26365957), HNSW 26367091 (30; rerun of
26365958), CLI 26367092 (10,000; rerun of 26365959), C-CLI 26367093 (5,000; rerun of 26365960), IVFFlat 26367094
(probes 8, recall 0.9526 at batch 20 of rebuild 26365951; first evaluation). B is read from these six.

## M-PG base results, IVFFlat rerun and full-memory evaluations, 7 December 2026

Base builds 26364623–28: E1, DLI-best, HNSW, CLI, C-CLI passed (F and snapshots in
`task43/TASK43_MEMORY_DISTRIBUTED_CLI_ENGINEERING.md`); IVFFlat 26364625 stopped on the exhaustive G1 gate (cause: the
operator class ranks by the negative inner product of normalised float16 vectors). Author decision: IVFFlat gated in
its own measure. **Rerun:** 26365951 (IVFFlat, rerun of 26364625), stage `$ROOT/a10-20261202/mpg-1a143cb/` (source
`1a143cb`, pushed; inputs verified). **Knobs** (batch 20, validation, C1 integer rule): E1 20,000 (0.9073), DLI-best
7,000 (0.9036), HNSW 30 (0.9380, first grid point), CLI 10,000 (0.9271), C-CLI 5,000 (0.9234). **Full-memory
evaluations** (authorised; 8 CPUs, 96 GB, 4 h; `task43_mpg_eval.pbs` from `mpg-1a143cb`): E1 26365956, DLI-best
26365957, HNSW 26365958, CLI 26365959, C-CLI 26365960. IVFFlat's evaluation follows its rebuild. B is read from these.

## M-PG base builds submitted, 7 December 2026 (100K smoke plan, validation, full memory)

Author authorised. Source `5b8dd22` (pushed); stage `$ROOT/a10-20261202/mpg-5b8dd22/` (`source.tar` SHA-256
`b3ecb94a…`; runtime 26336463, trainer, image and admissions hard-linked; all inputs verified; the twelve D-PG/M-PG
scripts equal their copies in the archive; config check on the frontend: mode mpg-base, set val, batch 20, plan
exists). One node, 8 CPUs, 96 GB, 4 h each: E1 26364623, DLI-best 26364624, IVFFlat 26364625, HNSW 26364626,
CLI 26364627, C-CLI 26364628 (`task43_dpg.pbs MODE=mpg-base S=1`). Next: each arm's knob from its build rows, then
the six full-memory evaluations (`task43_mpg_eval.pbs`, authorised), from which B is read.

## F-PG 1M timing submitted, 7 December 2026 (validation only; before the freeze)

Author authorised. Source `72b1224` (pushed); stage `$ROOT/a10-20261202/fpg-timing1m-72b1224/` (`source.tar`
SHA-256 `2bc0989d…`; runtime 26336463, trainer, image and admissions hard-linked; all inputs verified; config check on
the frontend: `timing_1m` true, window 0–20, plan path exists). Jobs (8 CPUs, 96 GB, 24 h): E1 26364573, DLI-best
26364574, HNSW 26364575, IVFFlat 26364576, CLI 26364577, C-CLI 26364578 — W1 1M plan, the 64 validation queries of
the unfiltered `val` set as s = 1 at every batch, primary execution rules. **Not primary data:** the job script is
`task43_filter_primary.pbs`, so the output directories are named `fpg-primary-W1-<arm>-val-b0-20-<job>`; `val` in the
name and `timing_1m` in `config.json` identify them as the timing run. Purpose: per-batch maintenance at 1M and time
per scored vector, to size the primary's 24 h windows before the freeze.

## F-PG rehearsal complete; D-PG two-node gate PASSED — 7 December 2026

**D-PG gate 26348226: PASS** (rc 0, 37 min; alfrid4 EPYC 9554 + turin21 EPYC 7543; SHA256SUMS verified; both
servers stopped before hashing; secret removed). Every arm passed every gate: DLI-best, CLI and C-CLI each 192 merged
and 384 per-shard exhaustive known answers, 42 membership checks and 3,456 accounted requests; HNSW 2,112 accounted
requests (coverage measured, not gated). The 20 December D-PG gate is met.

**F-PG rehearsal:** 46 jobs complete, all checksums verified; every exhaustive arm passed coverage on every independent
set. E1, DLI-best, CLI and C-CLI bracket 0.90 everywhere on the independent sets; HNSW never brackets and IVFFlat does
not at small s, because the fixed cap with iterative scans fills L whatever the knob. Author amendment required before
any test row. Correlated reruns 26364099–101 submitted (authorised). Details and the 1M cost projection:
[verdict](task43/fpg/FPG_REHEARSAL_VERDICT_2026-12-07.md).

## F-PG CLI rehearsal, correlated reruns and M-PG cgroup probe submitted, 6 December 2026

**Source** `de3117d` (pushed). Stage `$ROOT/a10-20261202/fpg-rehearsal-de3117d/` (`source.tar` SHA-256 `c2f669c5…`;
runtime, trainer, image and admissions hard-linked from `fpg-rehearsal-f5fee10`), all inputs verified. Author
authorised.

- **CLI / C-CLI rehearsal (10 jobs, 8 CPUs, 96 GB, 24 h):** CLI 26348570–73 (W1: val_ind_1+0.3, val_ind_0.1+0.03,
  val_ind_0.01+0.003, val_cor_0.1+0.01), 26348574 (W2, all sets); C-CLI 26348575–79 in the same order. Proposed
  grid = the DLI candidate grid; coverage gated on the independent sets.
- **Reruns under the correlated-gate amendment:** 26348580 (W1 E1 val_cor_0.1, rerun of 26347808), 26348581
  (W1 DLI-best val_cor_0.1, rerun of 26347816). Further correlated stops from the f5fee10 jobs, if any, are rerun the
  same way and recorded here.
- **M-PG cgroup probe:** 26348582, stage `$ROOT/a10-20261202/mpg-cgroup-probe-de3117d/`, 1 CPU, 2 GB, 15 min.

## D-PG two-node gate 26348226 submitted, 6 December 2026

**Source** `c2cc66e` (pushed); stage `$ROOT/a10-20261202/dpg-gate-c2cc66e/`: `source.tar` = `git archive c2cc66e
native tests` (SHA-256 `bbed33ec…`), the ten top-level D-PG scripts (checked on the frontend to equal their copies in
the archive), and the sealed runtime 26336463, trainer and image hard-linked from the rehearsal stage. Input manifest
SHA-256 `f1202f3e…`; all inputs verified. Frontend dry checks: plan and corpus paths exist, launcher imports under the
host Python 3.13, shell syntax.

**Proposed job:** `qsub -l select=2:ncpus=8:mem=96gb:scratch_ssd=100gb:cpu_vendor=amd -l place=scatter -v
IN=..,OUT_ROOT=$ROOT/a10-20261202,LMI_ROOT=$ROOT,S=2,ARMS=dli_best+hnsw+cli+ccli,MODE=gate task43_dpg.pbs`:
100K W1 validation plan, all 21 batches, 64 validation queries at snapshots 0, 10 and 20; every D-PG gate. The
walltime is set from the local two-shard timing. The deadline for this gate to pass is 20 December 2026.

**Submitted (author authorised, 6 December 2026):** 26348226.pbs-m1.metacentrum.cz, walltime 6 h. Local two-shard
timing at full length (all 21 batches, 4 queries at snapshots 0/10/20, full grids): DLI-best 48 s, HNSW 237 s, CLI
167 s, C-CLI 125 s, every gate passed. Scaled to 64 queries, that is about 52 min; with the 1.5× rule and 2× for
cluster and network, about 2.6 h, so 6 h is requested.

## F-PG 100K rehearsal submitted, 6 December 2026 (validation panels only)

**Source** `f5fee10f11092d902d31db61553d726bb19a2a25` (pushed); stage `$ROOT/a10-20261202/fpg-rehearsal-f5fee10/`
(runtime, binaries, trainer, image and admissions hard-linked from the timing-rerun stage `fpg-timing-rerun-26336570-1d27341`;
`source.tar` = `git archive f5fee10 native tests`, SHA-256 `63ed1120…`; `inputs.sha256` verified on the frontend).
Approved F-PG amendment and grids; IVFFlat lists 100. Each job has 8 CPUs, 96 GB and a 24 h walltime, and replays its workload's full 100K stream.

**Split:** one validation set per job. The planned 17 multi-set jobs were not submitted, because `qsub -v` and singularity
`--env` both split values on commas, so a comma-separated `SETS` would have lost every set after the first. The author
chose single-set jobs (no code change); the measurements are unaffected. Fixed after submission (later commit): `SETS` is now
"+"-separated, and a comma is rejected by both the job script and the config script (not used by the running jobs).

**Jobs (40):** W1 e1 26347802–09, dli_best 26347810–17, hnsw 26347818–25, ivfflat 26347826–33, each over the sets
val_ind_1, 0.3, 0.1, 0.03, 0.01, 0.003, val_cor_0.1, val_cor_0.01 in that order; W2 hnsw 26347834–38 (val_ind_1, 0.3,
0.1, 0.03, 0.01); W2 e1 26347839, dli_best 26347840, ivfflat 26347842 (all W2 sets). Outputs:
`$ROOT/a10-20261202/fpg-rehearsal-<WL>-<ARM>[-<set>]-<jobid>/`.
## F-PG timing rerun 26339769 submitted (rerun of 26336570) under the 6 December amendment

**Submitted:** 26339769, source `1d27341fc838812930f37629b8330548a387b494` (pushed; PostgreSQL G1, HNSW
relaxed_order, coverage-gate scope), stage `$ROOT/a10-20261202/fpg-timing-rerun-26336570-1d27341/` (runtime, trainer,
container and admissions hard-linked from the e0a8896 stage; `source.tar` = `git archive <commit> native tests`), input
manifest SHA-256 `0e5fb4e231bf157f1f9174d07305ff7fa17db11c4cbc44f0e46953818c4e198a`; 8 CPUs, 96 GB, 4 h. Projection
segment only (two batches, one validation query per set). The same driver completed locally in 93 s on the pinned
plans (all four arms; recall 1.0 at every highest knob; coverage 26/26).

## HNSW validation-wide diagnostic 26337577 submitted (rerun of 26336993) — no policy decision yet

**Complete (read 6 December 2026):** 34,944 of 34,944 rows; job SHA256SUMS verified. Coverage failures over all 17,472 validation queries: strict_order 3,514 (20.1%), relaxed_order 394 (2.3%); W1 val_cor_0.1 keeps 262 relaxed failures (cap-stopped; HNSW under a correlated filter). PostgreSQL gold differs from the shared G1 on 440 queries (2.5%). Per-set table: [rehearsal note](HNSW_DIAGNOSTIC_REHEARSAL_2026-12-06.md#cluster-diagnostic-26337577-evidence-of-record). The decisions below were taken by the author on 6 December 2026 (amendment in the preregistration draft).

**Failed:** 26336993 exited 1 in its build step after one minute: `hnsw_diagnostic_build.sh` ran `hnsw_stop_overlay.py`
as a script (`ModuleNotFoundError: No module named 'native'`). No graph was built and no row read.

**Rehearsed locally before resubmission** (disposable PostgreSQL 18.6 with the staged extensions, pinned 100K smoke
plans, validation panels only): two further defects fixed (scan notices lost because the handler was removed before
`hnswendscan`; the build step) and one finding recorded (PostgreSQL's exact top 30 differs from the shared,
Qdrant-representation G1 on 47 of 2,496 validation queries in snapshots 0–2; the diagnostic now records
`exact_agrees_shared_g1` instead of stopping). Evidence: [rehearsal note](HNSW_DIAGNOSTIC_REHEARSAL_2026-12-06.md).

**Submitted:** 26337577, source `97102fa0b2d8d360570b7c83e4c7d132f5fb6e85` (pushed), stage
`$ROOT/a10-20261202/hnsw-validation-wide-97102fa/` (unchanged inputs hard-linked from the a766dea stage;
`cli-source.tar` = `git archive <commit> native tests`), input manifest SHA-256 `5f58675e338f0f1904bff21d6149ee9542bff9bf3873b85dc1e3c735253b3590`; 8 CPUs, 96 GB,
walltime 10 h (projected 2.5–3 h). Same scope as 26336993 (34,944 observations). Recorded as its rerun.

**Pending author decisions** (pre-data, validation only): PostgreSQL gold (own exact search vs the shared G1), HNSW
order (relaxed_order recommended), and the HNSW coverage gate (against exact search, as Qdrant's HNSW known answer).

## HNSW validation-wide diagnostic 26336993 submitted — no policy decision yet

**Submitted:** one 8-CPU/96-GB/40-GB-scratch/4-hour diagnostic, source a766dea4a52c09add9308bfd266fb08c24c3d3e7 (pushed), stage `$ROOT/a10-20261202/hnsw-validation-wide-a766dea/`. All 14 stage hashes passed; input-manifest SHA-256 `be859445313f748a574fea5a4d3d7136e9ccabf7ed1b8a7c4ca1fc1be783dd28`. Includes an isolated cluster build with diagnostic-only stop counters and a required native fixture. Outcome pending. Production runtime, failed archives and Qdrant artifacts are untouched.

**Scope:** 21 snapshots × 64 queries × (8 W1 sets + 5 W2 sets) × 2 scan orders = 34,944 observations. Both orders share each snapshot's graph; cap, high-work knob and scan limits are unchanged. W2 0.003 stays excluded. No test rows. 26336710 is retained as a failed diagnostic (prefix-shape bug), not an ordering result. Local focused HNSW checks: 12 passed, 2 skipped; pinned-source instrumentation and shape regression passed, PBS/build shell syntax passed. No rehearsal/primary submitted. After complete evidence, propose a dated amendment for author approval; do not choose from one query or partial output.


## F-PG held — validation-wide HNSW diagnostic preparation

26336710 failed before graph construction due to the full-corpus/100K-payload shape mismatch; seven archive hashes passed. Fixed and regression-tested. No ordering conclusion is available from it. Author now requests all validation sets before any policy decision. The expanded diagnostic covers 21 snapshots, 64 queries/set, W1 eight sets and W2 five sets, both modes on the same graph. Stop counters are built only into a separate diagnostic runtime. See task43/fpg/FPG_HNSW_VALIDATION_DIAGNOSTIC.md. No rehearsal or primary submitted; approved settings and coverage gate remain unchanged.


## HNSW ordering diagnostic 26336710 submitted — F-PG still stopped

Author authorized the strict/relaxed diagnostic after the coverage stop. Submitted one 8-CPU/96-GB/20-GB-scratch/15-minute job from `$ROOT/a10-20261202/hnsw-order-diagnostic-7df2195/`, pushed source 7df2195d006b7258eafca327ed4bde29f5519cf9. Eight input hashes passed; input-manifest SHA-256 `38ce954f47c794134080214cc7ed12ad56d71556b0e5d3db129abb5e6dc29226`. This is a separate diagnostic, not a retry or primary. Outcome pending.

Both scan modes use the same newly built serial HNSW graph and the identical W1 batch-0 validation query, cap and scan limits. Historical graph byte identity is not claimed. Full raw plans/candidates remain on MetaCentrum; only a small derived result returns. Exact SQL gold, shared G1 membership and rerank counts are checked. Local diagnostic tests: 3 passed; PBS shell syntax passed. The approved F-PG strict_order policy and failed coverage result remain unchanged; no rehearsal or primary submitted.


## ACTION: F-PG stopped on HNSW coverage — author decision needed

**Failed:** timing rerun 26336570, exit 1 after 00:01:36. Runtime startup succeeded. W1 batch 0 val_cor_0.01, query 0: HNSW strict_order at ef_search=1000 returned 9,939 of cap 10,000 and omitted oracle IDs 5238, 8178, 9686. Named control_idx scan confirmed. All 14 archive hashes passed; shutdown preceded hashing. No timing projection, rehearsal or primary acceptance; no retry submitted. See task43/fpg/FPG_TIMING_FAILURE_26336570.md and its derived JSON (SHA-256 ae64fbc5915d41f2b96a078c10f0ce81d72e49772a7aa6917b5dece7eb1d3364).

**Decision needed:** preserve the stop, or authorize a diagnostic/policy amendment. strict_order can suppress later-discovered closer candidates, but the log cannot isolate the cause of these three omissions. Cap already equals the live population. No setting, threshold or gate changed. Runtime build/smoke remain passed, including CLI/C-CLI. The 15 December F-PG primary target now depends on this decision; no complete measured runtime projection exists. M-PG/D-PG preparation remains independent under existing gates. No PostgreSQL job remains running from this milestone.


## Timing rerun 26336570 submitted — validation only

**Submitted:** 26336570, 8 CPUs / 96 GB / 100 GB scratch / 4 h, from sealed stage `$ROOT/a10-20261202/fpg-timing-rerun-26327337-e0a8896/`. Source e0a8896a02cfa5522b733b054ebf986d894e922a is pushed. All 11 input hashes passed; input-manifest SHA-256 `f59288539e624ffb6c2e157bfb5c06d598f42a39b7f3e7a719c289aa532c365f`. This is the documented timing rerun of 26327337 (failed before PostgreSQL startup because a WSL runtime required an incompatible host glibc). The new run uses admitted batch runtime 26336463 inside the pinned R3 container and smoke admission 26336500. No WSL PostgreSQL binaries are used.

**Scope:** the unchanged two-batch, one-validation-query-per-set timing design; four filtering arms, no test rows and no primary inference. CLI and C-CLI have passed native publication smoke and remain included in memory/distributed preparation. Their stream integration is still required before expanded experiments. Outcome pending; no author action needed. Next: verify timing gates and measured cost, finish independent rehearsal admission, then the 100K validation rehearsal and author F-PG freeze package. No primary submission before freeze.


## Native batch smoke PASS — timing rerun preparation

**Completed:** smoke 26336500 exited 0 after 53 seconds. All output checksums passed; four-arm 2K exact SQL/counter gates, CLI generation-2 DEDRIFT, C-CLI generation-3 publication, 96 streamed requests and 48 coverage gates passed; server shutdown is recorded before checksums. Small admission receipt SHA-256 `62b7da97bddf9ca438365606b9c0d847cd0b43e4995929deeb3bba5c2a1d16fd`, stored as `FPG_CLUSTER_SMOKE_26336500.json`. This admits the complete batch-built runtime, not an earlier WSL or manual artifact set.

**Next authorised stage:** the timing rerun of 26327337 with identical timing workload and corrected, now smoke-admitted cluster runtime/trainer. No primary data or performance verdict is claimed. Full 100K rehearsal and validation grids follow measured rates; primary windows need author freeze and <=20 h projections. No author action required now.


## Cluster build PASS — smoke 26336500 queued

**Completed:** batch build 26336463 exited 0 after 1m03s. All output hashes and the 75-file binary receipt passed admission; PostgreSQL 18.6/glibc 2.43 confirmed, native GLIBC symbols recorded. Combined vector.so matches the manual runtime byte for byte. Full batch artifact set and receipt are in `task43/fpg/FPG_CLUSTER_RUNTIME_26336463.md` and the small tracked JSON; raw runtime/logs remain on MetaCentrum, read-only.

**Queued:** smoke 26336500, 8 CPUs/96 GB/20 GB scratch/15 min. It uses the batch-built runtime and pinned trainer, tests all native components including CLI/C-CLI and streamed E2E, and stops its server before checksums. Seven stage hashes passed. No primary data or timing rerun submitted yet.

**Next:** smoke gate admission, then timing rerun of 26327337 from the same runtime; measured projection and full 100K rehearsal. Standing authorisation covers these stages. F-PG primary freeze remains with the author. The dated target plan below remains applicable; no new walltime estimate is invented. M-PG/D-PG preparation includes CLI/C-CLI and may continue during jobs without delaying F-PG.


## Runtime gate passed interactively — batch build 26336463 submitted

**Completed:** interactive session 26336124 (1 of 3 authorised), exit 0, 12m44s. PostgreSQL 18.6, combined counters/DLI-best/CLI/C-CLI loaded. Four-arm 2K exact SQL, CLI/C-CLI publication, streamed 96-request/48-coverage gate and header relocation passed. Server stopped, checksums verified and archived evidence read-only. See `task43/fpg/FPG_INTERACTIVE_RUNTIME_26336124.md` for fixes, binary hashes and limits. Old header-path failure is resolved through pg_config/PGXS; intermediate linker/source-bundle/copy diagnostics are disclosed.

**Submitted:** batch build 26336463 from sealed/pushed fb0db9a; its outcome is pending. This is the newly manually validated build stage, with two batch retries authorised by the latest instruction. No production experiment uses the manual debugging archive. Smoke and timing will use the verified batch-built runtime.

**No author action now:** next smoke → timing rerun → measured projection → full 100K validation rehearsal → grid selection → ask once for freeze F-PG. Primary windows need projected <=20 h with a 4 h margin, no extensions; at most 12 PostgreSQL jobs. CLI/C-CLI stay included in runtime and experiment preparation. M-PG/D-PG preparation may continue without delaying F-PG; A13 remains deferred.

### Dated execution targets following the 6 December evening review

These are engineering target intervals, **not measured job walltime projections**. Exact primary requests are withheld until timing/rehearsal data exist.

| Stage | Expected start / end | Gate / deadline |
| --- | --- | --- |
| Runtime manual + sealed build + smoke | 6–9 December | Manual pass achieved; batch/smoke still pending; report any unresolved blocker by 9 December evening |
| F-PG timing and 100K validation rehearsal | After verified runtime, target 7–11 December | All gold/counter/coverage/plan/k_eff checks; revise date immediately if measured cost prevents it |
| F-PG grid selection and author freeze | Target 11–14 December, after rehearsal | No test-panel tuning; freeze package includes measured job plan |
| F-PG primary windows | Target start approximately 15 December | Each measured projection <=20 h, split instead of extend; finish by approximately 5 January |
| M-PG base/cache proof, builds, freeze and caps | Preparation during F-PG jobs, target 12–early January | Measured B/F/caps and independent checking; request author freeze before capped evaluations |
| D-PG two-node feasibility | Target 18–20 December | Must pass by 20 December, otherwise not completed and no primary |
| D-PG primaries if admitted | After gate/freeze, finish by approximately 5 January | Same per-node limits, measured projections and independent check |
| Analysis and author-independent agreement | Before approximately 10 January | No results release before independent agreement |


## Latest authorised build — Perl-path corrected 26334147

**Queued:** `26334147.pbs-m1.metacentrum.cz`, 8 CPUs / 96 GB / 40 GB scratch / 1 h. The author approved one further build after the Perl-module failure; this exception is for one attempt and does not reset retries. Stage `$ROOT/a10-20261202/fpg-cluster-build-author-perl-1f70a0d/`; source `1f70a0d886498bedea032315d1d43cc3f7099c34` is pushed; input-manifest SHA-256 `601ed0c822d13c2b0fe4522b370660c1f7a6bd2e89b8213e994c6e4568c9b96d`. All ten checksums passed before submission from that stage. Private Perl core and XS imports passed in the pinned container and now run before configure in the build recipe.

**Next:** validate completed runtime hashes/GLIBC requirements, then smoke and timing. Any new failure of this one-off attempt stops again for the author. No primary rows, new smoke or timing retry yet. Parallel memory/distributed engineering includes CLI/C-CLI, with its native runtime integration still open; see the engineering note. Existing Qdrant jobs remain untouched.


## Latest checkpoint — memory/distribution engineering started, CLI/C-CLI included

**Author action needed for the shared build:** additional attempt 26333986 failed after successful configure/Bison generation: relocated Perl cannot find File::Compare and FindBin. The one-job exception is exhausted; build stage stopped, no additional runtime job submitted. The runtime cannot yet admit smoke/timing or the new CLI arms.

**Independent work progressed as requested:** M-PG cgroup v1/v2 observations and cap rejection, heap/index/CLI-selector size inventory, and distributed CLI/C-CLI per-request native score parsing with coordinator fan-out accounting. Nineteen memory/accounting tests and fifteen node/bootstrap tests passed (34 total). Scratch discovery now handles the observed PBS server suffix and rejects ambiguous allocations. No native memory/distributed measurements or jobs were run. The author-requested CLI/C-CLI draft scope is recorded in `task43/PREREGISTRATION_TASK43_DRAFT.md`; see `task43/TASK43_MEMORY_DISTRIBUTED_CLI_ENGINEERING.md` for implemented code and remaining gates.

**Next:** complete base-memory/cache proof and native CLI shard maintenance fixtures once a suitable runtime exists; keep the two-node deadline at 20 December and primary data behind each author freeze. Current runtime source overlay lacks the CLI AM, so a separate verified integration milestone is required. A10.3 remains closed; A13 remains deferred. No unrelated or Qdrant job was touched.


## Author-authorised additional build — 26333986

**Queued:** `26333986.pbs-m1.metacentrum.cz`, 8 CPUs / 96 GB / 40 GB scratch / 1 h. The author explicitly authorised **one additional build** after the exhausted two-retry stage; this does not reset the retry allowance. If this attempt fails, stop and report rather than submitting again.

Pushed fix `b9da471f24974c9bb96e89010fa5051eaec0368d`; stage `$ROOT/a10-20261202/fpg-cluster-build-author-extra-b9da471/`; input-manifest SHA-256 `2ca6dceece925f1683832115fcd783dac182296890398ea452bb1f8151cac53b`. All ten input checksums passed before submission from that stage. The correction pins private Bison support-data and M4 paths; its tiny in-container diagnostic passed. Full PostgreSQL build outcome remains pending.

Prior failures and stop-rule evidence remain preserved. Smoke/timing remain gated on a verified cluster runtime; no primary data exist and no Qdrant job was touched. No author action is needed while this one additional build queues/runs.


## STOP RULE — F-PG build retry 2 failed; author action required

**Needed:** author approval to reopen the build stage for one additional build with the diagnosed Bison data-path correction. No further build, smoke or timing submission is authorised by the exhausted retry allowance. See `task43/fpg/FPG_BUILD_STOP_26333980.md`.

**Stopped:** 26333980 exited 2 after 27 seconds. PostgreSQL configure passed; compilation failed because relocated Bison tried `/usr/share/bison/m4sugar/m4sugar.m4`. A tiny in-container grammar-generation diagnostic passed with explicit `BISON_PKGDATADIR` and `M4` paths; the recipe is corrected, but no full rebuild has run. The two build retries are exhausted. All attempts/stages/logs are retained, and no primary data exist.

**Blocked:** cluster runtime, smoke, timing rerun, measured projection and full rehearsal. Local F-PG native E2E evidence remains valid for its own environment; it does not supply a cluster runtime. No Task 4.3 PostgreSQL job from this build campaign is running. A10.3 remains closed; M-PG/D-PG/A13 remain deferred by the accepted order. The 11 December checkpoint and 15 December target are at risk until build reopening.


## Latest build attempt — final retry 26333980

**Queued:** `26333980.pbs-m1.metacentrum.cz`, build retry 2 of 2, 8 CPUs / 96 GB / 40 GB scratch / 1 h. Stage `$ROOT/a10-20261202/fpg-cluster-build-retry2-968bb87/`; input-manifest SHA-256 `cf760bd85d8d12f3802e140f2476eb0dd80ee169e886668246fe5257171be3d8`; pushed source `968bb87b7510c72ca4d8a6a1b59350e6f82deca8`. If this retry fails, stop this build stage and ask the author; do not submit another retry.

**Disclosed failures:** original build 26333966: invalid symlinked bind destination; retry 1 (26333975): missing external lbzip2. The correction uses pinned Python bz2/tarfile on identical official sources. The frontend configure-only preflight hit temporary disk quota during extraction and did not pass configure. Its task-owned temporary extraction tree was removed after preserving the failure record; authoritative sources, stages and job evidence remain. One qsub submission was then rejected on the same exhausted temporary quota before any job ID. After scoped temporary cleanup, the unchanged sealed stage was submitted successfully as 26333980. No extra build job ran for that rejected submission.

**Next:** verify completed build artifacts and GLIBC requirements; only after pass submit smoke, then the timing rerun. No primary data or smoke/timing retry has run. Follow-on launchers now use flat container destinations. Standing authorisation remains in force; no author action unless a stop rule fires.


## Latest build retry — 26333975

**Queued:** build retry 1, `26333975.pbs-m1.metacentrum.cz`, 8 CPUs / 96 GB / 40 GB scratch / 1 h. Stage `$ROOT/a10-20261202/fpg-cluster-build-retry1-b8f2a52/`, input-manifest SHA-256 `7c58c1dec3558237ddf89c861fea43bdd7965eacbe1caac35de7486f4d0b63b6`. Pushed source `b8f2a5211030b463333062f6967997239e189bdc`. No compilation result yet.

**Failed predecessor:** 26333966 exited 255 after three seconds: Singularity rejected an aliased shared-storage destination bind (`path escapes from parent`). All input hashes passed. The corrected flat destinations were tested on the frontend and in-container Python 3.12.15 launched successfully. Old stage/logs are retained. The same correction is applied to unsubmitted smoke/timing wrappers. This uses retry 1 of the two allowed build retries. Timing 26327337 is a separate failed attempt; no timing rerun has been submitted.

**Next:** validate completed cluster build and GLIBC requirements; smoke; timing rerun; measured rehearsal projection. No author action required under standing authorisation unless a stop rule fires. Primary data still require the appropriate freeze. No WSL binaries are used.


## Latest authorised job — cluster runtime build 26333966

**Queued:** `26333966.pbs-m1.metacentrum.cz`, q_2h, 8 CPUs / 96 GB / 40 GB scratch / 1 h. Stage `$ROOT/a10-20261202/fpg-cluster-build-fefa47f/` passed all ten checksums before submission; `inputs.sha256` SHA-256 `5e61ff2696209a967a8f9c7885f85431a2d52b63363b4757c847d88d5bc50778`. Source recipe `fefa47f0937dac0269f99855470de6080d6c9975` is pushed. This is the first source-build attempt, not a timing retry. Standing Task 4.3 authorisation is recorded. No primary rows are involved.

**Unblocked:** a private GCC 15.2.0 toolchain was provisioned inside the pinned R3 image without system installation; its tiny compiler/sysroot check passed after restoring private merged-/usr links. PostgreSQL and pgvector source hashes match their pins. No WSL executable/library is included. Full build and new .so hashes are pending.

**Next:** validate the build output and GLIBC requirements; seal and run the 15-minute synthetic smoke; only after smoke passes seal the timing rerun of 26327337. Both follow-on submissions are covered by standing authorisation and need no repeated permission request. Full F-PG rehearsal follows timing and measured projection. Primary windows still require the author's freeze. M-PG, D-PG and A13 remain deferred.


## Latest preparation — cluster-native F-PG runtime

**Blocked before smoke/timing sealing:** the exact R3 Ubuntu image is pinned and runs on the frontend, but contains no PostgreSQL or compiler. Fakeroot provisioning failed because the site disallows user namespaces. A source-only build recipe and 15-minute smoke script are drafted; a pinned unprivileged toolchain/sysroot and source packages are still required. No runtime was built and no new binary hashes are claimed. See `task43/fpg/FPG_CLUSTER_RUNTIME_READINESS.md`.

**Running:** no new build, smoke or timing job submitted. The manifest now explicitly marks 26327337 failed and its next timing attempt as a rerun. A10.3 remains closed. The new smoke and timing stages are not ready for author approval until the cluster build provides real hashes. No push has been made.


## Latest gate — F-PG timing 26327337 FAILED before PostgreSQL startup

**Blocked:** the timing job exited 1 after two seconds because the WSL-packaged PostgreSQL runtime requires GLIBC_2.43, unavailable on the compute node. All stage and native binary checksums passed; no database, filtered query or training ran, so no projection is available. See `task43/fpg/FPG_TIMING_FAILURE_26327337.md`. The failure archive and original stage are preserved.

**Prepared:** a matching Ubuntu-container launcher correction, following the accepted R3 pattern. Shell syntax passed; cluster runtime/trainer preflight and a newly pinned stage are still required before a retry. **Author action after preparation:** authorise the corrected push and one retry. No automatic retry was submitted. No PostgreSQL study job remains running from this submission. M-PG, D-PG and A13 stay deferred; the 11 December driver checkpoint is still in force.


## Latest submission — F-PG timing job 26327337

**Queued:** `26327337.pbs-m1.metacentrum.cz` (`pg-fpg-timing`, q_4h), one authorised timing job, 8 CPUs / 96 GB / 100 GB scratch / 4 h. Stage `$ROOT/a10-20261202/pg-fpg-timing-60c6545/` passed every input checksum immediately before submission; the job was submitted from that directory. Stage source `60c6545441c53f201b38157f89ad7b48c33f4a2f` is included in verified GitHub branch head `486e27bfeeb4f22444da1ce95319a7aff4ca8cce`. Input-manifest SHA-256: `46d95d271499136547eba8c5d70d565472be74bf0d6889d2ba0324d516c82894`.

Purpose: both shared 100K validation plans, batches 0–1, first validation query per registered selectivity, four arms, two explicit timing knobs. **Outcome pending**; no complete rehearsal or primary verdict is claimed. No other job was submitted. Next: verify the output archive and gates, measure per-arm/batch rates and prepare the complete rehearsal projection for author review. The complete rehearsal still needs separate submission authorisation. No author action is needed while this timing job queues/runs.


## Current checkpoint — 7 December 2026: native F-PG path passed locally

**Running:** no new PostgreSQL job submitted. **A10.3 closed** with accepted agreement. **F-PG:** the small native validation fixture passed both W1/W2, three batches, four arms, two selectivities, W2 deletes and trained temporal publication. All 96 requests passed eligibility/accounting; 48 high-work coverage checks passed. Attempt 1 failed on unsupported fixture HNSW ef_search=2048; the corrected attempt used 1000 in a new database. Both attempts remain recorded in `task43/fpg/FPG_NATIVE_E2E_2026-12-07.md`. The original runtime is unchanged and the temporary cluster is removed.

**Author action:** review and authorise pushing source `60c6545` plus the new evidence commits, then one short 100K timing job (8 CPUs, 96 GB, 100 GB scratch, 4 h). Stage `$ROOT/a10-20261202/pg-fpg-timing-60c6545/` is checksummed, read-only and unsubmitted; it cannot be submitted until its source revision is pushed. This is projection-only, not the complete 100K rehearsal. No primary submission is ready.

**Still pending:** independent full archive validation, full ANN plan retention and measured 100K whole-panel runtime/coverage. The complete rehearsal requires a separate authorisation; primary windows require the F-PG freeze and passing rehearsal. M-PG, D-PG and A13 remain deferred under the accepted order and deadlines.


## Current checkpoint — 7 December 2026: F-PG driver integration

**Running:** no new PostgreSQL job submitted in this checkpoint. **A10.3 CLOSED:** the author accepted the independent agreement from job 26326767, 19/19 admissions and 552 numeric checks with maximum relative difference 3.15e-14. See `independent_checks/A10_3_INDEPENDENT_READINESS_2026-12-06.md`; the schema-only comparator correction remains disclosed. No further A10.3 work is pending.

**F-PG active:** the accepted 6K trained-publication/restart gate is complete. A validation-only shared-plan driver now joins four-arm replay, temporal maintenance, filtered cohort verification, exact PostgreSQL oracle, named scan audits, warm-up, separate index/rerank counters and a fail-closed high-work candidate-coverage check. This new integration has not yet run against the shared 100K plans and is not a ready rehearsal stage. Offline tests are recorded in the driver progress note. No primary rows have been read.

**Blocked before staging:** exercise the integrated driver on a disposable native fixture, then verify repeated maintenance and W2 deletes on checked inputs, independent archive validation, complete trace/plan evidence and the measured runtime projection. The driver is due for an explicit working/not-working report on 11 December. The 4–6 engineering-day estimate remains a planning estimate; no runtime is claimed. Timing segment and 100K rehearsal each need author submission approval. New local commits await push approval.

**Deferred:** M-PG follows the F-PG driver; D-PG follows M-PG and must pass its two-node gate by 20 December or be reported not completed. A13 independent analysis is not started: it waits for both the working F-PG driver and the author's 13 December scale decision. Results freeze remains approximately 10 January 2027.


## Current checkpoint — 6 December 2026: F-PG combined local gate

**F-PG:** The author-approved iterative-scan amendment is committed before any 100K filtered rows were read. One disposable PostgreSQL 18.6/pgvector 0.8.7 combined build from pinned DLI-best and Task 4.3 counter commits passed the native filtered-request test and a four-arm 2K post-filter exact-top-30 fixture. Named EXPLAIN plans and raw-candidate counts for HNSW off/strict, IVFFlat relaxed, E1 and DLI-best are archived in small tracked JSON; see [combined-build note](task43/fpg/TASK43_COMBINED_BUILD_2026-12-06.md). The first single-branch attempt failed on missing counter and `track_live` and remains recorded. The copied runtime and private cluster were removed; the original runtime hash was unchanged.

**Still blocked:** The 100K F-PG end-to-end runner, trained E1/DLI-best maintenance wiring, complete gold/coverage gate, immutable stage and resource projection remain outstanding. The draft PBS script must not be submitted. Input source hashes are pinned in `TASK43_FEASIBILITY_INPUT_PINS.json`. No Task 4.3 job was submitted. M-PG base B/cgroup proof and D-PG two-node feasibility follow F-PG; the proposed D-PG gate date is 20 December, subject to freeze.

**A10.3:** The independent Family D analyzer remains ready for the admitted input list; only the earlier HNSW S=1/S=2 pipeline smoke has run. No full Qdrant A10.3 comparison is claimed.

**Author action:** None for the completed local fixture. Review the sealed 100K stage when prepared; its PBS submission still needs specific authorisation. No push of the new local commits has been requested.


## Current checkpoint — 5 December 2026: Task 4.3 mirrored in full

**A10.3 independent analysis:** Family D analyzer committed locally, with seven synthetic known answers (including disjoint query-part merge) and an admitted HNSW S=1/S=2 pipeline smoke passing. The smoke used 128 resamples, produced the two HNSW scale rows and marked the other 16 fixed-family cells `not run`; it is not a primary result. Full 10,000-resample analysis waits for the admitted `a10_3_inputs.json` and peer agreement. See [independent analyzer](a10_3_independent/README.md).

**F-PG filtering:** the author approved the fixed cross-arm candidate cap, PostgreSQL `<=>` rerank, all-score work accounting and fail-closed 100K coverage gate on 5 December, before F-PG primary data. Four pure cap tests and two SQL contract checks pass. An isolated PostgreSQL integration test for the new post-candidate filter/rerank path was added but skipped because no disposable research runtime is configured in this checkout. The full 100K runner, E1/DLI-best maintenance wiring and verified release stage remain missing; its draft PBS script must not be submitted. See [protocol](task43/PREREGISTRATION_TASK43_DRAFT.md) and [job plan](task43/TASK43_JOB_PLAN_2026-12-05.md).

**M-PG memory:** measured base B, charged-page-cache and cgroup enforcement job, and immutable cap table are outstanding. No memory evaluation has been submitted; exact cap computation has local unit evidence only.

**D-PG distribution:** the per-node 8-CPU/96-GiB, scatter AMD request and local scratch/port/stop helpers are drafted. A trained native DLI-best shard runner, network transport, server lifecycle, summed per-request work gate and 100K two-node rehearsal remain. The proposed two-node gate deadline is 20 December; the full study protocol still needs author freeze. No D-PG job was submitted.

**Author action:** none for new jobs yet. The filtering policy approval is recorded; later 100K rehearsal, memory-base and two-node submissions each need separate authorisation once their stages and gates are reviewable. The Qdrant repository remains read-only.

## Current checkpoint — 5 December 2026: C1 retry and Task 4.3 feasibility review

**Completed:** Primary-only C1 interval retry `26301624` (4 CPUs, 96 GiB, 4 h) exited 0 and matched the corrected primary HNSW point and intervals within `2.55e-16` relative difference. First job `26296594` agreed on A12/A9 but disagreed on primary CI endpoints because the independent checker restarted a bootstrap stream. All three groups now agree; both attempts remain documented in [C1/A12 evidence](independent_checks/C1_A12_INDEPENDENT_2026-12-05.md).

**Completed:** Independent A11–A8 recount retry `26301355` exited 0 and matched all four integer groups; first job `26296632` failed before reading rows because its wrapper used the submission directory. See [recount evidence](independent_checks/A11_A8_RECOUNT_2026-12-05.md). PBS stage-out reported a stdout/stderr warning; the stage-local derived JSON and checksum are present.

**Blocked from submission:** PostgreSQL Task 4.3 has three resource-correct PBS script drafts and pinned Qdrant 100K smoke plans, but the end-to-end PostgreSQL 100K filtered runner, measured-base memory runner, and two-node server/query/stop driver are not yet stage-sealed or gate-tested. No Task 4.3 job was submitted. See [job plan](task43/TASK43_JOB_PLAN_2026-12-05.md). Author action: none until the scripts become executable and their input stage is independently checked; then feasibility submissions require authorisation.

## Current checkpoint — 4 December 2026: boundary census

**Completed:** PBS worker-launch preflight 26281356 passed on two distinct nodes, with both logs and all input/output hashes verified. The first job 26281341 failed because both chunks landed on one host; the successful infrastructure retry used scatter placement. See [feasibility manifest](task43/TASK43_FEASIBILITY_MANIFEST.md). This is not the PostgreSQL 100K gate.

**Running:** W3 named-panel coverage supplement 26281570 (one CPU, 32 GiB, four-hour limit). The earlier immutable stages miss mq/ids/ood; see [boundary census](independent_checks/BOUNDARY_CENSUS_2026-12-04.md).

**Failed:** A8 primary path-coverage supplement 26281419 reached 60/60 entries but exited 1 on the same JSON serialization defect; its partial output is unusable. See [boundary census](independent_checks/BOUNDARY_CENSUS_2026-12-04.md).

**Blocked:** exact-0.90 census 26281211 exited 1 during JSON serialization after scanning its inputs; its truncated output is unusable. The fix passed four tests, but no full retry is authorized under the stop rule. A8 and W3 supplements remain running and use the earlier serializer. No aggregate counts are available. See [boundary census](independent_checks/BOUNDARY_CENSUS_2026-12-04.md).

**Completed:** Constant-R frozen analysis and independent check remain documented below. The A12 independent comparison and threshold rounding discrepancy are in [the review](independent_checks/A12_INDEPENDENT_REVIEW_2026-12-04.md).

**Engineering:** Shared-plan filtered result eligibility now rejects dead, duplicate, out-of-range and predicate-failing IDs; seven G1/eligibility unit tests pass. It still needs integration with the 100K rehearsal driver. See [eligibility fixture](task43/fpg/TASK43_FILTER_ELIGIBILITY.md).

**Engineering:** A fail-closed process I/O snapshot and delta helper now separates PostgreSQL read bytes from major fault events; eight local memory/accounting tests pass. See [process I/O evidence](task43/TASK43_PROCESS_IO.md). Complete process-set discovery, cgroup enforcement and measured B remain open.

**Engineering:** The PBS worker-bootstrap primitives now select one nodefile rank per host, produce separated argument vectors and retain per-host worker logs; nine local tests pass. See [bootstrap evidence](task43/dpg/TASK43_PBSDSH_BOOTSTRAP.md). Coordinator integration and the two-node PostgreSQL gate remain open.

**Blocked:** Task 4.3 remains a draft pending the validation-selected grids, immutable stage and the engineering gates below. No main runs are authorized. The canonical 0.90 estimator is an author decision; no estimator was changed.

**Author action:** Decide whether to authorize a corrected full census after the serialization failure. The canonical boundary rule and Task 4.3 freeze remain separate decisions.

## Current checkpoint — 4 December 2026

**Completed:** The author accepted the Constant-R pre-data build deviation with disclosure. The three gated primary windows were analyzed; an independent raw-row check verified all 21 snapshot 50K means and the paired bootstraps. Results are in [r3_replication/R3_CONSTANT_R_RESULTS.md](r3_replication/R3_CONSTANT_R_RESULTS.md). The accepted limitation on linker, flags and libraries remains documented.

**Completed:** author-authorized two-node network-only preflight 26277091 passed with exit 0, both peer records and verified checksums. The first run left peer telemetry empty and its retry failed because PBS parsed the worker shell option; both remain documented. See [manifest](task43/TASK43_FEASIBILITY_MANIFEST.md). This is not the 100K PostgreSQL gate.

**In progress:** A combined DLI-best plus counter prototype passed isolated consolidation, proportional-allocation and counter fixtures; a separate fault build passed controlled consolidation, VACUUM, allocation and recycle recovery checks. Full 100K and concurrency gates remain. See [combined-build evidence](task43/TASK43_DLI_BEST_COMBINED_BUILD.md). Task 4.3 protocol and engineering continue. The draft specifies fixed-budget DLI filtering, memory caps and a research coordinator; it is not ready to freeze until validation-selected grids and immutable stage configuration are specified. The shared-plan reader, binary Float16/payload loader, fail-closed HNSW/IVFFlat shard-batch replay, named-plan gate, deterministic merge, PBS allocation checks and research HNSW scan-counter prototype have local tests. The 100K-corpus smoke plan replay validates all W1/W2 ledgers for one, two and four shards; W2 has 10K live rows. These components do not yet constitute a runnable primary or 100K rehearsal.

**Blocked:** A strict 1,000-row filtered fixture found an index-order inversion against exact cosine in both HNSW and IVFFlat (29/30 at r<5000); the default indexed exhaustive gate remains failed. Explicit overfetch plus exact reranking repaired the small fixture for all three methods, but has not established 100K candidate coverage or an accepted experimental policy. See [the fixture finding](task43/fpg/TASK43_FILTERED_FIXTURE_FINDING.md). Research-only HNSW and IVFFlat scan-local distance-call counters passed counted-support-function fixtures, including iterative scans. A backend-local executor wrapper and index counters were combined in a scoped shard-request prototype: single-instance HNSW, IVFFlat and buffer-only DLI fixtures passed, as did a two-instance HNSW merge smoke using the accounted coordinator entry point. Actual-plan proof for each request, filtering, security and timing effects still need review; complete benchmark request accounting is not established. Local two-instance HNSW and buffer-only temporal DLI coordinator smokes passed on 400 synthetic rows; the production network shard transport, trained DLI-best and complete per-request work gates, PBS 2-node feasibility script, memory-base measurement and cgroup enforcement gate remain to be implemented or validated. Exact B+fF budget rounding and cgroup-v1 limit checks have passing unit tests; B has not been measured. Whole-node allocation must fit the authorized per-job resource limits. No primary jobs have been submitted in this checkpoint.

**Author action:** None for the authorized network preflight. Author freeze and separate authorization are required before main jobs.

## Current R3 checkpoint — 2026-12-03 20:28 CET

**Accepted:** Constant-R windows 26249136, 26249139 and 26249140 exited
0, passed archive checksum verification and reproduced their independent
validator reports byte for byte. Cleanup audits, named plans, known
answers and brackets passed; the last prefix required one successful
cleanup retry. See [gate evidence](r3_replication/R3_CONSTANT_R_GATE_RESULTS.md).
No Constant-R performance analysis has been conducted in this checkpoint.

**In progress:** the independently implemented A10 analyzer is being
prepared for the author-authorized primary agreement input. The first
local pre-data binary and cluster release binary differ in SHA-256, as
recorded in the gate note. No author action is currently required.


## Current R3 checkpoint — 2026-12-03 13:12 CET

**Running:** Constant-R 26249136 on turin44 (0–6), 26249139 on turin40
(7–13), and 26249140 on zenon37 (14–20). PBS reported each running;
none has a completion or an accepted result yet. If 26249136 fails a
correctness or integrity gate, the author directed cancellation of the
later two; do not resubmit without authorization.

**Complete:** all eight Shift IDS/OOD independent validator replays match
the archived validation reports; see [results](r3_replication/R3_SHIFT_IDS_OOD_RESULTS.md).
The A10 independent smoke analyzer is in progress. No author action is
currently required.


## R3 Constant-R submission — 2026-12-03 12:58 CET

**Queued:** author-approved primary windows 26249136 (batches 0–6),
26249139 (7–13), 26249140 (14–20). PBS reported q_1d, eight AMD CPUs,
96 GiB RAM, 65 GiB SSD scratch and 24 hours for each. Qdrant A10 jobs
are separate. These are submitted jobs, not accepted results.

**Gate and action:** retain the frozen stop rules. Verify each archive,
cleanup audit, named plans, known answers and independent validator before
analysis; stop the workload on correctness, integrity or resource failure.
No additional author action is currently required. A10 independent analysis
and the full Shift archive-validator replay remain outstanding.

Source commit `cee9ea368ede47bd7bf25c20fd57838f6863baf8`; immutable
stage `stage-r3-constant-cee9ea3.WwUYSMeq`; deployment manifest SHA-256
`838f876e47c65f92b73539c289c179c062b283e352dbca416857a783da9738ef`;
stage vector binary SHA-256
`d12671f7fe2226f318474f65d1bd2190285f963600619293c7cf9c1bf5e32164`.
The local pre-data gate used a separate rebuild; see
[R3 Constant-R pre-data gate](r3_replication/R3_CONSTANT_R_PREDATA_GATE.md).


## Current A9.6e checkpoint — 2026-12-02

**Completed and passed.** The one authorised independent rerun,
26211610, exited 0 after 00:26:28. Its 118 analysis tasks had zero
errors. All 150 comparisons agree with the unchanged Qdrant output:
750 numeric endpoints, 300 decision fields, 150 labels, 150 rejection
counts, and 450 metadata fields match; there are no mismatches.
Result and peer archive checksums pass.

**Provenance.** The rerun used analyzer commit
6af6c081874f542428ab9db8de4d1de4dfcc35ce and the unchanged frozen
input list. NumPy was 1.26.4, Python 3.12.15, with 10,000 resamples
and seed 20261204. The Qdrant analyzer and job 26210329 output remain
unchanged.

**Limitation.** As authorized in A9.6e, the fix and rerun followed
sight of the peer output, so this is not a blind agreement check.
No additional rerun is planned. See
[a9_6e_agreement_rerun](a9_independent/A9_6E_AGREEMENT_RERUN_2026-12-02.md).


## Historical first agreement checkpoint — 2026-12-02

**Completed.** Independent A9 analysis 26210433 and Qdrant analysis
26210329 are final, exit 0. Both use the verified frozen input-list
hash. The independent result and comparison evidence are immutable.

**Blocked.** The A9.6d agreement gate failed. All 102 computed ratios
match, while the independent static-work guard blocks 48 metric rows.
Four computed rows have unequal CI endpoints. Decision wording and
reporting labels also differ.

**Author action.** Resolve the static-work admission guard, latency
resample policy, additional work-bootstrap rejection-count discrepancy
and reporting vocabulary before further A9 result publication.
Both estimators remain unchanged. No follow-up analysis was submitted.

[Complete agreement evidence and mismatch index](a9_independent/A9_AGREEMENT_2026-12-02.md).

## Historical checkpoint retained from 2026-11-28


**Running:** six frozen PostgreSQL Shift jobs (IDS and OOD batches
5–9, 10–14 and 15–19), and the DLI-best Constant-R post-fix pilot
26077108 queued at the 11:33 CET check. All five sustained-maintenance
pairs already passed. No pairs remain.

**Held:** frozen R3 Constant-R has 0 of 3 accepted windows. Windows
0–6, 7–13 and 14–20 remain unsubmitted pending a separate decision
for its frozen runner. No DLI-best delete result is available until
the post-fix archive validates. The 10.12M projection is still above
40 h. Q10/Q11 and the Trigger V2 draft await peer/author freeze.

## 2026-11-28

### 11:33 Constant-R post-fix release

- **26077108** queued, seventh active PostgreSQL allocation. The
  exact-prefix pin fixture reproduced 135 removable TIDs missed by
  ordinary VACUUM. Audited cleanup reconciled all 100,000 IDs before
  publication, and the new gate and recovery tests passed. The native
  binary is byte-identical to the prior release.
- [Full TID audit and immutable receipt](r3_replication/DLI_BEST_CONSTANT_R_TID_AUDIT.md).
  The original 26074468 and 26074838 failures remain preserved.


### Shift releases and shared-protocol checkpoint

| Job | Panel | Batches | Immutable stage |
|---|---|---|---|
| 26076991 | IDS | 5–9 | `stage-r3-shift-ids-05.trY6PgnW` |
| 26076996 | IDS | 10–14 | `stage-r3-shift-ids-10.mmSPmdhg` |
| 26077003 | IDS | 15–19 | `stage-r3-shift-ids-15.JgmY8Q6b` |
| 26077006 | OOD | 5–9 | `stage-r3-shift-ood-05.10ADukCL` |
| 26077008 | OOD | 10–14 | `stage-r3-shift-ood-10.jk4viXhB` |
| 26077010 | OOD | 15–19 | `stage-r3-shift-ood-15.Eec5qSqs` |

All six were running at the post-submission check, with 8 AMD CPUs,
64 GiB RAM, 65 GiB SSD and 24 h per job. Frozen AM source `888adc8`,
freeze `c6dbf0c`, deployment SHA-256
`bbe334a1bd4aafad618d3aae5fa19b1dabaab06d34c19ba5da74f8daa1c2f1fe`.
Each job replays the complete prefix and measures its assigned window.

- Maintenance amendment 77ca994 is complete. All five pairs were
  accepted as reported at `578cf1654a576ba9380d33cd5849100b76de1404`.
- Both Q4 router export copies verified again; Qdrant acknowledges
  receipt. [Router handoff](shared_questions/Q4_ROUTER_EXPORT.md)
- The 10.12M projection regenerated byte-for-byte from the 21
  accepted Insert-only snapshots (42.90 h central, 48.38 h stress,
  each with contingency). It fails the 40 h admission gate. No job
  submitted. [Projection](dli_10m/DLI_10M_SAME_NODE_PROJECTION_1M.md)
- [Trigger V2](trigger/PREREGISTRATION_TRIGGER_V2.md) and
  [Q10/Q11 feasibility](shared_questions/SCALE_SPEC_PG_REVIEW.md) are drafts pending
  peer/author review and freeze. Qdrant has no active V2 draft at its
  published checkpoint.
- Qdrant's manifest at `5850fdbd44a1eb19ba61728e04b0cd19a07e7b84`
  (SHA-256 `431f669ba9ad6c732861a009d0beb8440d3772991a972df2252faa7b96cac1f9`)
  lists Q5 S1 26053393, S2 26075075 and I1 26075094 as validated
  after the raw gate-4 failure and rounding classification with
  zero unexplained misses. It lists Q7 26076922 as running. The
  PostgreSQL release did not interact with those jobs.


| PBS job | Scope | Walltime | Verified result |
|---|---|---:|---|
| 26074467 | DLI-best Insert-only | 02:06:07 | Known-answer and mechanism gates pass. Work/E1 0.9014 at R@30 = 0.90 on validation. |
| 26074469 | DLI-best Shift | 02:19:14 | Known-answer and mechanism gates pass. Work/E1 0.8815 MQ, 0.7788 IDS and 0.7066 OOD on validation. |
| 26074473 | Trigger 12–14 | 08:11:49 | 157,896 timed rows valid. |
| 26074818 | Trigger 15–17 | 08:36:23 | 157,896 timed rows valid. |
| 26074822 | Trigger 18–19 | 05:54:20 | 105,264 timed rows valid. |
| 26074823 | Shift IDS 0–4 | 04:12:23 | Known-answer and recall-bracketing gates pass. |
| 26074824 | Shift OOD 0–4 | 04:20:23 | Known-answer and recall-bracketing gates pass. |

Archive copies and independent validator outputs are in
`Research-Results/2026-11-28-pg-completed-jobs`. Trigger S2 completed.
The single retrain recovered 39.4% of E1R's recall gain at 12.1% of
its training time, below the 50% recovery criterion.
[Trigger results](DLI_IMBALANCE_TRIGGER_RESULTS.md) No new jobs were
submitted during this status check. See the
[DLI-best pilot report](DLI_BEST_NATIVE_PILOT_RESULTS.md) and the
[IDS/OOD first-window report](r3_replication/R3_SHIFT_IDS_OOD_FIRST_WINDOWS.md) for
scoring work, recall, storage and paired comparisons.

## 2026-11-27

### 21:50 P0 peer comparison and v1 result

- **26075073:** completed with exit 0 in 29 seconds. It read 12 GiB
  under an 8 GiB v1 cap, recorded 2,570 combined limit hits during
  the scan and evicted 7,486,832,640 B of charged file cache. No swap
  growth or OOM kill was observed. Its v1 diagnostic passed and its
  v2 protocol verdict stayed false. Archive and transfer verified.
- Qdrant 26075041 exited 0 with JSON `pass=false`. Qdrant 26075063
  passed its v1 checks using host PSI and probe-process I/O. These
  scopes are declared separately from per-cgroup metrics.
  [Pins and comparison](shared_questions/SCALE_SPEC_REVIEW.md)


### 21:43 scale retry and shard comparison

- **PBS 26075068:** exit 1 at 00:00:13. The verified archive records
  a 5 GiB scan, a 4,294,828,032 B v1 peak and charged cache falling from
  3,732,938,752 B to 8,192 B on targeted eviction. Its memory-only
  limit event counter stayed at zero. PBS reported a combined
  memory-plus-swap limit diagnostic. The v2 gate remains failed.
  [Evidence and pins](shared_questions/SCALE_SPEC_REVIEW.md)
- The exact Q11 shard membership check passed against the author's
  pinned Qdrant manifest. No benchmark runs or freeze.


### 21:36 scale preflight and Constant-R checkpoint

- [PostgreSQL scale-spec review](shared_questions/SCALE_SPEC_REVIEW.md) records the proposed
  amendments, verified I1 shard membership and the P0 stop. The one-node
  job exited 1 after two seconds. No effective `memory.max` was visible,
  and the file test was never started. The original P0 manifest verifies
  its measurement file. Its log checksum failed because the wrapper
  appended the checker output to that same log. The byte-identical
  archive transfer was verified separately and the wrapper fix passed
  local validation. No Q10/Q11 data or preregistration freeze.
- **Constant-R retry 26074838:** exited 1 at 00:36:07. It passed the
  earlier E1 blocker and completed that arm through batch 20. The
  same exhaustive-work exception then occurred in DLI-best at batch 4.
  The last progress line marked batch 3 complete.
  This changes the failure location. Its cause remains open. Manifest
  SHA-256 `b8db07c929b57ec50fe06fba43c48b5a9e8fd749a729dd7817f9b4848b8b3182`
  verified remotely and on the retained local copy. No further retry or
  frozen R3 Constant-R submission.


### 20:53 scheduler memory snapshot

| PBS job | Scope | PBS-reported memory / request, GiB |
|---|---|---:|
| 26074467 | DLI-best Insert-only | 35.3 / 96 |
| 26074469 | DLI-best Shift | 41.2 / 96 |
| 26074473 | Trigger 12–14 | 17.8 / 96 |
| 26074818 | Trigger 15–17 | 19.1 / 96 |
| 26074822 | Trigger 18–19 | 21.1 / 96 |
| 26074823 | Shift IDS 0–4 | 41.2 / 64 |
| 26074824 | Shift OOD 0–4 | 41.2 / 64 |
| 26074838 | DLI-best Constant-R retry | 28.1 / 96 |

Each reading was taken during a live job. These do not establish a
full-run memory requirement or the split between process and page cache.

### Author-authorized Constant-R retry

- PBS 26074838 is a direct repeat of 26074468, using the original
  deployment manifest SHA-256
  ba2789819d413a0bd9f46bfd5b3b0c125fb726c491589ab093c3d4c3f7997c69.
  Fresh immutable stage stage-pg-best-const-retry.b6BLo5AB.
  Request 8 AMD CPUs, 96 GiB RAM, 100 GiB SSD and 24 h. The scheduler
  accepted the submission with seven other PostgreSQL jobs active.
  The original failed evidence is retained.

### 20:28 checkpoint

- [Constant-R failure](r3_replication/DLI_BEST_CONSTANT_R_FAILURE_26074468.md) preserved
  and verified. Batch 11 had 100,000 heap-live IDs and 100,130
  non-tombstoned index postings. The treatment did not start.
- The five-pair maintenance analysis found higher unlocked writer p99 in
  every pair, median +476.89 ms (two-sided p = 0.0625), and fewer
  publications, greater backlog and discarded fits. The four new pairs
  each had 59 locked publications versus 16 unlocked.
  [Five-pair results](https://github.com/nico-occhino/postgresql-learned-indexes/blob/578cf1654a576ba9380d33cd5849100b76de1404/docs/research/DLI_SUSTAINED_MAINTENANCE_RESULTS.md).
- Independently released jobs from checksummed stages:

| PBS job | Scope | State at 20:28 |
|---|---|---|
| 26074818 | Trigger 15–17 | Queued |
| 26074822 | Trigger 18–19 | Queued |
| 26074823 | Shift IDS 0–4 | Running |
| 26074824 | Shift OOD 0–4 | Queued |

### Author-directed release at 19:40

| Study | PBS job | Scope | State at 19:45 |
|---|---:|---|---|
| Maintenance | 26074419 | Pair 2, unlocked first | Running |
| Maintenance | 26074463 | Pair 3, locked first | Running |
| Maintenance | 26074464 | Pair 4, unlocked first | Running |
| Maintenance | 26074465 | Pair 5, locked first | Running |
| DLI-best | 26074467 | Insert-only validation | Queued |
| DLI-best | 26074468 | Constant-R validation | Queued |
| DLI-best | 26074469 | Shift validation | Queued |
| Imbalance trigger | 26074473 | Batches 12–14 | Queued |

Every submission has an immutable stage and scheduler receipt. The
per-job PostgreSQL count was checked before each release. Qdrant jobs do
not count toward the cap. Trigger 15–17 and 18–19 await available slots.

- [Q4 router export](shared_questions/Q4_ROUTER_EXPORT.md) contains 12 original LMI1 files
  for six snapshots, including exact publication and live-ID hashes.
- [10.12M resource decision](dli_10m/DLI_10M_SAME_NODE_PROJECTION_1M.md) is on hold.
- [Q7 exploratory warm timings](Q7_WARM_FILTER_LATENCY.md) found exact
  faster at all four tested selectivities, even where routing scored less.
- [Trigger interim cost](trigger/DLI_TRIGGER_INTERIM_COST.md) documents 12/13/110
  fits for E1/trigger/E1R and separates recorded CPU from trainer wall time.

### Evening scheduler checkpoint

- All five remaining Insert-only windows and trigger windows 3–5, 6–8, and
  9–11 exited 0. Their old jobs, stages, and archives were left intact.
  All independent reports reproduced their in-job validation.
- [Insert-only results](R3_INSERT_ONLY_RESULTS.md) cover all 21 snapshots.
  Both HNSW graphs were faster than E1 at the final matched target, and
  E1 used less latency than fixed-centroid IVFFlat from batch 10 onward.
- Trigger batches 0–11 are validated, with 631,584 timed rows. One retrain
  fired at publication iteration 44 on level 2 (9.868× max/mean).
  MQ R@30 at 50K through batch 11 was 78.12% E1, 80.35% trigger and
  83.40% E1R. This interim evidence does not decide the frozen study.
  The Windows campaign archive holds both analysis JSON files.
- Maintenance pair 2 submitted as 26074419, unlocked first. Immutable
  stage stage-maint-rep02-6612c8f.0G6cMx3u. Deployment SHA-256
  f5453a6ab935f311e9c422808c1c242f203c54c90880ff804cf4e934694584a2.
  No PostgreSQL jobs were active immediately before submission.
  Pair 3 waits for acceptance of pair 2.


- Author priority amendment: keep the eight running jobs and their frozen
  stages intact. Prioritize the remaining maintenance pairs as slots free.
  The final benchmark subset stays deferred.
- Shared filtering fixture published at 3ec4041 before either engine's
  shared run. PostgreSQL subsequently passed 1,792 captures and 128
  exhaustive matches in [the Q7 fixture](FILTER_FIXTURE_PG_RESULTS.md).
  The synthesis now uses Q1–Q9. The 10.12M walltime exception
  has a separate [dated amendment](dli_10m/DLI_10M_SAME_NODE_AMENDMENT_2026-11-27.md).
- The 6fa07d2 filtering milestone is published on the planner branch.
  DLI-best engineering is on engineering/dli-best-20261127 based on that
  commit. Native milestone 9fc5b7d passed consolidation, threshold
  rebuild and proportional allocation fixtures, including WAL recovery.
  The all-off E1 known-answer evidence matched the previous release
  byte-for-byte. All three validation-only rehearsals passed, with
  5,760 validated rows and complete full-search recall against exact
  stored-halfvec gold. The release template is verified on MetaCentrum.
  [DLI-best release evidence](r3_replication/DLI_BEST_NATIVE_REHEARSAL.md).

| Job name | Batches | PBS ID |
|---|---|---|
| r3-insert-06 | 6–10 | 26041853 |
| r3-insert-11 | 11–14 | 26041859 |
| r3-insert-15 | 15–17 | 26041860 |
| r3-insert-18 | 18–19 | 26041867 |
| r3-insert-20 | 20–20 | 26041873 |
| pg-trigger-03 | 3–5 | 26041878 |
| pg-trigger-06 | 6–8 | 26041881 |
| pg-trigger-09 | 9–11 | 26041906 |

- The author raised the concurrent PostgreSQL cap to eight. Qdrant jobs are
  excluded. PBS's per-user multi-job JSON command returned an incomplete set.
  Dispatch now enumerates scheduler IDs and reads each individually. The
  first staging attempt used an invalid stdin checksum command and submitted
  nothing. The subsequent direct manifest check and all payload checks passed.
- During the scheduler reconciliation a detached submission and its retry
  both queued trigger 3–5. Confirmed both were still queued and canceled our
  unstarted duplicate 26041877. The canonical job is 26041878. No workload
  result was produced by the duplicate and its stage remains available.
- Insert-only stages carry the published 888adc8 release and the frozen
  settings, using 8 AMD CPUs, 64 GiB RAM, 100 GiB node-local SSD and 24 h.
  Trigger stages carry c9d2902 and the 7dedbad threshold protocol, using
  8 AMD CPUs, 96 GiB RAM, 80 GiB node-local SSD and 24 h.
- Counterbalanced maintenance amendment published on engineering 77ca994.
  Four additional pairs alternate modes, use harness 6612c8f and preserve the
  release and workload. Pair 2 will be unlocked first.
- Local filtered decision committed on engineering 6fa07d2. All 96
  comparison rows and eight prepared plans were verified. Exact attained
  full recall at 0.1% and 1%; stopping expansion at 30 qualifying rows
  underperformed on recall even with full results at 10% and 50%. The fixture
  left the production planner unchanged.
- Descriptive and trigger analysis entry points are prepared. Coverage
  checks passed on actual checksummed Qdrant IDS, OOD and Constant-R rows
  and the accepted PostgreSQL trigger window. Full analysis requires all
  frozen windows for each study.
- Previously accepted archives 25998622, 26000095 and 26001647 were copied
  to the Windows Research-Results directory 2026-11-27-pg-accepted-windows.
  Each copied manifest matched the WSL archive and every listed hash passed.
- [Cross-engine synthesis](CROSS_ENGINE_SYNTHESIS.md) and
  [10.12M protocol](dli_10m/PREREGISTRATION_DLI_10M_SAME_NODE.md) published.
  The preliminary 27.46 h stress proxy including contingency already exceeds
  the cap before IVFFlat training and control evaluation.

## 2026-11-26

- **Frozen R3, Insert-only:** job 25998622 was running at 01:34:27 on elmu1-1. Peak reported memory at that check was 37,775,116 KiB against 64 GiB. It covers batches 0–5. Validate the full archive, matching plan, distinct live IDs at HNSW ef=30 and resource envelope before releasing windows 1–5.
- **Frozen R3, Shift MQ:** all four windows passed. Retraining gained 10.31 pp Recall@30. The protocol and release remain c6dbf0c and 888adc8. The separate topology diagnostic is at b706f84.
- **Imbalance trigger:** preregistration commit 7dedbad is published through research tip 6671888. The independent inputs were generated before policy evaluation. The 60K development check and native trigger smoke passed. Full-scale study awaits a rehearsed window runner and a resource bound.
- **Engineering:** branch engineering/dli-planner-20261124 is published at b8fcd24. Job 25932555 previously passed bounded native verification at ede0f45. The unlocked worker needs the full restore gate and a separately preregistered sustained-load run.
- **Conditional work:** the 10.12M same-node comparison waits for Insert-only acceptance. Filtered-search design may proceed independently of the frozen runner.

Both GitHub branch tips matched their local SHAs after a normal fast-forward push. All new work is in the WSL checkouts.

- **Trigger study submitted:** job 26000095 covers batches 0–2, same-node E1/E1R/trigger. Staging source c9d290202c7d8f4ae0483f1bd5f1d25d631d794f, preregistration 7dedbad, AM source 888adc8, deployment SHA-256 f30fc57a1d692c2a39ab9d959b8a96de1b3752577481fd360c24253a63002f70. Stage stage-trigger-c9d2902.Zb1t6wqA. Request 8 AMD CPUs, 96 GiB RAM, 80 GiB SSD, 24 h. Local same-inner checks passed 3,672 rows on a two-batch window and 1,836 on a nonzero window with the complete ingestion prefix. Validate this first archive before staging later windows.
- **Engineering local gate passed:** 32 offline tests, 34 native/corruption checks, recycling modes 15/17/19/21, and the original stopped 125K restore with three further publications, exact query, and WAL recovery. The native source is unchanged from the bounded verification. Release vector.so SHA-256 61aaee53adc02d0e6ff3a98b042320e0c72c4a025a1f5b12ceb8b9f5cdc3722e. Job 25932555 and the local gate are verified again in the WSL research-admin engineering archive.
- **Engineering pre-data designs:** 591081b records the paced mixed-load study and the materialized-candidate filtering contract. Qdrant concurrency reference is pinned by commit and SHA-256 in the maintenance protocol. The filtered implementation remains at design scope.

- **Sustained maintenance submitted:** job 26000119, locked-first pair, stage stage-maint-7e5e610.lWQDBiUB from 7e5e61021507a570d7f9be21974bc6fd6be9f71e. Deployment SHA-256 ff0905b8ef800d7b22210386bc7e98019c05be9dbff0641aaedfd3b6780393ae. Request 8 AMD CPUs, 64 GiB RAM, 80 GiB SSD, 4 h. The bounded rehearsal passed on both modes with 60 reads, 12 writes and three VACUUMs each, a ready backlog across worker restart, and the exact comparison after immediate PostgreSQL recovery. Validate the locked-first archive before releasing the opposite order.
- **Filtered-search and 150K storage fixtures:** engineering d294a13. Validated 96 named query captures, 46 exact fallbacks, materialized output ordering, and four custom/generic plan captures. The 300-candidate cap performed poorly on selective predicates even with correct ordering. The larger paired storage fixture reused 20,000 drained-buffer blocks, with 27.25% fewer physical index bytes and matching exhaustive checks. The bounded milestone is recorded in the engineering log. Release code remains unchanged.
- **Trigger window analysis:** d3dcb6d requires all seven verified windows; it derives whole-stream training cost from the final prefix only. Two new known-answer tests passed. Total research offline suite: 38.
- **Pending measurements:** frozen Insert-only window 0, trigger window 0 and the first sustained-load pair. Later jobs await each workload's first validated archive. The 10.12M comparison stays gated on all Insert-only windows. New run archives go to the WSL research-admin campaign directory named by submission date.

- **Sustained-load failure diagnosed:** job 26000119 exited 1 at 00:15:40 on alfrid2.
  All 38 manifest entries passed on MetaCentrum and after transfer to the WSL
  study archive. Both arms completed 24,000 reads, 300 commits and 10 VACUUMs.
  The unlocked worker committed generation 28 and was stopped before its
  restart event reached the archive. Exact recovery checks and the 425,001-row
  live ledgers matched. The primary archive failed its evidence gate.
- **Harness fix verified:** engineering 6612c8f waits for the flushed JSON event
  for the exact SQL generation. Under a local 750 ms post-commit log delay,
  the old runner reproduced the exact validator failure. The fixed version
  passed in both modes. Engineering offline suite passed 34 tests.
- **Other jobs active:** trigger 26000095 had reached E1 batch 1. R3 Insert-only
  25998622 had reached E1 batch 3. Neither first window has a completion archive
  yet. No additional submissions were made.

- **Sustained repeat submitted:** 26001647.pbs-m1.metacentrum.cz,
  stage stage-maint-6612c8f-repeat.bn0llwX8. Harness revision
  6612c8f797ed3c44429f9cac278df51ae0a55c6e. Deployment SHA-256
  f5453a6ab935f311e9c422808c1c242f203c54c90880ff804cf4e934694584a2.
  Both modes run on one node, locked first, with the same release binary,
  corpus, resource request and workload. Request 8 AMD CPUs, 64 GiB RAM,
  80 GiB local SSD and 4 h. Scheduler accepted it into q_4h. Verify the
  archive and independently reconcile the corrected generation logs before analysis.

- **Sustained repeat accepted:** 26001647 exited 0 in 00:15:41 on alfrid1.
  Remote and local artifact checks and the independent validator passed.
  Both modes recovered to 425,001 live rows and exact ordered top-30.
  Writer service p99 was 5.208 s locked versus 5.413 s unlocked. The
  unlocked mode made 25 publications versus 59, reached 56,000 sampled
  buffer entries versus 6,000, and discarded 75 fits (152.52 trainer
  seconds). It drained the ready work but did not meet the writer-tail
  criterion. See [the engineering result](https://github.com/nico-occhino/postgresql-learned-indexes/blob/e666f4cc63f7202659c9837185ef6efb9f289dc7/docs/research/DLI_SUSTAINED_MAINTENANCE_RESULTS.md).
- **Independent studies:** on the post-repeat check, trigger job
  26000095 had completed E1R batch 0, and R3 Insert-only job 25998622
  had completed E1 batch 4. Both remained running. Their later windows
  await accepted first-window archives.

- **Insert-only analysis prepared:** independently verified the 24-file
  raw Qdrant E1 reference against MetaCentrum and archived the identical
  bytes in WSL. Reproduced the Qdrant-only +0.53809524 pp known-answer
  contrast. The tested analyzer retains the HNSW first-point upper
  bound and requires all six PostgreSQL windows. See
  [the analysis preparation](r3_replication/R3_INSERT_ONLY_ANALYSIS.md).
- **Running checks:** Insert-only job 25998622 had reached E1 batch 4
  and trigger job 26000095 had reached E1R batch 1. Both first windows
  still lacked completion archives, so no additional jobs were released.

- **First windows accepted after Kerberos renewal:** Insert-only 25998622
  exited 0 in 04:57:27 and passed all 6,192 default HNSW ef=30 distinct-live
  checks. Trigger 26000095 exited 0 in 03:28:12 and independently validated
  157,896 timed rows. It made no threshold-triggered retraining decision.
  Both archives were verified on storage and in WSL. Later windows remain
  pending the next-step discussion. See
  [the first-window results](r3_replication/R3_FIRST_WINDOW_RESULTS.md).

## Task 4.3 input and plan-gate evidence — 4 December

The checked shared-plan reader verified both payload arrays and all 168 W1 / 105 W2 registered test filtered-gold artifacts in place, including the correlated W1 sets, against plan file hashes and the plan hashes recorded by the A10 source jobs. W1 plan SHA-256 `11e06ea47b2d8cefc30118d4bf5ba8b83c8448b1113f9643b8729082dbc1a907`; W2 `712b93569570169bffeaa1de0bb8c056b1e5f66522c3cfeafbffa7d0a277b05e`. This checks input integrity and structure, not cross-engine gold equivalence or recall.

The named-plan gate passed a real isolated PostgreSQL 18 test with a temporary table: forced sequential and B-tree index plans were recognized. This is a gate-parser integration check, not a DLI or HNSW search correctness test. Thirteen pure-function tests and four existing cgroup-preflight tests passed; the opt-in PostgreSQL test passed separately. The local disposable PostgreSQL server was stopped. No PBS job was submitted.
