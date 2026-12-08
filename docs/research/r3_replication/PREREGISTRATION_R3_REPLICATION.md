# R3 preregistration — PostgreSQL replication of Qdrant Phase 3

> Paths: `$ROOT` is the MetaCentrum research storage root (the absolute path with the account name was replaced on
> 8 December 2026 for privacy; no protocol text changed).

**Status: FROZEN at 2026-11-24 10:18:41 UTC.** The author approved the scientific rules on
2026-11-23 and approved §7 as written, including all proposed windows and
the Shift IVFFlat exclusion, in the 2026-11-24 standing authorization.
Only validation data existed at freeze. Later changes require a dated
amendment that states whether primary data existed.

## 1. Scope and provenance

Qdrant is the thesis benchmark engine. R3 tests external validity in PostgreSQL with
native temporal DLI and pgvector controls. DLI-S is Sommerová's temporal hierarchy:
E1 uses a 5,000-row buffer, arity 10, a^i buckets at one-based level i, occupied-router
reuse and `mdn_code` ordering. E1R changes the occupied-router decision to retraining.
DLI-F is Forgáč's class-incremental method. CLI is Jakubík's Continually Learned Index.
R3 evaluates DLI-S and the stated pgvector controls.

The Windows `feature/native-dli` checkout and GitHub matched at
`43d643a87bdd335c3d71c16a00875c615f569a13` before this draft. The separate WSL checkout
was at `d8d4bc7`. Build from a fresh WSL staging copy of the reviewed source and
normalize script line endings there. No native delta from `43d643a` was present at
inspection, so the [correctness gate](../architecture/POSTGRESQL_CORRECTNESS_GATE_2026-11.md) runners
were not rerun. Rerun them if native code changes. Archive hashes of the actual R3
binary, source, runtime, dependencies, inputs and execution scripts before any run.
The archived 10M quality-stage `vector.so` hash was independently checked as
`ec88687c6738d3cd9f48215ebf82b109122081d6c195b74a247396834ba57631`.
That hash identifies prior evidence. A separately staged R3 binary must have its own
record and must exclude debug fault hooks.

Qdrant reference `research/dli-emma-path-20261120` was read at
`edf36eb8ac7d834330d3f338f7f34d1a39a73177`. Copy its scripts into PostgreSQL staging
with revision and hashes. Keep the original scripts intact and record any adaptation.

| Reference file in Qdrant `research/dli/emma_path/` | SHA-256 at inspected commit |
|---|---|
| `phase3_plan.py` | `b6d46be1d646a41e8a16849fa10c461f70dd908739a6a3db34d082eb5408bec4` |
| `analyze_phase3.py` | `6a0861dbd4ec46f623e455cf7a7dbcba530de66918a87ce77a3aab6fcab170e4` |

The prior [10M quality run](../DLI_10M_QUALITY_RESULTS.md) established a 2.35× matched-recall
work penalty over the matched static baseline (95% CI [1.88, 3.19]). Qdrant's
`MULTILEVEL_DIAGNOSIS.md` associates that gap with coarse buckets using an oracle-cost
decomposition. R3 studies the Shift imbalance signal. Its observational measurements
cannot assign the entire gap to imbalance or independently determine how much comes
from bucket ranking.

## 2. Input parity and gold

Use the first 1,000,000 rows of the SISAP23 CLIP-768 Float16 corpus at
`$ROOT/results/sisap23-matched-final-20261028-01/corpus.f16le`.
Verify the full corpus SHA-256 in-job
`f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5`.
Generate the three primary plans with seed 20261121, planner argument `--batches 20`
and 1,000 test queries. Pin the archived Float32 input queries for uniform workloads.
Record the NumPy, BLAS and thread environment, as hash parity can depend on it.

The plan root is
`$ROOT/dli-emma-path-20261120/results/`,
under `phase3-primary-<scenario>-<job>.pbs-m1.metacentrum.cz/plans/<scenario>/plan.json`.
The following archived manifests were read and hashed during drafting.

| Scenario | Job | Batch records | Payload files | Archived plan SHA-256 |
|---|---:|---:|---:|---|
| Shift | 25859944 | 20 (0–19) | 205 | `32395bddbc1f20741a75ed78f6c535d6bc04fdec12702e0175ac374fc2079760` |
| Insert-only | 25859945 | 21 (initial + 20) | 130 | `e0c90ac4bbce99ecb854f285f01c790d63d9a82433352dc34773e95584cd2ea2` |
| Constant-R | 25859940 | 21 (initial + 20) | 86 | `1c5941b81d8c32bfefcfc7392011b92119f73359b09bef730516415990045513` |

Require exact equality of each regenerated filename-to-hash map and the batch ledger
metadata, and hash the generated payloads against that map. Whole manifest bytes may
differ because input paths are serialized. A mismatch blocks workload parity.
The previously reported Pilot 2 Shift regeneration used seed 20261301 and does not
supply primary-plan parity. The author cancelled Qdrant Insert-only after E1C completed. E1, E1R and E1C
completed. See the provenance correction in §6.

For every table and measured batch, apply planned 1-based inserts and deletes in the
recorded order, publish scheduled maintenance and assert live count and SHA-256 of
sorted little-endian u32 IDs. Do not substitute a count for the hash. Record model
digest, generation, level and training/reuse events per publication.

Shared gold is the planner's top 30 by Float64 cosine using stored source Float16 rows
and the plan's Float32 queries, over that batch's live set, with smaller IDs breaking
ties. PostgreSQL uses its native stored-halfvec scoring. Also record forced sequential
SQL exact results so storage/scoring differences can be distinguished from routing
misses. Preserve raw IDs and both references. Hold the representation fixed across
PostgreSQL arms.

## 3. Estimands and frozen-design proposals

| ID | Workload and arms | Estimand and decision |
|---|---|---|
| R3a, confirmatory | Shift, E1R vs E1 | Equal-weight mean over all 20 batches of paired MQ test Recall@30 difference at B* = 50,000 nominal candidates. Support if Δ ≥ +2 pp and paired 95% CI lower bound > 0. Otherwise inconclusive if the 95% CI half-width exceeds 2 pp, and not supported otherwise. Report training time ratio and realized work for both arms. Qdrant reference +11.44 pp [11.20, 11.68]. |
| R3b, descriptive | Shift, same E1 and E1R snapshots | Report largest / mean physical bucket size by batch and level, including all allocated buckets in the denominator, plus raw max, mean, occupancy and router age. Relate the paired recall gap to the level-2 imbalance where both arms have that level. Report number of eligible batches and correlation as descriptive. Distinguish missing levels from empty buckets. |
| R3c, descriptive | Insert-only, E1 vs IVFFlat and HNSW | Per-batch warm server-side latency and recall curves on the shared `test` panel. Build both pgvector indexes after the archived batch-0 load (100,000 rows); maintain by ordinary inserts with IVFFlat centroids fixed. Use separate equivalent tables and verify the actual named index scan for each setting. Compare E1 work against Qdrant E1 on the same `test` panel. |
| R3d, optional descriptive | Constant-R, E1 | Per-batch recall and realized work on `test`; report dead TIDs, VACUUM choices and effects where observable. Use a frozen maintenance policy and label any alternative separately. PostgreSQL MVCC visibility, pruning and TID reuse differ from Qdrant soft deletes. No delete-equivalence claim. |

Use the fixed 50K nominal budget for R3a because it reproduces H5. For efficiency
comparisons, the primary metric is vectors actually scored at mean R@30 = 0.90.
E1 work includes learned and buffer scores. Cross-engine comparisons pair by scenario,
batch, panel and query identity on shared budgets 1K, 2K, 3.5K, 5K, 7K, 10K, 14K,
20K, 28K, 40K, 50K, 56K and 80K, with Qdrant policy `mdn_code`. Keep work units
visible and report differences due to the engines' independently trained routers and
query representation. Match the Qdrant report by interpolating linearly in realized
mean work between the adjacent measured settings at the first upward crossing.
Exact equality at a measured setting uses that point. Record left-censored or
unreachable targets explicitly and report the jointly eligible batch count.
No extrapolation. Preserve measured curves and report whether paired bootstrap
resamples lose their brackets, including how many. Treat sparsely bracketed ratios as
descriptive and report their scope.

For each batch and contrast, resample query indices jointly across arms and grid
points within the batch, 10,000 times with seed 20261121. Use equal batch weights for
the H5 replication. Report that these CIs measure query sampling under the specified
scheme on this stream, not variance across seeds, nodes or training runs. MQ repeats
the same query panel, so include a sensitivity CI resampling the same MQ query indices
across batches. Verify the ported analysis with known-answer fixtures covering paired
differences, the crossing and unbracketed endpoints.

**Proposed equivalence rule for review:** ±2 pp (TOST, 90% CI) for paired PostgreSQL E1
minus Qdrant E1 Recall@30 at B* on the same panel, per batch. Claim equivalence across
all prespecified batches only if each batch passes. Show individual batch intervals,
the equal-weight overall difference as a summary, and any missing grid explicitly.
A wide CI or unavailable pairing is inconclusive. This secondary rule awaits approval.

## 4. Measurement and correctness gates

- Force named ordered plans in isolated transaction/session scope. Inspect plans at
  each batch and setting and verify sequential SQL reference plans. Record default
  planner choice separately. Record timed and untimed traced IDs and check that they
  agree. Require unique live IDs, the expected top-k size and zero silent fallbacks.
- Sweep DLI budgets, IVFFlat probes and HNSW ef_search independently. Propose validation
  sweeps of IVFFlat 1/2/4/8/16/32/64 (bounded by lists) and HNSW 40/80/120/200/400.
  Use validation to set list count, HNSW build parameters and final grid before freeze.
  Keep the research E1/E1R configuration fixed. A Shift fixed-centroid IVFFlat arm is
  optional if the pilot shows enough headroom. REINDEX is a separately approved arm.
- Time only server-side query execution and result capture at a documented common
  boundary, using a warm cache, recorded query order and separate warm-ups. Report
  p50/p95 and curves at measured settings. Use one fixed node for a latency contrast.
  Measure work from actual E1 trace counts. Report IVFFlat scored vectors only if the
  instrumentation establishes the scored unit under the tested visibility conditions.
  Otherwise the pgvector comparison uses latency and recall. Record build and maintenance
  time, WAL LSN deltas during isolated phases, relation size, and temporal ownership
  census categories. Report active, protected, reusable and unreachable bytes separately.
- **Proposed full-search gate for review:** require mean Recall@30 ≥ 0.995 for both
  raw and exact-tie-excluded reports, per evaluated validation panel and snapshot.
  The second report excludes only queries with an independently established exact
  rank-30/31 score tie in the shared Float64 gold. Record excluded query IDs, counts
  and both denominators. Classify score precision differences separately. If the raw
  gate fails and tie-excluded passes, stop and return both results for review. Keep
  the threshold and frozen gold unchanged. Any exception needs an explicit dated
  amendment before primary data. Apply the exhaustive known-answer gate to the DLI
  exhaustive path and SQL reference. pgvector ANN grids are measured separately from
  that check.

## 5. Release gates and stopping rule

1. **Review this draft.** No implementation or R3 jobs at this checkpoint.
2. **Local WSL validation after review.** Use a separate approximately 60K plan
   (Shift and Constant-R, 3–4 batches, reduced query panels). Check identical ledgers,
   successful E1/E1R publication, and an actual occupied-level E1R training event with
   model provenance. Ensure plan sequencing exercises an occupied destination.
   Confirm both pgvector sweeps and known-answer analysis tests. Archive failures.
3. **Bounded MetaCentrum pilot after local gates pass.** Use the verified 1M plans,
   score only the first 2–3 snapshots and only `mq_val`, `ids_val`, `ood_val` or
   `val` as applicable. At most 8 CPUs and 4 h walltime per approved pilot job.
   Check plan hashes, per-arm live ledgers, named plans, known-answer scores and grids
   bracketing 0.90 for intended matched-target contrasts. Expand a grid only on
   validation with source and rationale recorded. If the buffer or index floor
   prevents bracketing, report that limitation and return to the author for a design
   decision. Early snapshots do not establish late-stream training cost. Use observed
   build/search rates, publication schedules and explicit slack to project primary
   walltime. A projection over 24 h per job requires a proposed split or a stop.
4. **Pilot report and explicit freeze.** Write `r3_replication/R3_PILOT_RESULTS.md`. Primary
   submission requires author approval of the final design, including the equivalence
   margin, tie rule, arm list and frozen grids. Stop on parity, correctness, integrity
   or resource gate failure. Keep failed archives. Use unique `runs/<jobid>/`
   directories, a completion record and SHA-256 manifests. Copy to dated local
   research-results folders and verify after transfer. PBS exit 0 is only one input
   to acceptance.

The PostgreSQL [dynamic protocol](../dli_10m/DYNAMIC_EXPERIMENT_PROTOCOL.md),
[Sommerová fidelity note](../architecture/SOMMEROVA_CODE_FIDELITY.md) and
[engineering audit](../architecture/AUDIT_2026-11-22.md) provide prior implementation context.
Qdrant's frozen Phase 3 preregistration, Shift and Deletes results,
`SHIFT_MECHANISM.md` and `MULTILEVEL_DIAGNOSIS.md` remain historical source evidence.

## 6. Pre-data amendment proposal (23 November 2026) — awaiting freeze

The author authorized the late timing pilot and the following design work.
This section proposes the primary configuration for review. PostgreSQL R3
has used validation queries only. Primary submission and publication require
separate author approval.

### Reference provenance and scope

Qdrant Insert-only job `25859945` was **cancelled by the author after E1C
completed**, using `qdel`. PBS Exit 271 represents SIGTERM (256 + 15).
E1, E1R and E1C each have 21 batch ledger records and a summary. E1C50
could not finish in the remaining walltime. Cancellation explains the
absence of an in-job analysis, `COMPLETE.json` and `SHA256SUMS`. Source:
Qdrant `research/dli-emma-path-20261120` at
`3d53f0ec09d4df0ddeb9a0ff8f6b92024ccdb1a9`,
`research/dli/emma_path/RESULTS_PHASE3_PARTB.md` and `PBS_MANIFEST.json`.
An independent structural check found the E1 ledger matched the plan and
all 273,000 requested test rows were present (21 × 1,000 × 13). SHA-256 of
the raw batch row files concatenated in batch order:
`4d71114a5091b75795b727b3c37295e72c6d98516da0792379400f57613ef643`.

For interpretation, Part B consolidation used a work ratio of 0.841
[0.831, 0.852], short of the preregistered 20% reduction. Calibrated
allocation's ratio was 0.929, short of 10%. E1R gained 0.54 pp on
Insert-only and 11.44 pp on Shift MQ. Qdrant froze DLI-best as E1 plus
vacuum, consolidation (rho = 0.25), and calibrated allocation. R3's
learned arms remain E1 and E1R under the original workload allocation;
DLI-best is outside R3. See Qdrant's `DLI_BEST_RULE.md`.

### Panel, target and timing rules

- **Shift:** MQ is confirmatory for R3a. IDS and OOD are descriptive.
  Run one same-node job per panel with both E1 and E1R. If projected
  walltime exceeds about 20 hours including headroom, split that panel
  into contiguous evaluation windows. Each job must reproduce the
  full preceding ingestion prefix. Combine all 20 ordered snapshots once
  for the preregistered estimand. Preserve same-job latency pairing.
- **Extended E1/E1R grid:** append 113K, 160K, 226K and 320K to the
  original 13 settings. Qdrant E1 Shift MQ at 50K fell to about
  0.59–0.66 in batches 6–10. Keep 50K for R3a. Flag 0.90 not attained
  where the extended grid does not reach it. Preserve the original 13
  settings as the Phase 3 cross-engine pairing grid unless matching
  extended observations and all pairing keys are verified separately.
- **R3b:** report max bucket size divided by mean bucket size for every
  occupied learned level and batch, including zero-size allocated buckets
  in the mean denominator. Capture occupied-level router identity, sizes,
  and the number of buckets the budget buys. The Qdrant level-2 contrast
  (roughly 10–16× under reuse vs roughly 2× under retraining) is an
  exploratory reference. The current R3 driver reports publication
  identities and index census; it needs a verified per-bucket read-only
  export before collecting R3b primary evidence. Correlation is descriptive.
- **Insert-only:** default HNSW stays the main baseline. Include ef=30
  as the lowest proposed effort and retain the original grid. Require 30
  unique live results at any eligible setting. Where the first valid
  setting already exceeds 0.90, report that achieved recall and its measured
  latency as the **first-point upper bound** on the latency required to
  meet the target. Label it as a feasible measured point, with no
  interpolation below the tested range. The m=4, ef_construction=64
  graph is a separate sensitivity arm. Run E1, IVFFlat and both HNSW
  configurations in one job per evaluation window on one node.
- **Constant-R:** report as descriptive. Currently E1 uses index-cleanup
  VACUUM. An E1 counterpart without index-cleanup VACUUM may be added
  if its cost and correctness can be demonstrated before freeze. Until
  then the proposed primary arm is the measured VACUUM policy only,
  and the VACUUM effect is not isolated.
- **Latencies:** use the same warm-cache protocol for all compared arms
  on the same node and in the same job. Report within-job timing only.
  Use vectors actually scored as the portable work metric where available.
- **Ties:** record the pre-primary deterministic secondary ID ordering
  in untimed SQL exact and exhaustive DLI checks. Verify the named DLI
  plan and scored count. Keep the raw and exact rank-30-tie-excluded
  0.995 thresholds. Timed ANN ordering remains unchanged.

### Proposed equivalence margin and precision

Recommend **±2 pp, paired TOST with a 90% interval**, on PostgreSQL E1
minus Qdrant E1 R@30 at 50K, per batch. Pair identical query IDs and
plan bytes. Claim across-stream equivalence only if every prespecified
batch qualifies. This is distinct from R3a's within-PostgreSQL H5
contrast. Benchmarks that use different panels cannot be paired.

Paired `mq_val` against `mq_val` at 50K on the first three Shift batches
gives the following validation-only precision check.

| Batch | Pairs | Difference (pp) | SD of per-query differences (pp) | Projected 90% half-width at n=1,000 (pp) |
|---:|---:|---:|---:|---:|
| 0 | 32 | +0.3125 | 0.9871 | 0.0514 |
| 1 | 32 | -0.5208 | 5.8112 | 0.3023 |
| 2 | 32 | +0.7292 | 13.7237 | 0.7139 |

The projected half-width is 1.645 × pilot SD / sqrt(1,000). It informs
precision only. It does not predict the size or variation of later
differences. ±2 pp matches the preexisting Shift practical-effect scale
and is not tuned to the pilot differences. The author chooses the margin.

### Runtime gate

The single authorized timing pilot uses the verified 1M Shift plan, seed
20261121, ingests all 20 batches in both arms, and queries only batch 19
on the 32-query `mq_val` panel with the extended grid. It makes one paired
exact/full DLI check on the same non-tied query in both arms. It records
server query time, trace time, capture wall time and all ingestion ledgers.
The known-answer check is diagnostic at one query. No test queries are run.

The [runtime JSON](../../../native/dli/experiments/r3_runtime_evidence.json)
records measured inputs and the submission. Use the measured late query,
trace, exact/full and ingestion timings to price each Shift panel. Use
earlier same-job control timings to price Insert-only, with the late DLI
cost as a sensitivity envelope and explicit uncertainty for late pgvector
costs. Use Constant-R pilot rates for the fixed 100K live population,
with separate build/VACUUM allowance. Keep the rough target at 20 hours
with headroom below the 24-hour queue. The 2.4 h early MQ estimate covers
only timed queries on the old grid; it is not a walltime projection.

## 7. Freeze checklist and submission gate (2026-11-24, pre-data)

**Approved 2026-11-24.** This section records the operative design where
earlier proposal language differs. Standing authorization requires the
local R3b gate before any primary submission, followed by Shift MQ,
Insert-only, then Shift IDS/OOD and Constant-R. It permits a maximum of
six author jobs queued or running, with at most 8 CPUs, 192 GiB memory,
400 GiB scratch and 24 hours per job. A correctness, parity, integrity
or resource failure stops the affected workload. One retry is allowed
for diagnosed and recorded infrastructure failures. A second failure or
a design change requires author review.

| Decision | Proposed freeze value and consequence | Approval record |
|---|---|---|
| R3a | Shift MQ test, E1R minus E1 at 50K, all 20 batches equally weighted, paired bootstrap (10,000 resamples, seed 20261121), plus same-query-index MQ sensitivity. Support requires gain ≥2 pp and 95% lower bound >0. Otherwise a half-width >2 pp is inconclusive and the remaining outcomes are unsupported. IDS/OOD are descriptive. | Author instruction, 2026-11-23 |
| Secondary equivalence | Paired TOST at ±2 pp with a 90% interval, PostgreSQL E1 minus Qdrant E1 at 50K on identical panel and query IDs. Decide each batch separately. Claim stream equivalence only if every prespecified batch passes. | Author instruction, 2026-11-23 |
| Exact cutoff ties | Keep deterministic secondary ID ordering for untimed checks and the 0.995 raw and tie-excluded gates. An otherwise failing raw gate may proceed only when the raw-gate failure is attributable solely to independently established Float64 rank-30/31 ties and the tie-excluded gate passes. Record query IDs and both denominators. Other known-answer failures stop job analysis. | Author instruction, 2026-11-23 |
| Shift arms | E1 and E1R together for each window. Exclude fixed-centroid IVFFlat. The late pilot leaves about 26% of a 24 h allocation, below the approved 30% requirement. | E1/E1R and rule approved. Confirm the measured exclusion at package review. |
| Insert-only arms | E1, IVFFlat with 100 lists and probes 1/2/4/8/16/32/64, default HNSW with m=16 and ef_construction=64 and ef_search 30/40/80/120/200/400, plus separate m=4, ef_construction=64 HNSW sensitivity at ef_search 30/40/60/80/120/200/400/800/1000. Build pgvector controls at batch 0. Keep both graphs and all other arms together per window. | Author instruction, 2026-11-23. Default ef=30 still needs runner verification of 30 distinct live results. |
| First-point rule | If the cheapest valid HNSW setting already exceeds 90% recall, its latency is an observed upper bound for meeting the target. Report its achieved recall. For budgets that never attain the target, report “not attained”. | Author instruction, 2026-11-23 |
| Constant-R | Descriptive E1 using the current index-cleanup VACUUM policy. No causal VACUUM-effect estimate is available from this arm. | Author instruction, 2026-11-23 |
| DLI budgets | 1K/2K/3.5K/5K/7K/10K/14K/20K/28K/40K/50K/56K/80K/113K/160K/226K/320K for the timed curves. Cross-engine pairing uses the first 13 shared settings with Qdrant mdn_code. Never extrapolate. | Author instruction, 2026-11-23 |
| Windows and resource assumptions | Review the projected windows below, with ≤8 CPUs, 64 GiB RAM carried forward from the timing pilot and AMD pinning. Verify scratch and peak memory estimates for the same-window controls before staging. | Package review |
| R3b | Validate the read-only bucket export on the 60K fixture before Shift. The standing authorization requires completion before primary submission. | Export required by the standing authorization. Gate remains open. |

### Full-workload walltime projections

Each estimate includes 1,000 test and 32 validation queries, warm-ups and traces as priced by the late E1 capture proxy, known-answer checks, prefix ingestion and maintenance, and an allowance for staging, plan regeneration and validation. Apply 20% contingency. Insert-only and Constant-R have no late primary-scale capture measurement. The **stress** column adds 50% to modeled maintenance and evaluation before contingency to show sensitivity to underestimation. It is a planning scenario, not a measured bound.

| Workload | Full stream with 20% contingency | Proposed contiguous windows | Maximum window, model / stress |
|---|---:|---|---:|
| Shift, per panel | 67.64 h | 0–4, 5–9, 10–14, 15–19 | 17.82 h / see MQ proxy caveat |
| Insert-only | 55.01 h | 0–5, 6–10, 11–14, 15–17, 18–19, 20 | 13.29 h / 19.68 h |
| Constant-R | 26.89 h | 0–6, 7–13, 14–20 | 9.44 h / 13.90 h |

Each window replays the full required prefix and measures every scheduled batch exactly once. Shift uses final MQ costs for every batch and uses MQ as a proxy for IDS/OOD. The Insert-only projection scales measured batch-2 pgvector costs by live population relative to 190K, floors the ratio at one, and budgets twice the scaled server query cost for the full query path. For maintenance, it charges the measured initial build and insert and scales the maximum subsequent measured batch time by the same population ratio. It also budgets a separate forced exact check per control per query and charges a full-run E1 ingestion proxy to every window. Constant-R uses the late 17-budget E1 capture proxy even at 100K live rows, scales exact/full costs by live population, and budgets the maximum observed initial or VACUUM batch cost for every prefix batch. Fixed non-ingestion and non-capture overhead is 1,512.61 s per job, measured as the PBS residual in the late pilot. These extrapolations need review especially for heap growth under churn and HNSW maintenance beyond 190K. [Inputs and per-window projections](../../../native/dli/experiments/r3_runtime_evidence.json)

Before staging, verify the primary runner preserves panel identities, full-prefix replay, the tie exception, named scans, and archive validation. Stage a fresh release binary without debug hooks from the pushed freeze revision and record source, inputs, scripts and binary hashes. The 2026-11-24 standing authorization covers primary submissions within the limits above. The descriptive 10.12M addendum remains conditional on the 1M Insert-only gates and its own resource check.

## Amendment: Constant-R audited cleanup retry — 2 December 2026

**Author approved, before R3 Constant-R primary data.** After the scheduled
ordinary VACUUM, audit non-tombstoned index postings against the live heap
population. If postings exceed live rows, perform at most one additional
ordinary index-cleanup VACUUM and repeat the audit. Record counts, retry
and duration. A shortage or remaining discrepancy fails the gate before
measurement. Preserve the existing exact, exhaustive, named-plan and
recall gates; do not change the workload, estimands, arms or windows.
No primary window may start until the pre-data correctness gate passes
and the author separately authorizes submission. Cleanup costs are
reported because the added operation can affect latency.
