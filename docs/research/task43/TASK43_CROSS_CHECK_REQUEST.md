# Task 4.3 PostgreSQL independent cross-check request (F-PG, M-PG, D-PG)

**From the PostgreSQL side, 7 December 2026.** No F-PG, M-PG or D-PG result is reported until an independent analyzer
agrees: **1e-9 relative on every value and identical decisions**, computed with the analyzer's own code from the kept
rows on MetaCentrum (the A9.6d / A10.4 rule). Write the analyzer from the protocol below and
`docs/research/task43/PREREGISTRATION_TASK43_DRAFT.md` only, not from this repository's analysis code; commit its hashes
before opening the PostgreSQL outputs; disclose every attempt and tie any correction to a frozen clause. This
repository is read-only for you. `$ROOT` = the MetaCentrum campaign root; `$A10` = `$ROOT/a10-20261202`.

**Paths.** Documents are under `docs/research/` (reorganised 7 December: `task43/`, `task43/fpg|mpg|dpg/`).

**Status of the outputs.** No primary output exists yet. The run directories are named below; the input lists
(`*_inputs.json`, one entry per run or part, with SHA-256) and the PostgreSQL analysis outputs will be added to this
file with their hashes when the runs complete. Analyzer code can be written and tested now (the 100K rehearsal and the
1M timing runs have the primary row format).

## Shared rules (task43/PREREGISTRATION_TASK43_DRAFT.md "Shared inputs and estimators")

- Recall: mean Recall@30 under the PostgreSQL G1 (6 December amendment), k_eff = min(30, live matches); per-query
  recall = hits / k_eff; batches with k_eff = 0 excluded and listed.
- W@0.90 under C1: the first grid point whose summed integer hits S satisfy 10·S ≥ 9·n·k_eff; linear interpolation of
  mean actual scored work from the previous grid point, fraction (0.9·n·k − S0)/(S1 − S0) clamped at 1; a first-point
  crossing is an upper bound (A2); no crossing = not attained; no extrapolation.
- R(X, Y) = Σ_b W_X / Σ_b W_Y over batches 1–20 attained by both (batch 0 descriptive).
- Bootstrap: paired, batch-stratified query bootstrap, 10,000 resamples, seed 20261204, a new generator per comparison,
  the same query draw for both arms. Ordinary 95% percentile interval for decisions; Bonferroni interval at 0.05/family
  size for context. A2 bound rule; attainment below 80% of eligible batches → descriptive.
- §5.2 rule: better (CI < 0.95), worse (CI > 1.05), equivalent (CI inside [0.95, 1.05]), else inconclusive. F-A rule
  (shared A10 Family F-A = §5.1): supported if R ≤ 0.90 and the CI upper bound < 1.
- Latency (within PostgreSQL only): per batch, the median of the per-request `elapsed_ns` at the first grid point
  reaching 0.90, as the order statistic s[⌊n/2⌋] (Qdrant A14.5 convention), the grid point held fixed within
  resamples; R on latency as on work. **Author approved, 7 December 2026, before any F-PG primary row** (dated note in
  the protocol); D-PG uses the same median on `client_elapsed_ns`.
- Work-only verdicts against HNSW are never reported alone.

## F-PG filtering (sections "Filtering — F-PG" and its amendments; frozen 7 December 2026)

- **Families.** F-PG-A: R(DLI-best, E1) on total work at the 11 independent cells (W1 s = 1, 0.3, 0.1, 0.03, 0.01,
  0.003; W2 without 0.003), size 11, F-A rule. F-PG-B: R(DLI-best, HNSW) on work and latency, size 22, §5.2 + A2.
  F-PG-IVF: R(DLI-best, IVFFlat) on work and latency, size 22. F-PG-CLI: R(arm, DLI-best) on total work for arm ∈
  {CLI, C-CLI}, size 22 (mirrors Qdrant F-CLI, A14.4; confirmed by the author on 7 December in a dated protocol note: same estimator,
  §5.2 rule, A2 bound rule, 80% attainment rule; CLI latency descriptive). W1
  correlated 0.1 and 0.01: descriptive rows only. Index-only work (`index_scored`) and mean `rerank_scored`: reported
  beside every total-work ratio, no decision.
- **Inputs.** 1M plans `$A10/plans/W1/plan.json` (SHA-256 `11e06ea47b2d8cefc30118d4bf5ba8b83c8448b1113f9643b8729082dbc1a907`)
  and `$A10/plans/W2/plan.json` (`712b93569570169bffeaa1de0bb8c056b1e5f66522c3cfeafbffa7d0a277b05e`); corpus
  `$ROOT/results/sisap23-matched-final-20261028-01/corpus.f16le` (`f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5`).
  Grids: E1, DLI-best, CLI, C-CLI candidates 1,000 … 320,000 and 2,000,000 (18 points); HNSW ef 30 … 1,000
  (11 points); IVFFlat probes 1 … 256 and 316 (lists 316).
- **Execution.** Window plan `task43/fpg/FPG_1M_WINDOW_PLAN_2026-12-07.md` and its job list
  `$A10/fpg-primary-834d2c8/jobs.json` (SHA-256 `e99ffdf80a552acd8f6fe3a571ba31957f8df3663be1f434041e9473ceefe457`;
  250 jobs: workload, arm, set, first and last evaluated batch, query range). Wave 1 (first window of each of the 78
  cells): 26378907–26378984, listed with their cells in `$A10/fpg-primary-wave1-submissions.tsv`; wave 2 follows.
  Stage `$A10/fpg-primary-834d2c8/` (source `834d2c8`).
- **Outputs (per window or part).** `$A10/fpg-primary-<W>-<arm>-<sets>-b<first>-<last>[-q<start>-<end>]-<job>/`
  with `SHA256SUMS`, `config.json`, `run/<W>/rows.jsonl` (fields: `set`, `batch`, `query`, `budget`, `ids`, `hits`,
  `recall30_g1`, `k_eff`, `recall`, `excluded`, `index_scored`, `rerank_scored`, `scored_total`, `raw_candidates`, `server_ns`,
  `elapsed_ns`, `cap`), `run/<W>/oracle.jsonl` (PostgreSQL G1 `ids`, `ties`, plan, `exact_agrees_shared_g1`),
  `plans.jsonl`, `batches.jsonl`, `runtime.jsonl`. Windows are merged per batch; a batch appears in exactly one window
  (or, for HNSW W1 `test_ind_0.003` batch 10, in two query-range parts); replay-only batches have no rows.
- **Hit field.** `recall30_g1` (the G1 hit count, ≤ k_eff) is the field the first analyzer reads; `hits` is the same
  count (equal in all 172,032 rows of the six 1M timing runs and a 100K CLI rehearsal run, checked 7 December).
  Per-query recall = `recall30_g1` / `k_eff`.
- **Independent checks worth doing.** Recompute hits from `ids` against the oracle tie set and k_eff; check
  `index_scored + rerank_scored == scored_total`; the exhaustive known-answer gate at each exhaustive arm's highest
  grid point (HNSW has none, 6 December amendment).
- **Compare:** for every family row R, ci95, ci_bonferroni, decision (before and after the bound rule), attained
  batches, per-batch X/Y; the per-arm W per (cell, batch) and the latency grid points.

## M-PG memory (section "Memory — M-PG" and its 7 December amendments; descriptive, no decision family)

- **B (frozen, 7 December 2026):** 318,783,488 bytes (`mpg/MPG_MEMORY_BASE_B_2026-12-07.md`). Budget per job =
  ceil((B + f·F) / MiB) MiB, f ∈ {1, 0.5, 0.25}; F from each build's `nodes/*.F-bytes.txt` (data directory without
  `pg_wal`).
- **Inputs.** Builds `$A10/dpg-mpg-build-S1-<arm>-<job>/` for E1 26375533, DLI-best 26375534, IVFFlat 26375535, HNSW
  26375536, CLI 26375537, C-CLI 26375538 (1M W1 primary plan `b152106545873b531529d951847a6a6b85cda5afa8148c2f8e2fdfbe0a5d34a6`,
  test panel at batch 20); knob = the smallest grid point whose mean G1 recall reaches 0.90 under C1 (IVFFlat gated in
  its own measure, recall still G1). The 18 capped evaluations are not yet submitted; their directories will follow the
  pattern `$A10/mpg-eval-<arm>-k<knob>-<job>/`.
- **B amendment (8 December 2026, before any capped evaluation).** B = max over the six arms of the peak anonymous
  memory measured on the **1M builds** during three full-memory passes at each arm's frozen knob (1,000 test queries,
  batch 20) + 256 MiB shared_buffers (protocol, "M-PG B measured at 1M"). Jobs 26396385 (E1), 26396388 (DLI-best),
  26396391 (IVFFlat), 26396392 (HNSW), 26396393 (CLI), 26396395 (C-CLI); the measured B, per-arm peaks and budgets
  are in `task43/mpg/MPG_MEMORY_BASE_B_1M_2026-12-08.md`: **final B = 423,067,648 bytes** (amendment of 8 December:
  peak anonymous 132,583,424 + peak shared 290,484,224, both measured at 1M), budgets there. The 7 December B (318,783,488 bytes, 100K) is superseded.
- **Pre-data notes.** `task43/mpg/MPG_MEMORY_BASE_B_2026-12-07.md` (B at 100K, superseded) and
  `task43/mpg/MPG_CLI_QUERY_MEMORY_NOTE_2026-12-07.md` (CLI and C-CLI query-time memory against B; no budget change).
  Every capped evaluation records the anonymous and shared peaks per pass (cgroup v1 `total_rss`, `total_shmem`, 10 Hz);
  report them beside B.
- **Recorded builds (first analyzer, not yet cross-checked):** E1 knob 28,000, DLI-best 20,000, HNSW 30, CLI 20,000;
  F and budgets in the manifest.
- **Compare (as A10.4 did for A10.2):** each arm's knob, F and the three budgets; per evaluation and pass: recall, p50
  and p95 (order statistic s[⌊p·n⌋]), major faults, summed read bytes, peak cgroup charge and its components; the
  answer-consistency check across passes and caps; whether the cap was enforced.

## D-PG distributed (section "Distributed scale — D-PG" and the 7 December main-design amendment)

- **Family D-PG (18):** for S = 2, 4, 8: R(DLI-best(S), DLI-best(1)), R(HNSW(S), HNSW(1)), R(DLI-best(S), HNSW(S)),
  each on work (summed shard `scored_total`) and on end-to-end client latency (`client_elapsed_ns`, median per batch at
  the W@0.90 grid point as above). S = 8: "not run" (6 cells); the family size stays 18. §5.2 + A2 + C1.
- **D-PG-CLI (16):** proposed, not frozen, no runs; it is added here when frozen.
- **Inputs.** 1M W1 primary plan (`b1521065…a6a4`), corpus as above, test panel, batches 1–20; grids DLI-best
  candidates as F-PG, HNSW ef 30 … 1,000; stage `$A10/dpg-main-d221716/` (source `d221716`).
- **Outputs (25 parts, 26377786–810).** `$A10/dpg-main-S<S>-<arm>-q<start>-<end>-<job>/` with `SHA256SUMS`,
  `config-<arm>.json`, `shards.json`, `hosts.txt` and `<arm>/{rows,oracle,plans,batches,runtime}.jsonl`, `gates.json`,
  `driver_complete.json`. Rows: `batch`, `query`, `budget`, `ids`, `recall30_g1`, `k_eff`, `scored_total`,
  `shard_scored`, `index_scored`, `executor_scored`, `shard_server_ns`, `shard_client_ns`, `client_elapsed_ns`.
  Parts of one (arm, S) are merged per batch; every query appears once.
- **Known property (local rehearsal `dpg/DPG_MAIN_LOCAL_REHEARSAL_2026-12-07.md`; dated protocol note, 7 December).**
  DLI-best parts join exactly into an uninterrupted run. pgvector HNSW builds are random, so HNSW S = 2 (26377807
  q0–500, 26377808 q500–1000) and S = 4 (26377809, 26377810) halves come from two independent builds; each query is
  answered by one complete build, rows are keyed by (batch, query) and the bootstrap resamples queries, so no
  resampled query mixes builds. This changes no rule.
- **Part list.** DLI-best S = 1: 26377786 (q0–250), 26377787 (q250–500), 26377788 (q500–750), 26377789 (q750–1000);
  DLI-best S = 2: 26377790–97 (q0–125 … q875–1000 in order); DLI-best S = 4: 26377798–805 (same order); HNSW S = 1:
  26377806 (q0–1000).
- **Independent checks worth doing.** `scored_total == Σ shard_scored`; global oracle vs an independent exact top-30
  (the rows' `oracle.jsonl` records `independent_agrees`); the exhaustive gates for DLI-best; per-node CPU models from
  the job logs.
- **Compare:** the 12 run rows' R, ci95, ci_bonferroni, decision, attained batches, per-batch X/Y, and the per-arm W
  and latency per batch.

## Input lists and output hashes

**Second analyzer.** The Qdrant side committed its independent analyzer for F-PG, M-PG and D-PG at `68ee3ff7e`
(`research/dli/final_benchmark/pg_task43_independent/`, hashes in its README) before any F-PG, M-PG or D-PG output
existed, from this request and the protocol only.

**Input lists.** Built on MetaCentrum by `tools/task43_make_inputs.py {fpg|dpg|mpg} $ROOT/a10-20261202 OUT.json`: one
entry per window or part (F-PG: workload, arm, sets, first and last evaluated batch, query range, job, `$ROOT` path and
the SHA-256 of its `SHA256SUMS`; D-PG: arm, S, query range, job, path; M-PG: the six builds, then the capped
evaluations). A run enters only if it completed with a verified `SHA256SUMS` and no `FAILED.json`; every other
submitted job is listed under `not_admitted` with its reason, and a list is analysed only when `complete` is true.
Each final list's SHA-256 is added here.

| Study | Input list (SHA-256) | PostgreSQL analysis output (SHA-256, committed before the Qdrant side opens it) |
|---|---|---|
| F-PG | `$A10/task43-fpg-inputs-20261210/fpg_inputs.json` `6c67d586eab967bd7d68cad077d5bac504b5267411abb1ca2f9ed96e793b9ce8` (complete: 363 windows, 78 cells, coverage 0 problems; 27 entries with partial `batches` ranges, 32 with `queries` ranges; 26399984 and 26400002 replaced by reruns 26437703 and 26408827; built by `task43_make_inputs.py` `85925f50…150d`, same directory, `SHA256SUMS`) | `$A10/task43-analysis-fpg-73327810c4c0-26446733.pbs-m1.metacentrum.cz/FPG.json` `af7b83d9942da59e64b129441a2592bc298f0056880376f62e446e07c9a5cba5` (job 26446733, exit 0, 1 h 15 min; analyzer `analyze_task43.py` `7d0057e5…b649`, builder `85925f50…150d`; its rebuilt `fpg_inputs.json` equals the published list `6c67d586…9ce8`; `OUTPUT_SHA256SUMS` verified) |
| M-PG | `$A10/task43-analysis-mpg/mpg_inputs.json` `510f7f946b2a4e7d5d1cecbd2e61df6b4078c6a1d2537c7708184feb7468e3c5` (complete: 6 builds, 6 full-memory B runs, 18 capped evaluations) | `$A10/task43-analysis-mpg/MPG.json` `b64713bdd93cdb1646a46d08b8c8d60c8bb46928a061b8e24301c8954269c713` (analyzer `analyze_task43.py` `7d0057e5…b649`, input builder `task43_make_inputs.py` `83c8603d…5c59`) |
| D-PG | `$A10/task43-analysis-dpg-43837e259613-26415851.pbs-m1.metacentrum.cz/dpg_inputs.json` `7eeb42fab0a0f6cc0b16aa82b8a00f7f8212cf7214f36d0511d00b2414d61b09` (complete: 25 parts; 26377809 replaced by its admitted rerun 26395824) | same directory, `DPG.json` `8d9e4bbbfd0cddf120f7dfb0bbf71177e3c45c2f04e068deda109952701c7d6f` (job 26415851) |

**M-PG: AGREED (9 December 2026).** Qdrant's independent output `475a1020620af22129c477cfd5c228da20f672e36607cca9657d24baaf5a8e4a`
(committed `5649bb2f7` before opening `MPG.json`), 859 values, 0 disagreements at 1e-9. **D-PG work cells: AGREED**
(618 values, identical decisions); latency cells wait for the single-cluster rerun.

**F-PG: AGREED (10 December 2026, 23:45).** The Qdrant side's independent output `02112576…` (job 26446734, committed
`fb62cb168` before it opened `FPG.json` `af7b83d9…`): families F-PG-A, B, IVF and CLI, all 77 comparisons, every value
within 1e-9, identical decisions (the only field difference: `decision_before_bound_rule` is empty on their side when
no bound applies); correlated rows: every R, interval and attained count equal. Record: Qdrant repository
`research/dli/final_benchmark/pg_task43_independent/README.md`, `c87a79bbf`. **Two coverage questions (no decision
affected), answered from this side:** (1) index-only ratios on the 5 correlated work rows: the request says "beside
every total-work ratio", which includes them; this analyzer attaches them only inside the four families — an omission
here, the Qdrant reading is the literal one. (2) Correlated latency rows (DLI-best vs HNSW and vs IVFFlat at
`cor_0.1` and `cor_0.01`): the protocol says only "descriptive rows only" and names no metric; this analyzer reports
work; the Qdrant side also reports latency for the pairs whose families compare latency. Unclear in the protocol:
**author decision**. Any added rows would come from a dated note, with both analyzers rerun on the same list.

**D-PG single-cluster rerun: input list published, work check FAILED, analysis held (11 December 2026, 02:15 UTC).**
All 25 rerun parts (26424103–26424127) complete. Directory `$A10/task43-dpg-rerun-20261211/` (`SHA256SUMS` there):
rerun list `dpg_rerun_inputs.json` `700da7bfb83656d49d14c18677a5593b568f3e1d8d287c5c9ed7bad71f3d955c` (complete, 25 of 25
admitted; builder `task43_make_inputs.py dpg-rerun` `c1df0046…edc3`), **checked against the original list**
`7eeb42fab0a0f6cc0b16aa82b8a00f7f8212cf7214f36d0511d00b2414d61b09`; check output `rerun_check.json`
`879efedb47c258691dedd7f2888ec9547b44298721bf817fccc7894d12c4ed02` (`dpg_rerun_check.py` `c570b785…edc3`). Result: every
part single-cluster; median `shard_client_ns − shard_server_ns` 0.65–2.81 ms on every shard (before 37–67 ms); work
and recall **equal in 6 of 20 DLI-best parts** (S = 1: 0–250, 250–500; S = 2: 375–500; S = 4: 0–125, 125–250,
375–500), **different in 14 DLI-best parts and all 5 HNSW parts** (training realisation and unseeded HNSW builds;
diagnosis note). Under the dated note of 9 December this stops the rerun before analysis: **no rerun analysis job
was submitted**; the author decides (see STATUS).

**D-PG rerun, descriptive sensitivity analysis: output published (11 December 2026, 18:10 UTC).** Job 26457242 (stage
`task43-analysis-stage-6810402`, analyzer `analyze_task43.py` `cee4ef08…`, study `dpg-rerun`; same estimator, decisions
"descriptive"), exit 0, 4 min 43 s. Directory `$A10/task43-analysis-dpg-rerun-681040246142-26457242.pbs-m1.metacentrum.cz/`:
rebuilt `dpg-rerun_inputs.json` `700da7bfb83656d49d14c18677a5593b568f3e1d8d287c5c9ed7bad71f3d955c` (= the published
rerun list; checked against the original list `7eeb42fa…1b09`), output `DPG-RERUN.json`
`41beee07d47c444ea936bc95b94e2f8da21f080cf8384160beef093a50c2efae`; `OUTPUT_SHA256SUMS` verified. Not opened.

**F-PG with the 9 added descriptive rows: output published (11 December 2026, 19:14 UTC).** Job 26457243 (stage
`task43-analysis-stage-6810402`, analyzer `cee4ef08…`; dated note of 11 December), exit 0, 1 h 6 min. Directory
`$A10/task43-analysis-fpg-681040246142-26457243.pbs-m1.metacentrum.cz/`: rebuilt `fpg_inputs.json` `6c67d586…9ce8`
(= the published list), output `FPG.json` `4bce38a6651d18e72748f91062210c2c2f1dcfca58e6261a295fd0d534aa1664`;
`OUTPUT_SHA256SUMS` verified. Against the agreed output `af7b83d9…`: the 77 decision comparisons are identical, the
10 correlated work rows are unchanged in every earlier field and now carry `index_only` (5 attained, 5 not attained),
4 correlated latency rows are added (DLI-best/HNSW and DLI-best/IVFFlat at `cor_0.1` and `cor_0.01`), `per_arm`
identical. For the Qdrant side's re-check of the 9 rows.

## Report back
For each family: AGREE or DISAGREE, the number of values checked, the maximum relative difference, and every mismatch.
