# PostgreSQL Task 4.3 — proposed protocol

14 December 2026 — See the [primary freeze](primary/FREEZE_2026-12-13.md) and [execution amendment](primary/AMENDMENT_2026-12-14.md).

**Engineering amendment, 5 December 2026 (draft):** D-PG requests `select=S:ncpus=8:mem=96gb:scratch_ssd=100gb:cpu_vendor=amd` with `place=scatter`; this is S × 8 CPUs and S × 96 GiB, within one AMD cluster. No whole-node exclusivity or same-model condition is imposed. Each node records its own CPU model and resolves its own writable `/scratch.ssd/<user>/job_<id>` or `/scratch/local.ssd/<user>/job_<id>` directory. PostgreSQL ports derive from the PBS job number and are checked free on each node. A separate per-node stop script uses `pg_ctl` on the known data directory and waits for shutdown before the job hashes logs or removes staged binaries. This avoids self-matching process-name kills and changing files after checksumming. The author approved the per-node resource reading; the full study protocol still awaits freeze.

**DRAFT — freeze package incomplete; no primary data collected under this protocol.** Author approved the study scope on 4 December 2026. Job durations below are planning ceilings, not measured estimates; the feasibility gates must price and, if needed, split windows before submission. Freeze is a separate author decision. Qdrant A10 is the shared scientific reference, not a claim that the engines have the same physical execution model.

## Author-approved study order and D-PG stop rule — 6 December 2026

The engineering order is **F-PG first, M-PG second, D-PG third**, one engineering track at a time. F-PG's trained-publication and end-to-end shared-plan gates precede M-PG's base-memory and cgroup work; D-PG follows M-PG. This is the author's 6 December 2026 decision, recorded before any Task 4.3 primary data. It does not change any filter cap, work definition, family, decision threshold or frozen Qdrant protocol.

The **D-PG two-node feasibility job must pass by 20 December 2026**. If it has not passed by that date, D-PG is reported as **not completed**, with the cause and the engineering artifacts that exist; no D-PG primary job runs. The thesis then answers the distributed-scale question with Qdrant's A10.3 multi-node study and explicitly identifies the absent PostgreSQL mirror as a limitation. The Task 4.3 results freeze remains approximately **10 January 2027**; it is not extended for D-PG. This schedule and stop rule are author-approved on 6 December 2026. Job submission and the remaining F-PG freeze still require their separate approvals.

## Author-requested memory/distribution engineering and CLI arms — draft scope update

The author requested starting M-PG and D-PG engineering alongside the active F-PG work, and explicitly including **CLI and C-CLI** in the experiments. Engineering preparation may proceed concurrently; the earlier serial engineering order is superseded to that extent. Prepare CLI and C-CLI with b_max=500, the frozen v3 MLP trainer and centroid addendum respectively, shared halfvec vectors/plans/gold and actual per-request work counters. Memory prepares six arms (E1, DLI-best, IVFFlat, HNSW, CLI, C-CLI); distribution prepares DLI-best/HNSW/CLI/C-CLI. Filtering additions require extending the current four-arm rehearsal through native CLI gates before author freeze. Details and unpassed gates are in `task43/TASK43_MEMORY_DISTRIBUTED_CLI_ENGINEERING.md`.

These additions are **not a primary-data freeze**. Extra CLI/C-CLI comparisons and family sizes must be specified and frozen before primary data; existing F-PG and D-PG core families/thresholds are not silently changed. The 20 December D-PG gate and approximately 10 January results freeze remain in force. No new measurements were collected for this update.

## Shared inputs and estimators

Use SISAP23 LAION, W1 and W2 primary plans, seed 20261201, initial state and 20 update batches, 1,000 test queries at each measured snapshot. Verify plan and every consumed file against its manifest. Preserve IDs, ordered updates, live-set hashes and query identity. Shared payload and filtered G1 are the published A10 files; verify stored Float16 representations, query preprocessing and exact ordering before adopting them as PostgreSQL gold. If they differ, retain shared gold as sensitivity and use independently checked stored-halfvec exact filtered G1 as the PostgreSQL correctness reference; disclose both and do not silently substitute either.

Use mean recall@30 under G1 with k_eff=min(30,live matches); exclude k_eff=0 batches and record them. W@0.90 is the first batch-mean crossing, interpolated in actual scored-vector work. Record unreached and first-point upper bounds without extrapolation. Estimate paired comparisons with 10,000 within-batch query resamples, seed 20261204; use ordinary 95% intervals for decisions and fixed-family Bonferroni intervals for context. A2 upper-bound rules apply; work-only against HNSW is not a standalone superiority verdict. Use latency only within the same engine and explicitly record hardware, cache and replay differences. No pooling across workloads.

## Filtering — F-PG

### F-PG ranking and coverage clause, 5 December 2026 — AUTHOR APPROVED

For every approximate arm (E1, DLI-best, HNSW and the separately analysed IVFFlat comparator), use the same materialized candidate cap before payload filtering: `L(s,N_live) = min(N_live, max(1000, ceil(4*30/s)))`, where `s` is the preregistered nominal selectivity, not a value estimated from test queries. Use that formula for independent and correlated panels. The arm's own frozen knob (DLI temporal budget, HNSW `ef_search`, IVFFlat probes) remains separate from `L`; requesting up to `L` candidates does not silently expand that knob. Materialize at most `L` raw candidates from the actual named index scan, retain candidates satisfying the integer payload predicate, then recompute each retained candidate's cosine distance with PostgreSQL's native `halfvec <=>` operator and sort by `(distance, id)` before returning up to 30. The same SQL ranking contract and tie-break apply to all approximate arms. The exact filtered oracle uses a separately verified sequential plan over the complete live filtered population. Its work is not attributed to an ANN arm.

Count **every** vector distance evaluation as work: the index-local score counter, repeated scan scores, and one additional `<=>` evaluation for each candidate reranked after filtering. Predicate comparisons themselves are not vector scores. Retain the index and rerank counts separately and require their sum to equal the per-request reported work; no process-wide or nominal-knob surrogate is accepted. Record the actual returned candidate count, qualifying count, underfill, route/plan choice and whether the executor used an exact path. A planner-selected exact path is labelled exact and counted over its actually scored rows, never relabelled as approximate work. This fixed cap and rerank are frozen across arms and selectivities; no fallback or per-query cap increase is allowed.

On the 100K **validation** rehearsal, require that the independent exact path agrees with the plan's stored-representation filtered G1 and that each arm's registered highest-work check has candidate coverage of every exact top-`k_eff` ID, after applying the fixed `L` cap and before reranking. A failed exact-gold, eligibility, counter, named-plan or highest-work candidate-coverage gate **stops that arm and the F-PG primary submission**. Archive the failing IDs, plans, counts and hashes; do not increase `L`, change a knob grid, silently use exact fallback, or read test-panel results to repair the policy. Any change needs a dated author-approved amendment before new primary data. Lower-budget recall loss and underfill remain measured outcomes once the high-work and integrity gates pass.

The factor 4 and minimum 1,000 are a conservative fixed design informed only by the earlier small filtered fixture, where an opt-in 1,000-candidate overfetch repaired the observed HNSW/IVFFlat rank inversion. They are **not** validation-selected performance settings. The 100K rehearsal measures the cost and can fail this policy; it cannot tune it. The author approved this clause on 5 December 2026 before the 100K rehearsal or any F-PG primary data. The rest of the Task 4.3 protocol still requires a separate freeze.

### F-PG iterative-scan amendment, 6 December 2026 — AUTHOR APPROVED

For **every** F-PG HNSW query, including `s=1`, set `hnsw.iterative_scan=strict_order`, `hnsw.max_scan_tuples=100000`, `hnsw.scan_mem_multiplier=64` and transaction-local `work_mem=4MB`. The last two settings bound the iterative scan to approximately 256 MiB of scan memory; record actual work, memory and any early stop. The largest fixed candidate cap is `L=40000` at `s=0.003` on a live set of at least 40,000 rows, so the fixed tuple-visit ceiling is above it. This ceiling is approximate and does not guarantee 40,000 returned candidates: a search stopped by tuple or memory limits is **underfill**, a measured outcome, never a reason to retry or raise a setting. Keep the arm's `ef_search` grid independent of `L` and record it per request. The 2,000-row pre-data census explains the change: with iterative scan off and `ef_search=80`, HNSW produced only 80 raw candidates under `L=1000` or `1200`; with `strict_order` it filled both caps. At `s<=0.1`, that off setting can structurally underfill the filtered top 30. The off row remains diagnostic and is not an F-PG arm.

For F-PG IVFFlat, set `ivfflat.iterative_scan=relaxed_order` and `ivfflat.max_probes=32768` for every query. pgvector 0.8.7 offers `relaxed_order` as its iterative IVFFlat mode and 32,768 is its compiled list maximum. The arm's registered `ivfflat.probes` is the initial probe count; iterative continuation may scan more lists, up to the fixed maximum, to supply raw candidates under the unchanged `L`. Record actual probes, scored work and any underfill; never claim that the initial probe count bounds all work. PostgreSQL's native `<=>` rerank and `(distance,id)` ordering remain mandatory after the payload predicate, so the relaxed index emission order is not the final ranking contract. These settings are explicit and fixed before the 100K rehearsal; no query-dependent tuning is allowed.

At `s=1`, an arm that fills `L` reranks approximately `L` candidates. Continue reporting the descriptive index-only work ratio beside each confirmatory **total-work** ratio, plus mean rerank count, as required by the 5 December amendment. This amendment changes no candidate cap, selectivity threshold, coverage gate or confirmatory estimand. Its source is pgvector 0.8.7 at pinned revision `f37c13f68b57d2c3472b2214fbcff699d6d34876` (`hnsw.c`, `hnswscan.c`, `ivfflat.c`, `ivfscan.c`, `ivfflat.h`) and the author decision of 6 December 2026. A named-plan and setting audit must confirm these values on the combined release before a 100K rehearsal.

### F-PG gold, HNSW order and coverage-gate amendment, 6 December 2026 — AUTHOR APPROVED

Approved by the author on 6 December 2026 ("yes go with recommended"), before the 100K rehearsal and before any F-PG
test row; only validation panels have been read. Evidence: `../HNSW_DIAGNOSTIC_REHEARSAL_2026-12-06.md` (local engineering
rehearsal, snapshots 0–2); the cluster diagnostic 26337577 (all 21 snapshots) is the evidence of record and is reported
when complete. No cap, factor, threshold, knob grid or confirmatory estimand changes.

1. **PostgreSQL G1 (replaces "the plan's stored-representation filtered G1" for every F-PG recall and gate).** The
   shared plan's G1 is defined on Qdrant's stored representation (rows normalised in float32, then stored as float16);
   PostgreSQL stores the raw `halfvec`, so near rank k the two orders can differ (47 of 2,496 validation queries in
   snapshots 0–2). F-PG uses the same rule in PostgreSQL's own representation: gold = the first `k_eff` live matching
   rows by (`embedding <=> q`, id) from the verified sequential exact plan; tie set = every live matching row with
   `embedding <=> q <= d_k + eps`, `d_k` the `k_eff`-th gold distance and `eps = 768 * 2^-24` (the plan's tolerance).
   `k_eff` and the live filtered population still come from, and are checked against, the shared plan. Agreement of
   PostgreSQL's gold with the shared G1 is recorded per query (`exact_agrees_shared_g1`), descriptive only.
   Implementation: `native/dli/experiments/task43_pg_gold.py`.
2. **HNSW scan order: `relaxed_order`** replaces `strict_order` in the iterative-scan amendment of 6 December; every
   other setting there (`max_scan_tuples`, `scan_mem_multiplier`, `work_mem`) is unchanged. Under narrow and correlated
   filters `strict_order` dropped exact neighbours that `relaxed_order` kept; the exact PostgreSQL rerank after the
   payload predicate makes the index's emission order irrelevant to the final ranking, as for IVFFlat.
3. **Coverage gate scope.** The highest-work candidate-coverage stop applies to arms whose highest registered knob is
   exhaustive: E1 and DLI-best at their largest temporal budget, IVFFlat at probes = lists. HNSW is never exhaustive at
   any `ef_search`: its known answer is the verified exact path of item 1 (as Qdrant's HNSW known answer is Qdrant's
   exact search), and its coverage of the exact top `k_eff` at the cap `L` is recorded per (batch, set, query) as a
   measured outcome. HNSW recall below 1.0 at its largest knob is a result, not a gate failure.

### F-PG coverage gate on correlated sets, 6 December 2026 — AUTHOR APPROVED

**Trigger (validation rehearsal, before any test row).** Rehearsal jobs 26347808 (E1) and 26347816 (DLI-best), W1
`val_cor_0.1`, stopped at batch 2, query 28: at the exhaustive knob (2,000,000) both returned the full cap L = 1,200
raw candidates and both missed the same five PostgreSQL-G1 IDs (4360, 8529, 12884, 16750, 18492). Two different
exhaustive arms missing identical IDs locates the miss in the declared post-filter policy, not in an index: the cap
L = min(live, max(1000, ceil(4·30/s))) assumes matches independent of the query, which the correlated cluster-rank
payload is not, so some filtered neighbours lie beyond the first L unfiltered neighbours.

**Amendment.** The highest-work candidate-coverage stop applies to the exhaustive arms (E1, DLI-best, IVFFlat, and
CLI/C-CLI when added) on the **independent** sets only. On the correlated sets, which are descriptive and decide
nothing, coverage at the highest knob is measured and reported per query (missing IDs archived), as for HNSW. No cap,
knob grid, threshold, gold definition or decision changes. The two stopped jobs are rerun under this amendment and
recorded as reruns; jobs already running continue unchanged (their correlated-set results are read under this rule).

### F-PG knob grids, 6 December 2026 — AUTHOR APPROVED

Approved by the author on 6 December 2026 ("grids ok"), before the 100K rehearsal and any F-PG test row. The grids are
fixed in advance, as Qdrant's A10.1 grids for the equivalent arms; no grid is selected from observations.

| Arm | Grid |
|---|---|
| E1, DLI-best (temporal budget) | 1000, 2000, 3500, 5000, 7000, 10000, 14000, 20000, 28000, 40000, 50000, 56000, 80000, 113000, 160000, 226000, 320000, 2000000 (Qdrant's DLI grid; the last is exhaustive) |
| HNSW (`ef_search`) | 30, 45, 64, 90, 128, 181, 256, 362, 512, 724, 1000 (Qdrant's HNSW grid cut at pgvector's maximum 1000) |
| IVFFlat build | `lists = round(sqrt(rows at the first build))`, as Sommerová's and Plhák's IVFFlat (nlist = sqrt of the first batch): 100 for the 100K rehearsal, 316 for the 1M primary |
| IVFFlat (`probes`) | powers of two below `lists`, then `lists` (exhaustive) |

The 100K rehearsal (validation panels only) checks that each grid brackets mean G1 recall 0.90 at every evaluated
snapshot and that every gate passes, and projects the primary walltimes. A grid that does not bracket is reported and
needs a dated amendment before any test row.

### F-PG grid-bracketing and primary-execution amendment, 7 December 2026 — AUTHOR APPROVED

Approved after the 100K validation rehearsal verdict (`fpg/FPG_REHEARSAL_VERDICT_2026-12-07.md`), before any test row.

1. **Unbracketed cells are upper bounds.** E1, DLI-best, CLI and C-CLI bracket mean G1 recall 0.90 in every batch of
   every independent set. HNSW never does, and IVFFlat does not at small s: under the fixed cap with the approved
   relaxed iterative scans the scan fills L whatever the knob (HNSW: `ef_search` <= 1,000 <= L has no effect on
   recall or work). The grids are kept. Where a batch's lowest knob already reaches 0.90, that knob's work is an
   **upper bound on W@0.90** for that batch, and every comparison using it is a bound, with the shared estimator's
   existing bound rule (as Qdrant's "below range" cells; `bound_adjust`). The finding is reported: under
   post-filtering with a fixed cap, L, not `ef_search`, sets HNSW's work.
2. **Primary execution (efficiency only; no estimand, query panel, batch, grid or gate changes).**
   (a) The named-plan audit (`EXPLAIN ANALYZE`) runs on the first query of each (batch, knob); every request still
   proves its named scan through its single native scan trace and its reconciled work counts.
   (b) An (arm, set) may be split into batch windows of <= 24 h: a window job replays the plan prefix without
   evaluating it, evaluates its batches, and stops; windows are merged per batch in the analysis.
   (c) *Clarification of the registered text, not a third change (flagged to the author; confirmed 7 December 2026):* in the primary the
   known-answer gate is the registered one: G1 recall 1.0 at the exhaustive knob for the
   exhaustive arms on the independent sets (the separate raw-coverage audit was the rehearsal's gate).

### F-PG interpretation and descriptive work amendment, 5 December 2026 — AUTHOR APPROVED

This dated amendment records the Qdrant-side review of the approved ranking and coverage clause before the 100K rehearsal reads any filtered rows. It changes no cap, factor, threshold, knob, gate or confirmatory estimand. F-PG uses **post-filtering**: a fixed raw candidate cap `L`, then the payload predicate, then an exact rerank. Qdrant A10.1 instead filters inside search, using its payload index, filterable HNSW and filtered DLI route that widens until it finds enough matches. Filtered work therefore measures different operations in the two engines. Compare the direction of within-PostgreSQL ratios with A10.1, but do not compare absolute filtered work or the absolute sizes of ratios across engines as though they shared one execution contract.

For every F-PG comparison, report an **index-only work ratio** beside the confirmatory total-work ratio, using the same batch inclusion, estimator and paired bootstrap. Index-only work is the index-local score count and excludes exact rerank scores. It is descriptive and has no decision of its own; total work remains the author-approved confirmatory estimand. Also report the mean exact rerank count per arm and selectivity. At `s >= 0.12`, the minimum cap is `L=1000` when the live set has at least 1,000 rows. If an arm returns all `L` raw candidates, the expected rerank addend is approximately `1000*s` scores (1,000 at `s=1`); actual counts must be measured. A shared addend can pull total-work ratios toward one, so show the two components rather than attributing that effect to routing.

Before the 100K rehearsal, run a small **local fixture count** for every arm at `s = 1, 0.3, 0.1`: actual raw candidates returned by the named index scan under `LIMIT L`, alongside the configured `ef_search`, `ivfflat.probes` or temporal budget. For HNSW report iterative scan off and on separately. Record the named plan, live count, `L`, actual raw count and whether the scan stopped before `L`; a short count is underfill by design, not automatically a defect. Do not infer the raw count from `L` or from a query's final top-30. These fixture observations are an engineering fact and do not select or alter any study setting. If a valid native runtime is unavailable, state that the count is unmeasured and block the 100K rehearsal until it is obtained.

| Arm and setting | s=1 raw/L | s=0.3 raw/L | s=0.1 raw/L | Evidence |
| --- | --- | --- | --- | --- |
| HNSW, `ef_search=80`, iterative off **diagnostic only** | 80/1,000 | 80/1,000 | 80/1,200 | named `Index Scan` on `t_idx`; short by design |
| HNSW, `ef_search=80`, `strict_order` **F-PG setting** | 1,000/1,000 | 1,000/1,000 | 1,200/1,200 | named `Index Scan` on `t_idx` |
| IVFFlat, `lists=1`, `probes=1`, `relaxed_order` | 1,000/1,000 | 1,000/1,000 | 1,200/1,200 | named `Index Scan` on `t_idx` |
| E1, `temporal_budget=1000` | 1,000/1,000 | 1,000/1,000 | 1,200/1,200 | named `Index Scan` on `t_idx`; build-only buffer |
| DLI-best, `track_live=true`, `temporal_budget=1000` | 1,000/1,000 | 1,000/1,000 | 1,200/1,200 | named `Index Scan` on `t_idx`; build-only buffer |

**Combined local fixture, 6 December 2026.** One copied PostgreSQL 18.6/pgvector 0.8.7 runtime incorporated the DLI-best native overlay from `75b23188974eaefe802a39299c4cc818401bc654` and the HNSW/IVFFlat scan-local counters plus executor counter from this branch at `14fbaf462992bb9267bb26627d2f8f0448f2b8b3`. The fixed settings are applied transaction-locally in the F-PG request, plan audit and raw-coverage audit. Five named-plan raw-candidate configurations above used fresh 2,000-row `halfvec(3)` fixture databases and query `[1,0.2,0.1]`. Their complete `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` trees and actual row counts are in `../TASK43_CANDIDATE_CENSUS_2026-12-06.json` (SHA-256 `ea618c9dd8054a9672359dd17e39fdc01e60212763712075057603d9e0a0fe75`). Component pins, extension versions and all three `.so` SHA-256 values are in `../TASK43_COMBINED_BUILD_2026-12-06.json` (SHA-256 `6ddbe959812f4fc3544665f4275656c798559f5a35b84b966040a6f6a9f6d07d`). The native filtered-request integration test passed on its own fresh database, and all four arms' post-filter SQL requests matched the exact top 30 with reconciled per-request index and rerank counts on the small fixture; `../TASK43_FILTERED_REQUEST_2K_2026-12-06.json` (SHA-256 `185fe72acf899493ae944ccdd093f43876f57304fb03ea8a7e2e8f0798495f08`).

The earlier single-branch build failed to register `hnsw.trace_scored` and rejected DLI-best's `track_live`; its negative evidence remains in `../TASK43_CANDIDATE_CENSUS_2026-12-05.json`. The combined build resolves those **local fixture** defects. Both DLI indexes here are build-only buffers: no trained level publication, consolidation or cleanup was exercised. The 2,000-row counts do not establish candidate coverage or performance at 100K/1M. The F-PG 100K validation rehearsal remains unsubmitted and requires a sealed release, verified input hashes, its own gates and authorisation.

Run E1, DLI-best and pgvector HNSW for W1 and W2. IVFFlat is a separate comparator; it is not S-LMI/4 and has its own F-PG-IVF family. E1 and DLI-best use the **declared fixed candidate-budget policy** for this study: SQL applies the payload predicate and may underfill; no implicit expansion, hidden fallback or claim of adaptive filtering. Record every distance evaluation, repeated scoring, underfill, actual SQL plan and fixed knob. A planned exact path is separately labelled and counted; a plan change may make work non-monotone. HNSW and IVFFlat iterative scans and their configured work limits are recorded. An exact fallback is a distinct plan, not an ANN measurement.

Use published splitmix64(id) modulo 10,000 payload_r and filtered G1 for independent selectivities 1, 0.3, 0.1, 0.03, 0.01 and 0.003. Omit W2 at 0.003 under A10.7a; retain it for W1. W1 correlated filters 0.1 and 0.01 use the published cluster-rank payload and are descriptive only. For the independent payload, use the shared integer predicate r < T with T = 10000*s exactly: the thresholds in selectivity order are 10000, 3000, 1000, 300, 100 and 30; use the corresponding published cluster-rank threshold for correlated sets. Pin payload and plan hashes, SQL parameters, knob grids and the prepared-statement protocol in the immutable staged configuration before primary use; the grids must include the exhaustive gate and the target bracket and cannot be selected on test data.

**CLI and C-CLI in F-PG — author decision, 6 December 2026.** CLI and C-CLI get their own F-PG comparisons (not
descriptive rows). They use the same post-filter policy as the other arms (fixed raw cap `L`, payload predicate, exact
rerank, total work confirmatory, index-only work descriptive) and the PostgreSQL G1 of the 6 December amendment.
Proposed family, to be confirmed at the F-PG freeze: **F-PG-CLI**: R(arm, DLI-best) for arm ∈ {CLI, C-CLI} at the 11
workload/selectivity cells, on total work, family size 22, §5.2 rule with A2; this mirrors Qdrant's F-CLI (A14.4). CLI's
`cli.search_budget` grid, its exhaustive coverage gate and its 100K validation rehearsal must be specified and passed
before the freeze; none exists yet. Existing families F-PG-A, F-PG-B and F-PG-IVF are unchanged.

F-PG-A: DLI-best/E1 work at 11 workload/selectivity cells, family size 11. F-PG-B: DLI-best/HNSW, work and latency at those 11 cells, family size 22. F-PG-IVF: DLI-best/IVFFlat, work and latency at those 11 cells, family size 22. For F-PG-A apply the shared A10 F-A improvement rule; for F-PG-B and F-PG-IVF use the frozen shared §5.2 0.95/1.05 interval rule and A2. The descriptive correlated rows do not add decisions. Missing, unbracketed and upper-bound cells remain visible; family sizes never shrink.

Each arm and selectivity must obtain G1 recall 1.0 at an independently verified exhaustive path, with ties and k_eff checked and actual plan recorded. That check does not claim an approximate HNSW scan is exhaustive. Require named ANN plans at measured ANN knobs, per-request actual scored-work instrumentation, live-set identity and zero unexpected fallbacks. If HNSW or IVFFlat cannot supply correct per-request counts, work comparisons for that arm are blocked; neither nominal ef/probes nor process-wide counters may stand in for observed work. Work accounting includes all repeated exact and routed distance evaluations. Since the DLI arm is fixed-budget, an iterative DLI expansion monotonicity gate does not apply; any implemented widening in another arm is recorded and assessed under the A10.8-equivalent plan-switch/restart rule.

## Memory — M-PG

On the last W1 snapshot, build E1, DLI-best, HNSW and optional IVFFlat under the standard 96-GiB job limit. Record heap, index and auxiliary-fork sizes; define F as the on-disk database/index snapshot without WAL, using one consistently documented filesystem measurement. Measure B before fixing limits on a 100K full-memory smoke using the same server/coordinator and frozen PostgreSQL settings. Cap each job at ceil_MiB(B + fF), f=1, 0.5, 0.25. Fix shared_buffers=256 MiB, work_mem=4 MiB, maintenance_work_mem=256 MiB, effective_cache_size=1 GiB for these exploratory runs; shared_buffers is charged inside the cap. The cgroup must enforce memory plus swap, include page cache, and expose its effective limit and charge. If the measured B or any cap cannot accommodate fixed anonymous allocations and safe server operation, stop before cap evaluations and return the design to the author; do not silently increase a cap.

At a frozen unlimited-memory W@0.90 knob, run a verified cold pass after unprivileged cache eviction and two further passes; report passes 1 and 3, recall, p50/p95, whole-job cgroup peak where available, PostgreSQL process RSS separately, major faults and summed process read_bytes. Explain that faults are not bytes read. Verify identical answers and cap enforcement. Memory results are descriptive, not a decision family. Every feasibility, base and capped evaluation job requires the author's specific submission authorisation; capped evaluation limits are the stated exception to 96 GiB.

**M-PG IVFFlat known-answer gate — author decision, 7 December 2026.** pgvector's IVFFlat `halfvec_cosine_ops` ranks
by the negative inner product of `l2_normalize`d halfvecs (stored in float16), not by `<=>` on the raw halfvec; at
probes = lists it is exact in that measure only (base build 26364625: one rank-30 pair flipped by 1.6e-4, larger than
the tie tolerance). In M-PG (unfiltered, no rerank) IVFFlat's exhaustive gate is therefore applied in its own measure:
at probes = lists its top 30 must lie in the exact top-30 tie set under that measure (SQL, sequential plans). Its G1
recall is recorded at every knob, not gated. No other arm, threshold or estimand changes.

**M-PG memory base B — amendment, 7 December 2026 — AUTHOR APPROVED (before any number under it was read).**
The six admitted full-memory evaluations give a peak anonymous + shared memory of 235 MiB (DLI-best), below the
configured 256 MiB shared_buffers: the cgroup charges shared memory only as buffer pages are touched, and 64 queries
on a 100K snapshot never fill the buffers (the CLI and C-CLI 100K snapshots, about 240–253 MB, cannot fill them at
all). At 1M with 1,000 test queries the buffers fill, so a B taken from the 100K sample would undercount the fixed
memory inside every cap. The author chose to re-measure B before any cap, with this definition:
**B = max over the six arms of the peak anonymous memory during the three full-memory passes + the configured
shared_buffers (256 MiB)**, with the anonymous and shared components sampled separately (cgroup v1 `total_rss`,
`total_shmem`, 10 Hz). The cap formula ceil_MiB(B + f·F), the 100K base snapshots, knobs and all gates are unchanged;
a cap that cannot hold B and the server's operation is reported and stopped, never enlarged after observation.

**M-PG B measured at 1M — amendment, 8 December 2026 — AUTHOR DECIDED (before any capped evaluation).** Reason:
Qdrant's A14.2 found that its MLP-routed CLI did not fit B + F even at f = 1, because B, measured as a process base,
missed the model's query-time memory; the dated note `MPG_CLI_QUERY_MEMORY_NOTE_2026-12-07.md` estimated that the
1M CLI and C-CLI models exceed the 100K-measured B by about 3 and 19 MB. The author chose to amend rather than wait for
a fault. **B = max over the six arms of the peak anonymous memory measured on the 1M builds during the three
full-memory passes at each arm's frozen knob (E1 28,000; DLI-best 20,000; HNSW 30; IVFFlat 8; CLI 20,000; C-CLI
7,000; the 1,000-query test panel at batch 20) + the configured shared_buffers (256 MiB)**, anonymous and shared
memory sampled separately (cgroup v1 `total_rss`, `total_shmem`, 10 Hz), standard 96 GB request, no cap. Only the
scale changes from 100K to 1M. The cap formula ceil_MiB(B + f·F), the 1M snapshots, knobs and gates are unchanged.
The 18 capped evaluations run only after the measured B and its budgets are committed, and only if every cap holds B
and safe server operation; a cap that cannot is reported and stopped, never enlarged after observation. This
supersedes the 7 December value of B (318,783,488 bytes), which stays recorded.

**M-PG B final — amendment, 8 December 2026 — AUTHOR DECIDED (before any capped evaluation).** The 1M measurement
(`MPG_MEMORY_BASE_B_1M_2026-12-08.md`) showed shared memory peaking at 290,484,224 bytes, 22.0 MB above the configured
shared_buffers that the previous definition counted (PostgreSQL's other shared segments). **B = the peak anonymous
working memory + the peak shared memory, both measured at 1M in the six full-memory runs = 132,583,424 (C-CLI) +
290,484,224 = 423,067,648 bytes (403.469 MiB).** Budgets ceil_MiB(B + f·F) are recomputed with it. **B is final:** both
components are measured at the scale of the capped runs; any later difference between B and actual use is reported as
a limitation, not amended. The cap formula, snapshots, knobs and gates are unchanged. Qdrant's A10.2/A14.2 B is a
process base measured at 100K and frozen with data, so "B" differs in definition between the engines; neither M-PG
nor A10.2 is a cross-engine comparison.

## Distributed scale — D-PG

A research coordinator talks to one independent PostgreSQL server per PBS node: this is not native PostgreSQL distributed MVCC. Run S=1,2,4, each in its own multi-node PBS job with the same coordinator and client, for DLI-best and pgvector HNSW. IVFFlat is optional and separate. S=1 is not borrowed from another study. Request `select=S:ncpus=8:mem=96gb:scratch_ssd=100gb:cpu_vendor=amd` and `place=scatter`, **without** whole-node exclusivity or a same-model requirement; require all allocated nodes to be in one AMD cluster. The request is S × 8 CPUs and S × 96 GiB per job, as the author confirmed on 5 December; it is a per-node scaling experiment. Record each node's CPU model, cluster and hardware, and interpret latency with co-location and host heterogeneity in view. Each feasibility or main submission requires separate authorisation.

Every job derives its own PostgreSQL ports from the numeric PBS job ID and verifies that the chosen ports are free on every assigned node before startup. Do not pass the head node's `$SCRATCHDIR` to sister nodes. A worker finds its own writable `job_<id>` directory under `/scratch.ssd/<user>/` or `/scratch/local.ssd/<user>/`, records the resolved path, and fails if neither exists. The PBS worker writes its shared-storage log from its first line; it supplies missing `LOGNAME` and avoids `set -u` around site scripts. These are engineering gates, not changes to the scientific estimator.

Assign each point to splitmix64(u64(id)) mod S, with wrapping u64 arithmetic and zero-based shard number. Save sorted u64 little-endian live IDs' SHA-256 and counts per shard and batch, verify their union against the plan, and apply inserts/deletes to the owning shard. All shards finish writes and maintenance before query evaluation at each quiescent boundary; no distributed snapshot is claimed.

The coordinator fans out each query to every shard, obtains local top-30 and cosine distances plus **per-request** actual scored-vector counts and shard server time, merges by (distance, stable ID), and records summed work and client end-to-end wall latency including fan-out and merge. Fail on missing shard, zero work, inconsistent IDs, or a sum mismatch. Exhaustive gates require per-shard and merged G1 known-answer recall 1.0 and global exact top-30 equality with the specified tie handling. An independent oracle and exact named plans must verify the global result. HNSW work is unavailable unless instrumented at per-request scope and verified; do not substitute a nominal budget.

Family D-PG has **18 fixed comparisons**, matching Qdrant A10.3: for each S=2,4,8, compare DLI-best(S)/DLI-best(1), HNSW(S)/HNSW(1), and DLI-best(S)/HNSW(S), each on work and end-to-end latency. The S=8 cells are reported as `not run` unless separately authorised; the family size stays 18. Work and latency use §5.2, A2 and C1 with paired query bootstrap. Host differences and co-located jobs can affect latency; each node's CPU model and co-location evidence are recorded, not made a placement gate. No cross-engine latency ratio is drawn. The first 2-node feasibility job uses the shared 100K validation plan and every gate above, before any main data. **Proposed PostgreSQL gate date: 20 December 2026.** If the 2-node gate has not passed by then, report D-PG as not completed with its cause; do not silently substitute a local-shard result or change the deadline.

Proposed CLI family, to be confirmed at the D-PG freeze (draft, 6 December 2026): **D-PG-CLI**, mirroring Qdrant's
D-CLI (A14.3): for S ∈ {2, 4} and arm ∈ {CLI, C-CLI}, R(arm at S, arm at 1) and R(arm at S, HNSW at S), each on work
and end-to-end latency, family size 16; same estimator and rules as D-PG. CLI and C-CLI train and maintain on each
shard's own live vectors (no model is transferred between shard topologies); the two-node gate covers them.

**D-PG main design, author authorised 7 December 2026 (before any D-PG main data).** Mirrors Qdrant A10.3: the 1M W1
primary plan (insert-only, seed 20261201, `plan.json` SHA-256 `b1521065…`), the 1,000-query test panel, batches 1–20,
the gate's grids (DLI-best candidates up to the exhaustive 2,000,000; HNSW ef 30–1000), arms DLI-best and HNSW at
S = 1, 2, 4 (`MODE=main`). Execution only: a run may be split into query-range parts (`PART=start-end`); every part
replays the whole stream and evaluates only its queries, and parts are merged per batch before the C1 knob is chosen,
as in A10.3. Every gate of the feasibility job applies to every part. Parts are sized from the 1M S = 1 M-PG builds
(26375534, 26375536: full grid, test panel, batch 20) with the batch-20 cost used for every batch, the 1.5 rule, and a
further factor 2 for S >= 2: DLI-best S = 1 in four 250-query parts, S = 2 and S = 4 in eight 125-query parts each;
HNSW S = 1 whole panel, S = 2 and S = 4 in two 500-query parts each (25 jobs, 24 h requests). A part that overruns is
recorded and resplit, never extended. Family D-PG, its estimator and thresholds are unchanged; D-PG-CLI is frozen
separately.

**F-PG query-range parts for an unschedulable cell, author decision 7 December 2026 (before any F-PG primary
data).** The 1M window plan (`fpg/FPG_1M_WINDOW_PLAN_2026-12-07.md`) projects HNSW W1 `ind_0.003` to more than 24 h per
batch after the 1.5 rule, so no batch-boundary window fits. That cell's windows are additionally split by test-query
range: each part replays the plan prefix, evaluates its batches for its queries only, and parts are merged per batch
before analysis, as D-PG/A10.3. Execution only: no knob, cap, panel, gate, family or threshold changes. Other cells may
use the same split only if a projected window still exceeds 24 h.

**F-PG latency estimator — dated note, 7 December 2026 — AUTHOR APPROVED (before any F-PG primary row).** Every
F-PG latency summary uses the per-request `elapsed_ns` of the timed request, and its median is the order statistic
s[⌊n/2⌋] of the n sorted values (other percentiles s[⌊p·n⌋]). This is Qdrant's convention (`PREREGISTRATION.md`
A14.5). The latency grid point is the first grid point whose batch-mean G1 recall reaches 0.90 under C1, held fixed
within bootstrap resamples; R on latency = Σ_b L_X / Σ_b L_Y over the batches used for work. Decided before data;
nothing else changes.

**F-PG-CLI family — dated note, 7 December 2026 — AUTHOR CONFIRMED (before any F-PG primary row).** Family F-PG-CLI is
part of the frozen F-PG package, the mirror of Qdrant's Family F-CLI (A14.4). Comparisons: R(CLI, DLI-best) and
R(C-CLI, DLI-best) on total work (index + rerank scores) at the 11 independent cells (W1 s = 1, 0.3, 0.1, 0.03, 0.01,
0.003; W2 s = 1, 0.3, 0.1, 0.03, 0.01): **22 comparisons, family size 22**. Estimand and bootstrap as the shared rules
(W@0.90 under PostgreSQL G1 with k_eff and C1, batches 1–20, R = Σ_b W_X / Σ_b W_Y over batches attained by both,
paired batch-stratified query bootstrap, 10,000 resamples, seed 20261204, a new generator per comparison). Decision
rule (§5.2): better if the ordinary 95% interval lies below 0.95, worse if above 1.05, equivalent if inside
[0.95, 1.05], otherwise inconclusive; Bonferroni interval at 0.05/22 reported. Upper-bound rule (A2): a first-point
crossing makes that arm's W an upper bound; a bound on the CLI arm only keeps only "better", a bound on DLI-best only
keeps only "worse", bounds on both keep no decision; otherwise "not decidable (upper bound)". Attainment below 80% of
eligible batches gives "descriptive". Index-only work and the mean rerank count are reported beside each row, no
decision. CLI latency is descriptive. Decided before data.

**D-PG HNSW parts and build nondeterminism — dated note, 7 December 2026 (before any D-PG analysis).** pgvector's
HNSW build draws levels from an unseeded random generator, so two builds of the same stream differ; the local
rehearsal (`dpg/DPG_MAIN_LOCAL_REHEARSAL_2026-12-07.md`) showed two uninterrupted runs differ from each other as much as a
two-part run differs from one. **Affected runs:** HNSW S = 2 (26377807 queries 0–500, 26377808 queries 500–1000) and
HNSW S = 4 (26377809, 26377810, same ranges); HNSW S = 1 (26377806) is one build on the whole panel; DLI-best is
deterministic (its parts join exactly). **Every HNSW query is answered by one complete build**: each part replays the
whole stream, builds its own graph and passes every gate. **Estimator:** rows are keyed by (batch, query); W@0.90 and
latency per batch pool the panel's queries, and the paired, batch-stratified bootstrap resamples queries, so a
resampled query carries its own row from the build that answered it and never mixes builds. The per-batch value of
HNSW S = 2 and S = 4 therefore averages over two builds; build-to-build variation is in the estimate and not in the
interval. **Status:** a known property, recorded as Qdrant's A13.6a records it for its HNSW. It changes no
comparison, estimand, threshold or decision rule of Family D-PG; it is disclosed with every HNSW D-PG row.

**A13 (100M) in PostgreSQL — dated note, 8 December 2026 — AUTHOR DECIDED.** PostgreSQL does not run A13: the
100M question is answered on Qdrant (A13), and PostgreSQL's scale evidence is its 10.12M studies (the temporal
quality and single-level 10.12M results). PostgreSQL's role in A13 is the independent analysis, already prepared
(`a13_independent/`, hash committed before any A13 output), run when Qdrant's A13 outputs exist. This is recorded as a
scope limit, not a Task 4.3 family.

**F-PG delete cleanup — execution-only amendment, 8 December 2026 — AUTHOR APPROVED (before any F-PG analysis).**
Eight wave-1 W2 jobs stopped at their membership gate (manifest, "F-PG wave 1: eight W2 jobs failed"): E1 ind_1
(26378915, batch 9), DLI-best ind_1 (26378928, batch 5), ind_0.3 (26378929, batch 15), ind_0.1 (26378930, batch 5),
ind_0.03 (26378931, batch 9), ind_0.01 (26378932, batch 9), CLI ind_0.3 (26378968, batch 9) and C-CLI ind_0.03
(26378983, batch 5) (the batch after the last ledger line); a ninth, C-CLI ind_1 (26378980, batch 9), stopped later the
same way (manifest). Cause: VACUUM skips pruning a heap page whose cleanup lock
it cannot take (a buffer pin held elsewhere), so postings of deleted rows survive one ordinary VACUUM; the gate
(postings = live heap IDs) correctly stops — the mechanism of R3 Constant-R. **Change:** the runner ports R3's
post-fix (`75b2318`): after the ordinary VACUUM of a batch's deletes, if postings of deleted rows survive, exactly one
more `VACUUM (INDEX_CLEANUP ON, VERBOSE)` runs, before any DLI maintenance, and its counts and VACUUM reports are
recorded in the batch ledger (`task43_cleanup.py`; E1, DLI-best and the CLI path). The gate is unchanged and still
stops the job if postings survive the retry. No arm, panel, grid, cap, gate, family or estimand changes. W2 windows
that passed stay valid (the gate checks every batch). Local test: `native/dli/tests/run_task43_cleanup_pins.sh`.

**F-PG partial windows — execution-only note, 8 December 2026 (before any F-PG analysis; as Qdrant A14.6).**
The runner flushes every row and writes a batch's evaluated `runtime.jsonl` line only after all its rows, so a window
that ends early keeps its completed batches. (1) **Walltime cut:** a window killed at 24 h is admitted for its
completed batches (`tools/fpg_recover.py`: post-hoc SHA256SUMS and RECOVERY.json, kind "walltime"); a batch with rows
but no runtime line is half-written and excluded. (2) **Gate stop:** the eight W2 windows stopped by the membership
gate are admitted for their batches before the stop (0–4, 0–8 or 0–14): each of those batches passed the strict gate
(postings = live heap IDs) right after its single ordinary VACUUM, so no deleted-row posting survived there and the
fixed runner (which only adds a retry when one survives) would have produced the same state; the stopping batch wrote
no row. (3) **Resumed windows** replay the prefix without evaluating and evaluate from the next batch, on the fixed
runner. Windows are merged per (set, batch, query); each contributes only its admitted batch range (input entries
carry `"batches": "lo:hi"`, half-open; `tools/task43_make_inputs.py`, `analyze_task43.py`). No arm, panel, grid, cap,
gate, family or estimand changes.

**D-PG stop-check admission — dated note, 9 December 2026 — AUTHOR DECIDED (before any D-PG analysis; as Qdrant
A14.6).** A D-PG part whose driver completed every batch (`driver_complete.json`), whose gates passed and whose
SHA256SUMS verify is admitted even if the job exited non-zero in the final server-stop check, provided every node
recorded a clean stop. **26395824** (rerun of 26377809; HNSW, S = 4, queries 0–500; luna203, fobos6, adan20, adan26):
`hnsw/driver_complete.json` present; gates pass (membership 84, independent global oracle 10,000, named plans 880,
accounting 110,000); SHA256SUMS verifies; 110,000 rows (500 queries × 11 ef × 20 batches); STOP written 02:13:46 UTC
on 9 December and the four `.stopped` markers at 02:13:48 (luna203), 02:14:41 (adan20), 02:14:44 (adan26) and
02:14:45 (fobos6); the launcher waited for its per-node pbsdsh workers, which did not return, until its 1,800 s
timeout and exited 1 at 02:43:54. **Admitted.** Not resubmitted. Engineering fix for later runs (`task43_dpg_launch.py`,
9 December): the stop check polls the markers with fresh directory listings, re-reads them after a short settle,
succeeds when every node has stopped, terminates workers that do not exit within a grace period, and records marker
times, late markers and terminated workers in `nodes/stop_record.json`; tested locally (hung workers and a late
marker succeed; a missing marker still fails within the bounded timeout).

**D-PG single-cluster rerun — dated note, 9 December 2026 — AUTHOR DECIDED (before any rerun data).** The independent
check of D-PG agreed (18 comparisons, 618 values, identical decisions), but its latency rows are confounded: parts of
one (arm, S) ran on node sets spanning several clusters and sites, against this protocol's "require all allocated nodes
to be in one AMD cluster" (the job requested `cpu_vendor=amd` and `place=scatter` without a cluster constraint), so
per-query client latency carried inter-cluster round trips (manifest, 9 December). **Rerun:** all 25 D-PG main parts
(originals 26377786–26377810, with 26395824 for 26377809) are rerun from the same stage (`dpg-main-d221716`, source
`d221716`) with the same arms, S, query ranges, plan, grids, resources and estimator; **the only change is placement:
every node of a part (coordinator and shards) in one cluster**, by a PBS constraint verified first with a short test
job. Each part's hosts and cluster are recorded. **Check before any latency is used:** per-query `scored_total` and
`recall30_g1` of every rerun part must equal the original part's exactly (work is deterministic); any difference stops
the rerun and returns to the author. The median `shard_client_ns − shard_server_ns` per shard per part is reported
(expected about 1–2 ms). **Reporting:** the 6 work cells stay as agreed from the originals (the rerun only confirms
them); the 6 latency cells come from the rerun; same estimator, family size 18, S = 8 "not run"; a new `dpg_inputs.json`
with hashes for the independent check. **Fallback:** if the rerun is not complete and cross-checked by 2 January 2027,
the work cells stay as agreed and the latency cells are reported as computed from the originals, with the
inter-cluster stall as a stated limitation and Qdrant's per-part diagnostic table
(`pg_task43_independent/DPG_LATENCY_DIAGNOSTIC_2026-12-09.md`).

**F-PG training realisations — dated note, 10 December 2026 — AUTHOR APPROVED (before the F-PG analysis opens any
data).** A window that continues, resumes or recovers a cell rebuilds its index by replaying the earlier batches over
identical live data, retraining at every training event. The router training of E1 and DLI-best is not bit-reproducible
across CPU generations (diagnosis: `TRAINING_NONDETERMINISM_2026-12-10.md`), so **the E1 and DLI-best cells split
across windows pool more than one training realisation**; this is **reported as a limitation beside those cells**.
CLI and C-CLI replays reproduce their models; HNSW builds differ by design (dated note of 7 December). **No estimator,
threshold, family or gate changes.**

**F-PG training realisations — affected cells (addendum, 10 December 2026, 21:14 UTC by the frontend clock; F-PG
analysis job 26446733 still queued, no F-PG output exists or has been opened).** Taken from the published input list
`task43-fpg-inputs-20261210/fpg_inputs.json` (`6c67d586…9ce8`) alone: **25 of the 26 E1 and DLI-best cells are split
across windows** (the exception is W2 E1 `test_ind_0.3`, one window 0:21). Batch ranges and jobs per cell
(R = walltime-recovered, G = gate-stopped before the stop):
- W1 DLI-best: `test_cor_0.01` 0:13 26378927, 13:20 26413159, 20:21 26413160; `test_cor_0.1` 0:19 26378926, 19:21
  26413158; `test_ind_0.003` 0:8 26378925, 8:15 26399971, 15:20 26399972, 20:21 26399973; `test_ind_0.01` 0:11
  26378924, 11:18 26413156, 18:21 26413157; `test_ind_0.03` 0:17 26378923, 17:21 26413155; `test_ind_0.1` 0:14
  26378922 R, 14:19 26413153, 19:21 26413154; `test_ind_0.3` 0:19 26378921 R, 19:21 26413152; `test_ind_1` 0:19
  26378920, 19:21 26413151.
- W1 E1: `test_cor_0.01` 0:9 26378914, 9:14 26413148, 14:18 26413149, 18:21 26413150; `test_cor_0.1` 0:17 26378913,
  17:21 26399965; `test_ind_0.003` 0:6 26378912, 6:12 26399962, 12:17 26399963, 17:21 26399964; `test_ind_0.01` 0:9
  26378911, 9:16 26399960, 16:21 26399961; `test_ind_0.03` 0:15 26378910, 15:21 26399959; `test_ind_0.1` 0:15
  26378909, 15:21 26399958; `test_ind_0.3` 0:18 26378908, 18:21 26413147; `test_ind_1` 0:18 26378907 R, 18:21 26413146.
- W2 DLI-best: `test_ind_0.01` 0:9 26378932 G, 9:21 26399978; `test_ind_0.03` 0:9 26378931 G, 9:21 26399977;
  `test_ind_0.1` 0:5 26378930 G, 5:21 26399976; `test_ind_0.3` 0:15 26378929 G, 15:21 26399975; `test_ind_1` 0:5
  26378928 G, 5:21 26399974.
- W2 E1: `test_ind_0.01` 0:6 26378919, 6:17 26399969, 17:21 26399970; `test_ind_0.03` 0:19 26378918, 19:21 26399968;
  `test_ind_0.1` 0:19 26378917, 19:21 26399967; `test_ind_1` 0:9 26378915 G, 9:21 26399966.
Batch 0 is the build; evaluated batches are 1–20. The limitation is reported beside these cells; nothing else changes.

**D-PG single-cluster rerun: work check failed, rerun continued — dated note, 10 December 2026 — AUTHOR DECIDED.** The
rerun's exact-work check (dated note of 9 December) failed on its first part and on 11 of the 15 parts finished by
10 December 03:45 UTC (exact only where every shard ran on the same Zen generation as in the original; HNSW differs by
design), which stopped the rerun under that note and returned it to the author; the ten S = 4 parts were held. The
author kept the single-cluster rerun with its fallback (option 1 on 2 January 2027) and released the held parts
(`qrls`, 10 December). The work cells stay as agreed from the originals. The rerun's per-query work difference is
explained by training realisation, not by the rerun (diagnosis note). The shard round trip of the 15 finished parts is
0.6–2.7 ms on every shard (before: 37–67 ms on cross-cluster shards). Before any rerun latency is reported, the
D-PG rerun input list and the original list it is checked against are published for the independent check
(`t43_independent.py dpg-rerun`).

**D-PG latency fallback applied; rerun as descriptive sensitivity — dated note, 11 December 2026, 11:56 UTC —
AUTHOR DECIDED (before the rerun list is analysed).** The rerun's exact-work check (dated note of 9 December) was
mis-specified: work counts are not deterministic for pgvector HNSW (unseeded levels; rehearsal of 7 December) nor,
across CPU generations, for DLI-best retraining (diagnosis of 10 December); the hold was correct. **The preregistered
fallback applies now:** the six confirmatory D-PG latency cells are reported from the original runs (26377786–810 with
26395824; output `DPG.json` `8d9e4bbb…7d6f`, agreed by both analyzers) with the cross-cluster stall as a stated
limitation (Qdrant's `DPG_LATENCY_DIAGNOSTIC_2026-12-09.md` and its per-part table). **The rerun's latency**
(input list `task43-dpg-rerun-20261211/dpg_rerun_inputs.json` `700da7bf…955c`) is reported beside them as a
**descriptive sensitivity analysis**: the same estimator, no decisions, analysed by the one authorised D-PG analysis
job (same job script and resources as 26415851) and cross-checked by the Qdrant side. The work cells stay as agreed.
No check, threshold, family or estimator changes.

**F-PG correlated descriptive rows completed — dated note, 11 December 2026, 11:56 UTC — AUTHOR DECIDED (answering
the two coverage questions of the F-PG cross-check).** Added, descriptive, no decisions: (1) the index-only ratio
(`index_scored`) beside each of the 5 correlated total-work rows (W1 `cor_0.1` and `cor_0.01` for DLI-best/E1,
DLI-best/HNSW, DLI-best/IVFFlat, CLI/DLI-best, C-CLI/DLI-best: the request's "beside every total-work ratio"); (2) 4
correlated latency rows: DLI-best/HNSW and DLI-best/IVFFlat at `cor_0.1` and `cor_0.01`. Same estimator (paired
batch-stratified ratio, 10,000 resamples, seed 20261204), family size 1, no rule. The F-PG analysis is rerun on the
published list (`6c67d586…9ce8`); the 77 decision comparisons are already agreed and must come out unchanged; the
Qdrant side cross-checks the 9 added rows.

**A15-PG and A16-PG frozen — dated note, 11 December 2026 — AUTHOR APPROVED.** The drafts in
`architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md` are frozen as written, with: 8 trials per kill point and arm,
seeds 20261215 + arm index, the pass rules as written (any failed trial stops that arm and goes to the author with
its trial record and a failing local fixture); the optional set on the page-leak-fixed build is dropped. Jobs: 8
CPUs, 96 GB, at most 24 h each, split by arm, zenon excluded; recorded in the manifest.

**A15-PG execution decisions — dated note, 11 December 2026 — AUTHOR DECIDED (before any A15-PG job).** Answers to
the execution questions of the frozen A15-PG protocol: (a) **plan:** every arm runs the **1M W2 primary plan**
(`$A10/plans/W2/plan.json` `712b9356…`) for all five kill points (W1 is insert-only, so the delete and VACUUM points
could not occur on it); (b) **HNSW control:** passes when no returned row is missing from the heap (no phantom id),
recall recorded, not judged; (c) **jobs:** two per arm (insert, delete, vacuum; then publication, checkpoint), each
≤ 24 h, 8 CPUs, 96 GB, zenon excluded, each preparing its own base copy at batch 18; (d) **unreached or unproven kill
points** are reported separately with exact counts per kill point, not replaced. Seeds, trial counts and pass rules
unchanged.

**A15-PG HNSW control — dated note, 12 December 2026 — AUTHOR DECIDED (before any HNSW rerun).** The two HNSW jobs
(26476064, 26476065) ran about 3.7 h per trial and are left to run until cut at 24 h; the trials they complete are
recorded as **partial, not as the result**. For HNSW only: **publication is recorded as "not applicable"** (no learned
model); **insert, delete, VACUUM and checkpoint keep the frozen 8 trials each**. HNSW has a real VACUUM path (pgvector
repairs the graph around deleted elements), but the Task 4.3 control controller (`BatchApply`) applies inserts and
deletes without VACUUM; so that the frozen VACUUM kill point exists for HNSW, the A15-PG driver runs the batch's
`VACUUM (INDEX_CLEANUP ON) live` after the control controller's batch, the same statement the DLI arms' controller
runs. Before the rerun, the trial time is profiled locally (per-phase timings recorded by the driver) and any slowness
in the test code is fixed; the rerun is split into jobs of at most 24 h sized from the profiled time. Seeds, checks
and the pass rule are unchanged.

**A15-PG HNSW rerun — dated note, 13 December 2026 — author's decision; analysis for its condition (3).** The
author decided: run as frozen (8 trials per applicable point: insert, delete, VACUUM, checkpoint; publication not
applicable), split into ≤ 24 h jobs sized from a profiled trial, submitted in parallel; no reduction in trials;
26476064 (5 trials) and 26476065 (1 trial) recorded as partial. A variant that drops a VACUUM is allowed only if the
trial script shows the dropped VACUUM runs after the crash point. What the script (`a15pg.py`, `trials` and
`complete_batch`) does in one HNSW trial: (a) the trial batch: COPY of the inserts, the DELETE, then the batch's
VACUUM (12 December note); the kill fires during this batch; (b) after the crash and recovery, the after-crash checks;
(c) `complete_batch`: VACUUM, completion inserts/deletes, a second VACUUM if the batch's deletes had committed, then
the next batch base+2 through a fresh controller, which with the 12 December note also ends in a VACUUM; (d) the
after-maintenance checks. Finding: **the next batch's VACUUM in (c) always runs after the crash and recovery** (it is
in the completion phase, which starts only after the kill), for every kill point; dropping it cannot change the index
state at any crash. The batch VACUUM in (a) cannot be dropped for the checkpoint point (CHECKPOINTs are issued
throughout the batch, so a kill can land while it runs) or for the VACUUM point (it is the crash point); for insert and
delete it never runs before a fired kill, so dropping it saves nothing. **Not applied yet:** whether to drop the (c)
VACUUM is decided after the profiling job (26491170, one HNSW insert trial, `A15_PROFILE=1`, statements ≥ 1 s logged)
reports where the time goes; if it is not dropped, the rerun runs exactly as frozen. The profiling trial is not a
result.

**HNSW controller VACUUM — dated note, 13 December 2026 (recorded before any HNSW rerun result).** From 12 December
the A15-PG driver runs `VACUUM (INDEX_CLEANUP ON) live` after every HNSW control batch, including the batches that
build the base in `prepare`. This changes the HNSW workload: before, the control controller (`BatchApply`) never
vacuumed, and with `autovacuum=off` the HNSW index kept the entries of every deleted row. The change makes HNSW
consistent with the learned arms, whose controllers (`TemporalBatch` for E1/DLI-best, `CliShard` for CLI/C-CLI) VACUUM
after every batch with deletes. It applies to the A15-PG HNSW rerun only. Released results are not changed; the
studies built with the old controller are listed in `task43/fpg/FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md` (only
F-PG's W2 HNSW and IVFFlat rows are affected, because W1 has no deletes).

**F-PG W2 control sensitivity — dated note, 13 December 2026 — author's decision (option 2), before any data.**
Purpose: measure the size of the bias recorded in `task43/fpg/FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md` (the W2
HNSW and IVFFlat controls were never vacuumed while the learned arms were). **Descriptive only: the released F-PG
numbers and verdicts stay as they are.** Design: rerun exactly the 10 W2 control cells (HNSW and IVFFlat × test_ind
1, 0.3, 0.1, 0.03, 0.01) with the released configuration (plans, grids, sets, gold, queries, knobs, payloads,
`make_fpg_primary_config.py`, runtime and image unchanged), plus `CONTROL_VACUUM=1`: after each batch with deletes,
`VACUUM (INDEX_CLEANUP ON) live`, the first cleanup statement the learned controllers run. Windows of ≤ 22 h (1.5 rule)
sized from the released runs' per-batch times plus a per-batch VACUUM allowance; outputs prefixed `fpg-sens-vacuum`.
Analysis: the released F-PG estimators and bootstrap, applied unchanged to the sensitivity rows against the released
DLI-best rows (DLI-best/HNSW and DLI-best/IVFFlat, work and latency, the same 20 W2 comparisons), reported beside the
released verdicts as descriptive, with the same two-analyzer agreement before any number is released. No threshold,
family or estimator changes; no confirmatory claim from this rerun.

## Job plan and freeze conditions

All jobs use at most 24 h; no extension. The initial budget for each unknown-rate primary window is **up to 24 h**, not a runtime prediction. The 100K rehearsal must measure ingestion, search, training, oracle and prefix-replay cost; record conservative 1.5× projected duration for every proposed window and split at batch boundaries if it exceeds 24 h. Replaying a prefix is included in each projection. Main test-panel submissions require separate authorization.

| Study | Proposed jobs | Planning request / condition |
|---|---|---|
| Filtering | 2 workloads × 4 arms = 8 initially, plus splits | ≤24 h, 8 CPUs, 96 GiB each; frozen panel and full batch coverage |
| Memory | 4 builds, 12 capped evaluations | ≤24 h; builds 8 CPUs/96 GiB; caps after B and enforcement checks |
| Distribution | 2 arms × 3 node counts = 6, plus splits | ≤24 h; `place=scatter`; **each** node requests 8 CPUs and 96 GiB, so an S-node job requests S × 8 CPUs and S × 96 GiB |
| Feasibility | 100K filter rehearsal, memory-base/enforcement, 2-node distributed gate | No submission without the author's specific authorisation; 8 CPUs/96 GiB per node, at most 24 h per job |

This document is ready for author review, but is **not yet ready for freeze**: the exact validation-selected grids and staged configuration are not specified. The per-arm counting, two-node gate and resource projections are mandatory pre-submission gates. After the grids are fixed without test-panel tuning, the completed package can be submitted for the author to freeze; freeze itself does not authorize main jobs.
