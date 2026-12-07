# R3 pilot checkpoint — 23 November 2026

> **Historical working record (23 November 2026).** Kept for provenance; it does not describe the present state. Read
> [STATUS.md](../STATUS.md) for that and [README.md](../README.md) for the index.

**Status:** verified validation evidence for all three workloads. Primary design and resource review are pending. The [draft](PREREGISTRATION_R3_REPLICATION.md) was approved
for this validation stage. Primary runs still require a separate freeze.

## Local validation

Disposable WSL PostgreSQL 18.6 clusters used the same release binary as the
prior 10M quality run (SHA-256 `ec88687c…`). The 60K plans used the pinned Qdrant
generator with a separate seed (20261124), four measured snapshots and only
validation panels. The Shift plan withheld part of the 60K corpus, ending at
54,304 live vectors. Constant-R retained 6,000 live vectors per snapshot.
It used an explicit index-cleanup VACUUM after each batch of deletes.
No run used the existing research database.

| Fixture | Arms | Query-setting rows | Minimum raw full-search/SQL recall | Minimum tie-excluded recall |
|---|---|---:|---:|---:|
| Shift | E1, E1R | 9,984 | 0.996875 | 1.000000 |
| Constant-R | E1, IVFFlat, HNSW | 2,816 | 0.997917 | 1.000000 |

- All recorded batch live-ID hashes agreed with their plan. The independent replay
  reconciled the measured grids and recall from raw IDs. Named scan plans and
  DLI trace/timed ID agreement passed in the runner.
- Shift E1 and E1R both published 10 times. E1 reused its occupied router nine
  times, and E1R trained occupied levels nine times. Router hashes agreed with
  their publication records. Constant-R E1 published eight times with seven reuses.
- Shift bracketed 0.90 in all 24 local panel/arm/snapshot curves. Constant-R
  bracketed it in eight of 12. Four curves started above the target. Those bounds
  are recorded without extrapolation. The small local controls validate the
  pipeline. The pilot measures target brackets at its own scale.
- All 28 offline tests passed with
  `python -m unittest discover -s tests -q`. The PBS wrapper passed `bash -n`.
  Raw successful local evidence remains under
  `/var/tmp/pg-r3-local.GCIhJZal` (Shift) and
  `/var/tmp/pg-r3-local.zcNXdt4y` (Constant-R), including `verified-final.json`.

## Failures found during validation

1. A fresh `EXPLAIN` showed the named DLI scan while the subsequent repeated SQL
   returned no trace after toggling planner settings. The failure was consistent
   with reuse of an automatically prepared exact plan. Turning off Psycopg
   automatic preparation resolved it. The earlier run remains at
   `/var/tmp/pg-r3-local.2xsYtgdy`.
2. The uniform plan initially rejected a trimmed query export. The replacement
   10,000-row input matched the archived Qdrant query hash
   `03ef80fafa40bf09f69562e6304b90a3c1329588a79c5130abb64f691b435bb6`.
3. The first IVFFlat parallel build crashed in a PostgreSQL worker (signal 11).
   The server log is in `/var/tmp/pg-r3-local.UpxmJrJM/constant_r-server.log`.
   The overlay adds `lmiModel` to IVFFlat's build state. In the inspected source
   the worker calls `InitBuildState` and bypasses the leader's model import.
   Investigate initialization with a dedicated parallel-build reproducer before
   claiming a root cause. R3 sets `max_parallel_maintenance_workers=0` in its
   session, matching prior PostgreSQL control runs. Build times are serial.
4. Even serially, the first 100-list, one-probe control returned fewer than 30
   IDs on the 6,000-row fixture before deletes. That failure remains in
   `/var/tmp/pg-r3-local.UBwJI5ZF`. A 16-list local index passed all four
   snapshots at 1/2/4/8 probes. The 1M pilot retains 100 lists and the full
   proposed grid. The strict top-30 gate stays in force.

## Submitted pilots

| Workload | PBS job | State at check |
|---|---|---|
| shift | [25888794](https://my.metacentrum.cz/jobs/25888794.pbs-m1.metacentrum.cz) | Queued |
| insert_only | [25888796](https://my.metacentrum.cz/jobs/25888796.pbs-m1.metacentrum.cz) | Queued |
| constant_r | [25888797](https://my.metacentrum.cz/jobs/25888797.pbs-m1.metacentrum.cz) | Queued |

Each job requests 8 CPUs, 64 GiB RAM, 65 GiB node-local SSD and four hours in
`q_4h`. Jobs regenerate their 1M plans with the archived reference environment
and must match the archived payload map before PostgreSQL evaluates the first
three snapshots. PostgreSQL executes validation panels only. The release stage
`stage-r3-pilot-80e87a4.mbL1q77c` passed its checksum manifest check.
The [submission manifest](../../../native/dli/experiments/metacentrum_r3_pilot_submission.json)
records the exact revision, hashes and local evidence. Earlier staging
directories remain preserved.

A completed pilot needs both the scheduler record and archived validation.
After completion, check parity, live ledgers, named plans, strict known-answer
results and target brackets, then use observed planning, build, publication and
search costs to estimate primary runtime. Verify artifact hashes after transfer.

## First cluster attempts and corrected retries

All three initial PBS jobs finished with Exit 1. The deployment and corpus
SHA-256 checks had passed, then the inherited Qdrant Rust build check stopped
at `protoc: command not found`. The original Qdrant wrapper loads a Protobuf
module for its Rust build. R3 only runs the Python planner, so the build
check added an unnecessary startup dependency. The jobs produced neither
regenerated plans nor PostgreSQL replay measurements. Each failed archive's
`ARTIFACTS.SHA256` verified on MetaCentrum.

| Scenario | Original job | Node | Wall time | CPU time | PBS memory (KiB) |
|---|---|---|---:|---:|---:|
| shift | 25888794 | alfrid2 | 00:01:53 | 00:00:19 | 31,390,712 |
| insert_only | 25888796 | galdor2 | 00:09:27 | 00:00:20 | 31,354,152 |
| constant_r | 25888797 | tyra2 | 00:05:03 | 00:00:19 | 31,353,568 |

Revision `0ad81cb` calls the original planner interpreter directly, checks
Python 3.12.15 and NumPy 1.26.4, and records numerical library configuration.
It captures planner stderr in the planner log. The same planner entry point
generated a 2,000-row smoke plan on the MetaCentrum frontend with `protoc`
absent. Its three batch records contained 200, 1,100 and 2,000 live IDs.
Bash syntax checks, all 28 offline tests and the replacement deployment's
checksums passed. Full plan hash parity remains a gate for each replacement.

| Scenario | Replacement job | State at submission check |
|---|---|---|
| shift | [25889133](https://my.metacentrum.cz/jobs/25889133.pbs-m1.metacentrum.cz) | Queued in q_4h |
| insert_only | [25889136](https://my.metacentrum.cz/jobs/25889136.pbs-m1.metacentrum.cz) | Queued in q_4h |
| constant_r | [25889138](https://my.metacentrum.cz/jobs/25889138.pbs-m1.metacentrum.cz) | Queued in q_4h |

Each replacement is limited to three PostgreSQL snapshots, validation panels,
eight CPUs, 64 GiB RAM, 65 GiB local SSD and four hours. It uses the original
planner source and reference manifests, the pinned PostgreSQL binary, and the
same acceptance thresholds. Scheduler completion and cluster acceptance
measurements are pending.

## Planner retry results and second replacements

The corrected planner reached PostgreSQL in all three jobs. All three archive
manifests passed checksum verification. The Constant-R result is accepted for
this pilot scope. The two failures represent different acceptance checks.

| Scenario | Job | Exit | Verified outcome |
|---|---:|---:|---|
| Constant-R | 25889138 | 0 | Three snapshots passed the known-answer and target bracket gates. E1 performed 38 publications and 33 occupied-router reuses. |
| Shift | 25889133 | 1 | E1 exhaustive batch 2 IDS validation raw recall was 0.982292 and tie-excluded recall was 1.0. The one affected query was index 14. The 17 gold omissions and 17 replacements all have identical Float16 vector bytes. |
| Insert-only | 25889136 | 1 | All known-answer checks passed. E1 and IVFFlat bracketed 0.90 on all three snapshots. Default HNSW was already at 0.9656–0.9719 at ef_search=40, its cheapest measured point. |

Shift now specifies ascending ID as its secondary sort key for untimed SQL
and exhaustive DLI checks, matching the gold tie rule. The 0.995 raw and
tie-excluded thresholds stay in force. The named DLI plan and exhaustive
trace are required. Timed ANN SQL remains unchanged. A disposable fixture
inserted 80 identical vectors in descending ID order. The named DLI scan
scored all 80 and returned IDs 1–30 with the secondary key.

Insert-only repeats only the missing bracket experiment using a separately
labeled HNSW validation arm (`m=4`, `ef_construction=64`, ef_search
30–1000). On the 6,000-row local fixture its recall was 0.8698 at effort 40
and 0.9052 at 60. That verifies the grid locally. The original default HNSW
remains a valid left-censored result, and the tuned graph is a separate
configuration. Measurements across these jobs cannot support a same-node
latency comparison. No primary build parameters have been frozen.

| Scenario | Second replacement | Last PBS state |
|---|---|---|
| shift | [25893679](https://my.metacentrum.cz/jobs/25893679.pbs-m1.metacentrum.cz) | Queued in q_4h |
| insert_only | [25893680](https://my.metacentrum.cz/jobs/25893680.pbs-m1.metacentrum.cz) | Queued in q_4h |

Both use validation panels, three snapshots, eight CPUs, 64 GiB RAM, 65 GiB
local SSD, and a four-hour limit. Source revision `17a510b` passed 28
offline tests, both local fixtures and deployment checksum verification.
Constant-R was kept as completed evidence.

## Verified results

The three accepted archives have PBS Exit 0 and completion markers. They
and the prior failed Shift and Insert-only archives were copied to
`C:/Users/nicoo/Workspace/Research-Results/2026-11-23-pg-r3/`. All five
archived checksum manifests verified after transfer. The regenerated plan
manifests matched the archived file-hash maps and batch ledgers (205 Shift,
130 Insert-only, and 86 Constant-R files). Local replay reproduced all four
available cluster validation summaries from the archived query and publication
records.

| Job | Node | PBS time | PBS memory | Known-answer | R@30=.90 brackets |
|---|---|---:|---:|---|---:|
| 25893679 Shift | turin10 | 37:53 | 41.19 GiB | Passed | 18/18 |
| 25893680 Insert-only HNSW m=4 | turin14 | 43:05 | 35.28 GiB | Passed | 3/3 |
| 25889138 Constant-R | turin11 | 5:45 | 27.30 GiB | Passed | 3/3 |
| 25889136 Insert-only original | turin11 | 49:53 | 29.92 GiB | Passed | 6/9, PBS Exit 1 |

### Shift

All raw and tie-excluded known-answer panels scored 1.000. Both E1 and E1R
returned all 30 gold IDs for batch 2 IDS validation query 14, the query
that previously failed due to duplicate vectors. The query is still
classified as an exact tie. The tie order applies to the untimed checks.
Timed ANN queries retain distance-only ordering.

| Batch | Live vectors | E1 MQ R@30 at 50K | E1R MQ R@30 at 50K | E1 scores at 0.90 | E1R scores at 0.90 |
|---:|---:|---:|---:|---:|---:|
| 0 | 45,025 | 100.00% | 99.90% | 28,065 | 21,492 |
| 1 | 90,050 | 96.25% | 98.13% | 35,421 | 30,647 |
| 2 | 135,076 | 92.92% | 96.35% | 42,960 | 36,473 |

Each arm published 27 times. E1 reused the occupied router 23 times.
E1R retrained on those 23 occasions. Trainer wall time summed to 9.49 s
for E1 and 81.73 s for E1R. Publication maintenance summed to 36.38 s
and 162.34 s. At batch 2 retraining used 15.1% fewer scores on MQ and
34.6% fewer on IDS at matched recall. It used 5.2% more on OOD. The first
50K point covers the whole first snapshot. These early validation
panels do not decide H5 or identify the cause of the differences.

### Insert-only

| Batch | Live vectors | E1 scores at 0.90 | IVFFlat estimated mean ms at 0.90 | Default HNSW R@30 at ef=40 | HNSW m=4 estimated mean ms at 0.90 |
|---:|---:|---:|---:|---:|---:|
| 0 | 100,000 | 14,761 | 3.279 | 97.19% | 0.663 |
| 1 | 145,000 | 11,664 | 5.040 | 96.77% | 1.289 |
| 2 | 190,000 | 11,391 | 7.672 | 96.56% | 1.667 |

Default HNSW is above the target across its tested grid, so its 0.90
crossing remains left-censored. The m=4 arm brackets the target in
all snapshots and reaches 95.5–96.9% at ef=1000. It is a distinct graph
configuration. Each latency estimate uses linear interpolation within
its own run. The m=4 job ran on a different node from the original
Insert-only job, so comparing their latencies directly would confound
configuration with host. Primary comparison needs fresh same-node
measurements with the final arms fixed. The evidence JSON retains the
p50 and p95 at the 50K or lowest measured effort alongside the recall
grid and matched-target estimates.

### Constant-R

All six exact and exhaustive known-answer panels scored 1.000. Each
snapshot had 100,000 live vectors with matching live-ID hashes. E1
published 38 times and reused occupied routers 33 times. Estimated work
at the target was **14,761 / 8,912 / 6,515 scores**. After the first
deletes the nominal 50K budget yielded about 35K actual scores, so
nominal effort would misstate work here. The index grew from 395,378,688
to 788,692,992 bytes. This pilot used explicit index-cleanup VACUUM and
had no corresponding no-VACUUM arm.

### Primary readiness

The validation pipeline passed. The primary design still requires
review and freeze. The Shift server ran for 9:30 during the 37:53 PBS
run. Keeping all three panels and both arms while going from three
32-query snapshots to 20 snapshots of 1,000 queries raises timed Shift
rows from 7,488 to 1,560,000, plus untimed queries. Early runtime alone
does not establish that the full workload fits 24 hours. Price the
confirmatory MQ run separately and check late-snapshot costs before
approving a resource envelope. For Insert-only, decide whether to keep
default HNSW as a measured curve with a left-censored crossing and
include m=4 as a separate arm. No primary job was submitted.

## Late Shift timing pilot

The author approved one timing pilot before primary review. Job
[25897055](https://my.metacentrum.cz/jobs/25897055.pbs-m1.metacentrum.cz) was queued in `q_4h` at submission. It runs both E1 and E1R through all 20 Shift batches, queries only batch 19 on `mq_val`, and includes one paired exact/exhaustive check per arm. It uses the 17-setting grid through 320K. The immutable stage, checksums, and resource request are recorded in the [runtime evidence JSON](../../../native/dli/experiments/r3_runtime_evidence.json).

The job completed on Alfrid2 (AMD EPYC 9554) with PBS exit 0 in **1:04:38**. PBS reported 1:39:30 CPU time and 52.42 GiB peak memory against the 64 GiB request. Both completion markers were present. All 18 checksums matched on MetaCentrum and again in the local `2026-11-23-pg-r3` archive. The deployment manifest matched the submission record. The regenerated and Qdrant reference plan agreed on scenario, seed, rows, metadata, gold rule, batch records and the filename-to-hash map. Rerunning the validator reproduced the archived JSON exactly.

### Batch 19 results

Both arms ingested all 20 batches and ended with 900,508 live vectors. All 40 live-ID ledgers matched the reference. Each arm captured 544 timed rows (32 MQ validation queries × 17 budgets) and passed both diagnostic exact and exhaustive checks on query 0, with 30/30 gold IDs and zero ties excluded. Exact used a sequential scan and sort. The exhaustive path used `temporal_idx` plus incremental sort. All 34 representative timed-setting plans used `temporal_idx`. Both curves bracketed 0.90.

| Measure | E1 router reuse | E1R retraining |
|---|---:|---:|
| R@30 at nominal 50K | 81.25% | 97.29% |
| Mean vectors scored at 50K | 57,012 | 50,996 |
| Server p50 / p95 at 50K | 50.82 / 68.08 ms | 47.13 / 57.27 ms |
| Mean vectors scored at R@30 = 0.90, interpolated | 83,176 | 21,132 |
| Ingestion and maintenance, all batches | 395.86 s | 1,747.31 s |
| Occupied-router reuses / retrains | 160 / 0 | 0 / 160 |
| Final index bytes | 3,466,911,744 | 3,533,062,144 |
| Cumulative batch WAL bytes | 17,610,685,520 | 17,788,508,888 |

At 50K, E1R gained 16.04 percentage points. At matched 0.90 recall, it scored an estimated 74.6% fewer vectors. The crossing used the 56K–80K budgets for E1 and 14K–20K for E1R. Ingestion and maintenance took 4.41× as long with retraining. These results quantify the search-versus-maintenance trade-off on the last validation snapshot. R3a still needs the complete MQ test series, equivalence still needs the paired Qdrant test rows, and the bucket-imbalance analysis still needs the R3b export. The one-query full-search gate and 32-query latency quantiles describe this pilot's scope.

### What the pilot changes for walltime

Both arms together spent 80.92 s in timed server queries, 76.54 s in untimed traces and 2.80 s on the paired exact/full checks. Capture took 222.22 s wall time, which already includes these components. The remaining 3,655.78 s of PBS walltime covers ingestion, maintenance, staging, plan regeneration, validation and other non-capture work. The projection charges that entire amount to every window, even windows with shorter ingestion prefixes.

For each projected batch, scale the 219.43 s of capture excluding known answers by 1,032/32 (1,000 test plus 32 validation queries), then budget the measured 2.80 s per query for exact plus exhaustive checks on both arms. Multiply the resulting total job time by 1.20. This uses final-snapshot costs throughout, with the single known-answer query as a noisy cost estimate. IDS and OOD costs use MQ as a proxy.

| Batches per Shift job | Projected hours with headroom | Decision against 20 h |
|---:|---:|---|
| 20 | 67.64 | Split |
| 6 | 21.14 | Exceeds limit |
| 5 | 17.82 | Fits the model |

The proposed Shift split is **0–4, 5–9, 10–14 and 15–19 per panel**. This yields four confirmatory MQ jobs and eight descriptive IDS/OOD jobs. Each window replays the full required prefix and keeps E1 and E1R on the same node. The five-batch jobs leave about 26% of a 24-hour walltime allocation unused after applying the 20% contingency. The pilot therefore does not establish the approved 30% headroom for a fixed-centroid IVFFlat arm.

The Insert-only and Constant-R archives provide earlier-snapshot evidence. The original Insert-only run exited 1 because the default HNSW curve was already above 0.90 at its cheapest tested point. The separate m=4 pilot bracketed the target and passed. The first-point rule retains the default as the main control and reports its cheapest valid above-target point as a latency upper bound. The original and m=4 pilots ran on different hosts, so primary timing requires both graphs and the other arms in one job per window. Constant-R passed at 100K live vectors with the current VACUUM policy and remains descriptive. Late Insert-only pgvector query and maintenance costs and full-panel Constant-R capture costs remain unmeasured. These workloads still need supported end-to-end walltime projections before submission.
