# A13-PG at 100M: protocol draft

**DRAFT of 17 December 2026, design completed on 19 December, for the author. Not frozen. No 100M job may be submitted from it.** It becomes the protocol only when the
author approves it and the final version is committed. No 100M value exists for PostgreSQL. A13-Qdrant recall, work and latency have not
been read for this draft. Costs come from [TRIAL_RESULTS_2026-12-17.md](TRIAL_RESULTS_2026-12-17.md).

## 1. Question
Do the comparisons of the 1M studies hold in PostgreSQL when the collection grows from 10M to 100M rows? Each comparison is made inside
PostgreSQL. Ratios are placed next to Qdrant's A13 descriptively; no test is made across engines.

## 2. Data and stream
Corpus `corpus-100m.f16` and plan `W1-100M`, both as used by Qdrant: 10M rows, then 20 batches of 4.5M in corpus order, insert only.
Evaluation at batches 0, 5, 10, 15 and 20; the estimator uses 5, 10, 15 and 20, batch 0 is the baseline. 1,000 test and 1,000 validation
queries of the plan. The live-set hash must equal the plan's hash at every batch.

## 3. Arms

| Arm | Setting | Role |
|---|---|---|
| E1 | Buffer 10,000, arity 10, page reuse on | Confirmatory |
| DLI-best | As E1, with consolidation, live counts and proportional allocation | Confirmatory |
| HNSW | m = 16, pgvector's construction default, 16 insert connections | Confirmatory |
| IVF/5 | 10,000 lists, rebuilt before each evaluation | Confirmatory |
| CLI | At most 10,240 rows per bucket, one maintenance per batch, model kept in memory | Confirmatory |
| C-CLI | As CLI, with centroids | **Proposed: not run at 100M** (section 9) |

All arms use one build, 4 training threads (the released value) and `shared_buffers` 16 GB.

## 4. Comparisons

| Family | Comparisons | Size | Rule |
|---|---|---|---|
| PG-A13-A | DLI-best against E1, work | 1 | A: ratio ≤ 0.90 and upper 95% bound < 1 |
| PG-A13-B | DLI-best against HNSW and IVF/5, work and latency | 4 | B: better < 0.95, worse > 1.05, equivalent inside, else inconclusive |
| PG-A13-CLI | CLI against E1, DLI-best, IVF/5 and HNSW, work | 4 | B |
| Exploratory | CLI latency against each arm; growth of work from batch 0 to 20 | – | Interval only |

Family sizes do not change if an arm is not completed; its comparisons are reported as "not run". Estimator as in Task 4.3: W at the first
crossing of recall 0.90, 10,000 paired resamples over queries, seed 20261204 restarted per comparison, the upper-bound rule and the 80%
attainment rule. Latency is the server time at the same grid point, one client, warm (second of two passes).

## 5. Grids and the pilot rule
Grids, windows and settings are in [`scale100m.json`](scale100m.json): the grids of `rehearsal.json`, plus 10,000 probes for IVF/5. The whole grid is not affordable for IVF/5 (about 12 s per query at 10M,
about ten times more at 100M). So at each evaluated batch the driver first runs the first 100 **validation** queries from the smallest grid
point upwards, and stops three points after the first one with mean recall ≥ 0.90. The 1,000 test queries then use the grid points from the
smallest to that stop. The driver applies the rule by itself and records it; nobody changes a grid after seeing a value. If no point reaches
0.90, all points are used.

## 6. Exact answers
One separate job computes the exact top 30 and the tie sets over the stored Float16 rows at the five batches, for the 1,000 test queries and the
100 validation queries that the rule of section 5 uses, and writes hashes. The hashes are sealed into the arms' stage before any arm starts. All arms read the same file. Tie width 768·2⁻²⁴, as before. In every arm and at every evaluated batch, 2 queries are checked by a
full SQL scan.

## 7. Gates
1. Table IDs equal the plan's live set after every batch; count and hash are compared with `plan.json` of `W1-100M` before each window. The index holds every row at each evaluated batch (DLI census, CLI membership).
2. Two full searches per evaluated batch score exactly the live set and return the exact top 30 within ties (IVF/5: at least 29).
   This is a real full search, so the 2,000,000 budget is never used as one (Qdrant's A13.16). HNSW has no full search; stated as such.
3. Named index plan at every grid point, and complete work accounting.
4. Saved and restored archives have equal SHA-256, and ten queries answer the same before the stop and after the resume.
5. Two independent analyzers agree to 1e-9 relative with identical decisions before any value is released.

## 8. Jobs and cost estimates
Four windows per arm, one after the other: batches 0–5, 6–10, 11–15, 16–20. Each job: **16 CPUs, 384 GB, 800 GB local SSD**. This is above
the normal 8 CPUs and 96 GB and needs the author's approval, as in Qdrant's A13. All arms on cluster `adan` (48 nodes, EPYC 9554, 756 GB;
8 nodes fitted on 17 December, 21:28), so that latency is compared on one processor model.

| Arm | Maintenance, all 100M | Evaluation | Basis and main uncertainty |
|---|---|---|---|
| E1 | about 9–14 h (*18 December*; before: 23 h) | about 5–10 h | Time model fitted to the [10M check](CHECK_10M_RESULTS_2026-12-18.md); the cost with 10,000 buckets is unmeasured. Peak memory about 210 GB |
| DLI-best | about 12–18 h (*18 December*; before: 30 h) | about 7–12 h | E1 × 1.3 from the trial; not measured with the new code at 10M |
| HNSW | 15–30 h | under 2 h | 0.56 ms per row at 10M with 8 connections; growth with size is unknown |
| IVF/5 | about 13 h for five builds | about 5–10 h | 10M build 0.9 h; clustering assumed constant, assignment linear |
| CLI | about 20 h (not reduced: the check's second step was slower) | about 10–15 h | Table hashing 8 h, reassignment after splits 8 h. A full reclustering would cost more |

No window may be planned above 12 h; the request is 1.5 times the plan, at most 22 h. After an arm's first window, its remaining windows are sized
again from measured times, with a dated note. Saved states go to brno2 and plzen1, up to about 500 GB each. Each window deletes the previous
state of its own arm only after its new state is saved and verified; the approval of this protocol includes that deletion.

## 9. Why C-CLI is proposed out
It appears only in exploratory comparisons in Qdrant's A13, so no decision is lost. At 100M it would have about 18,000 centroids: 3.6 ms
per row even with the faster loop, and about 100M reassignments after splits on one connection, so about 50 h of maintenance for that part alone
(about 120 h with the present loop). Its 10M trial result stays a cost measurement.

## 10. Work before the first 100M job
1. The side-by-side routing loop in the index code. It must return bit-identical scores; native, crash and resume suites are repeated.
2. Training threads set to 4, and a test that training does not stall next to a busy server.
3. The pilot rule, the shared exact answers and 16 connections in the driver, with tests.
4. A new cluster build and the resume gate, then one 10M check of E1 and CLI to confirm the faster costs.

### Status on 18 December 2026, 01:55 (local tests; nothing submitted)
- Items 1–3 are written. Routing: E1, DLI-best, CLI and C-CLI reproduce all 72 rows of the previous build exactly. The
  compiled loop multiplies and adds separately; the only fused multiply-adds in the library are pgvector's own, as before.
- Training threads 4: `tests/a13_thread_stall.py` passes with 4 threads (0.36 s alone, 0.38 s next to a busy process) and
  fails with 8 (0.39 s and 54 s), as intended.
- Shared exact answers (`tools/pg_a13_gold.py`, job `JOB=gold`): E1 reading them gives the same rows as computing its own.
- Grid-limit rule: five unit tests; on real rows it recorded each point and kept the whole grid where the rule required it.
- 259 unit tests (14 skipped), 41 of 41 native tests, the seven crash-injection suites, and the resume test of all six arms pass.
- DLI-best, 3.5M rows on this computer, old build with 8 training threads against the new build with 4: routing 922 s →
  319 s (2.9 times faster), all maintenance 1,773 s → 1,142 s. The trained models differ, as expected when the number of
  training threads changes; with equal models the routing is bit-identical (above). 4 threads is the released setting.
- Item 4 (cluster build, resume gate, 10M check of E1 and CLI) waits for the author's approval.

## 11. Stop rules
- A window that cannot end by **31 December** is not submitted, and its arm is reported as not completed.
- Only a confirmed walltime cut may be replaced, after a dated note. Any other failure is reported to the author before a rerun.
- Order of priority if machines are scarce: E1, DLI-best, HNSW, IVF/5, CLI.
- An arm that stops at batch 10 or 15 is described up to there, without a decision. No estimator is changed to fit fewer batches.
- If E1 or DLI-best cannot finish, the 100M study stops, and the author decides whether a 10M-scale study replaces it.

## 12. Decisions for the author

**Approved by the author on 18 December 2026, about 01:20:** all five points below, and the faster routing code of section 10.1.
The protocol is still not frozen: the 10M check of section 10.4 and the first 100M job each need a further explicit approval.
1. Leave C-CLI out at 100M.
2. Accept 16 CPUs, 384 GB and 800 GB per job on `adan`.
3. Accept the automatic pilot rule of section 5.
4. Accept the deletion of superseded own saved states.
5. Accept 31 December as the last day.

### Prepared for the 10M check (not submitted)
`check10m.json`: the trial design of 17 December, E1 and CLI only, with 4 training threads. Same stream, queries, grids and
job size as the trial, so its costs compare directly. It runs only after the author's approval and a new cluster build.

**Approved by the author on 18 December 2026, after 16:10:** the cluster build, the gate, and the 10M runs of E1 and CLI. No 100M job
is included. Before submission, the stall test was added to the gate (4 threads on the job's 8 CPUs), and it now pins itself to CPUs
that the job owns instead of CPUs 0 to 7. The two runs start only if the gate passes. Stage file `rehearsal.json` is `check10m.json`.

### The 10M check passed, 18 December 2026, 19:24
[Results](CHECK_10M_RESULTS_2026-12-18.md). The last item of section 10 is done. Still open before a 100M job: the 100M design file (windows,
grids, shared answers), local copies of the corpus rows that a window needs (proposed, because network reading varied about fivefold), the
freeze of this protocol, and the author's approval of the jobs.

## 13. Job design, 19 December 2026
Job script `tools/pg_a13_scale.pbs`, design `scale100m.json`, one window per job.

| Step | What happens | What stops the job |
|---|---|---|
| 1 | The previous window's output and its completion marker are checked | A changed file, another arm, or no marker |
| 2 | The rows that this window reads are copied to local disk: its new rows, for CLI all live rows. Other rows are holes that read as zero vectors | The driver and the trainer reject zero vectors |
| 3 | The previous state is restored | Another SHA-256, or ten queries that answer differently |
| 4 | Batches, grid rule, evaluation | Any gate of section 7 |
| 5 | The new state is saved and read back | Another SHA-256 |
| 6 | Only then is the previous state of the same arm deleted and the completion marker written | – |

- **State of the last window is not saved.** The state after batch 15 stays until the author decides.
- **Server settings** beyond the trial: `max_worker_processes` 24 and `max_parallel_workers` 16. Index builds could use only 8 workers before.
- **Network reading** no longer happens during a measured step, except copying at the start.

| E1 window | Batches | Maintenance, model | Longest step | Largest merge |
|---|---|---|---|---|
| a | 0–5 | 2.7–3.8 h | 0.9–1.4 h | 22M rows |
| b | 6–10 | 2.3–3.9 h | 0.5–1.0 h | 55M rows |
| c | 11–15 | 2.0–3.0 h | 0.5–1.0 h | 77M rows |
| d | 16–20 | 2.0–3.1 h | 0.5–1.1 h | 99M rows |

**Walltime.** The exact-answer job and each arm's first window request 22 h, the approved maximum, because 10,000 buckets, the 100M evaluations and HNSW inserts are
unmeasured. Later windows are sized from the first one, with a dated note. **Order:** exact answers, then window a of all arms in parallel, then b, c and d of each arm.

**Storage.** States are estimated at up to about 370 GB (E1, DLI-best), 290 GB (HNSW), 250 GB (IVF/5) and 130 GB (CLI) after batch 15. An arm briefly holds
two. Free quota on brno2 and plzen1 must be confirmed before the first job.

### A limit found in the code
A CLI search kept its candidates in an array of at most 1 GB, 67 million rows. The full search of gate 2 would have failed at batches 15 and 20
(77.5M and 100M rows). The array may now be larger. Answers and work do not change. The arrays of a DLI merge hold one bucket each, and the list
of retired pages allows 33.5M pages where about 17.6M are expected; both stay as they are.

**This change needs one more cluster build and gate** before the first 100M job; nothing else in the index code changed since build 26616136.

### Local checks of the job design, 19 December 2026
- **The real job script, end to end** on 130,000 real rows: exact answers, then all four windows of all five arms (20 jobs). Every gate
  passed, each state was saved, read back, restored and deleted only after its successor was verified.
- **Cases that must fail, do:** a damaged saved state, another arm's state, a skipped window, and a plan with another live-set hash. No
  completion marker was written and no saved state was deleted.
- **The real `plan.json`** equals the driver's stream at all 21 batches. The first version of this check expected a field that the plan does not have and
  would have stopped every job; found by running it on the real file.
- **`native/cli/tests/large_scan.py`, 70 million rows:** the previous build stops with "CLI candidate array exceeds the memory limit"; the new build
  scores every row and returns the same 30 distances as a sequential scan.
- **Repeated on the new code:** 265 unit tests (14 skipped), 41 of 41 native tests, the seven crash-injection suites, and the resume test of all six arms. All pass.
