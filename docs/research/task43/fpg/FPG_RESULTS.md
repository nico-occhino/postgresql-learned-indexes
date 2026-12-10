# F-PG filtering results (PostgreSQL, 1M) — skeleton, no results yet

**Status: skeleton.** No number enters this document before the independent analyzer agrees with
`native/dli/experiments/analyze_task43.py fpg` (1e-9 relative on every value, identical decisions;
[cross-check request](../TASK43_CROSS_CHECK_REQUEST.md)). Tables are pasted from `tools/task43_tables.py`, which stamps
the source output's SHA-256 and the agreement.

- **Protocol.** [PREREGISTRATION_TASK43_DRAFT.md](../PREREGISTRATION_TASK43_DRAFT.md), "Filtering — F-PG", its
  amendments, the F-PG freeze (7 December 2026) and the dated notes on latency and F-PG-CLI.
- **Design.** W1 and W2 1M primary plans (seed 20261201), test panels of 1,000 queries, batches 1–20, independent
  selectivities 1–0.003 (W2 without 0.003) and W1 correlated 0.1, 0.01 (descriptive). Arms E1, DLI-best, HNSW, IVFFlat,
  CLI, C-CLI; fixed raw cap L, payload predicate, exact rerank; total work confirmatory, index-only descriptive.
- **Execution.** [Window plan](FPG_1M_WINDOW_PLAN_2026-12-07.md): 250 jobs in two waves; every job, failure and rerun
  is in the [manifest](../TASK43_FEASIBILITY_MANIFEST.md).

## 0. Jobs, gates and analysis
- **Execution (10 December 2026, admission dry run, no statistic computed):** 362 windows admitted —
  wave 1 (`fpg-primary-wave1-submissions.tsv`): 51 complete, 18 cut at 24 h and recovered at their cut (completed
  batches admitted, half-written batch excluded; `RECOVERY.json`), 9 W2 windows stopped by the delete-cleanup gate and
  admitted up to their stop; continuation 1: 62; continuation 2 (resumes of the ninth stopped window): 2;
  continuation 3: 219 (all exit 0); rerun 1: 26408827 (for 26400002, failed at start on zenon12). 26399984 (hung on an
  unreachable node) is replaced by the recorded rerun 26437703, pending. Coverage: 77 of 78 cells cover batches 0–20
  with query ranges tiling the panel and no overlap (C-CLI 20 and CLI 12 windows are query-range parts); the 78th
  waits for 26437703. Windows by arm: C-CLI 118, CLI 104, HNSW 48, E1 31, DLI-best 31, IVFFlat 30.
- **Disclosure (diagnosis note of 10 December):** 67 of 78 cells are split across windows; a later window rebuilds its
  index by replaying the earlier batches over identical live data, and E1/DLI-best replays train different models
  (training is not bit-reproducible across CPU generations), so those cells pool more than one training realisation;
  CLI/C-CLI replays reproduce their models; HNSW builds differ by design.
- In-job gates per window (membership, exhaustive known answer, named plans, accounting): *pending*.
- Analysis job, input list and output hashes; independent analyzer and agreement: *pending*.

## Provenance
- **First analyzer:** `native/dli/experiments/analyze_task43.py fpg` (`7d0057e5…b649`), job **26446733** (stage
  `task43-analysis-stage-7332781`), input list `task43-fpg-inputs-20261210/fpg_inputs.json` (`6c67d586…9ce8`,
  builder `85925f50…150d`); output `FPG.json` `af7b83d9942da59e64b129441a2592bc298f0056880376f62e446e07c9a5cba5` (job 26446733, exit 0; rebuilt list equal to the published one).
- **Independent analyzer (Qdrant side):** job 26446734, analyzer `13ece743…`, dated note `8e0321d32`: *pending*.
- **Agreement:** *pending* (1e-9 relative on every value, identical decisions). No value below is filled before it.

Every table is pasted from `tools/task43_tables.py` (which stamps the source SHA-256 and the agreement); `…` marks a
placeholder. R = paired batch-stratified ratio X / Y over the evaluated batches 1–20 (10,000 resamples, seed
20261204); W@0.90 under C1 (integer rule 10·S ≥ 9·n·k); latency = order statistic s[⌊n/2⌋] at the W@0.90 grid
point. **A2 bound rule:** a crossing at the highest grid point is an upper bound; a decision that depends on an upper
bound is "not decidable (upper bound)"; attainment below 80% of eligible batches makes the row descriptive.
**Limitation beside E1 and DLI-best cells:** 25 of the 26 E1/DLI-best cells pool more than one training realisation
(dated note and addendum, 10 December); those rows carry a "†" in the tables.

## 1. Family F-PG-A (11): R(DLI-best, E1), total work, F-A rule
| Workload | Selectivity | Metric | R | 95% interval | Bonferroni interval | Batches attained / eligible | Decision | Index-only R (descriptive) |
|---|---|---|---:|---|---|---|---|---:|
| W1 | 1 | work | … | … | … | … | … | … |
| W1 | 0.3 | work | … | … | … | … | … | … |
| W1 | 0.1 | work | … | … | … | … | … | … |
| W1 | 0.03 | work | … | … | … | … | … | … |
| W1 | 0.01 | work | … | … | … | … | … | … |
| W1 | 0.003 | work | … | … | … | … | … | … |
| W2 | 1 | work | … | … | … | … | … | … |
| W2 | 0.3 | work | … | … | … | … | … | … |
| W2 | 0.1 | work | … | … | … | … | … | … |
| W2 | 0.03 | work | … | … | … | … | … | … |
| W2 | 0.01 | work | … | … | … | … | … | … |

## 2. Family F-PG-B (22): R(DLI-best, HNSW), work and latency, §5.2 + A2
A work-only verdict against HNSW is never reported alone; each cell shows its work and latency rows together.
| Workload | Selectivity | Metric | R | 95% interval | Bonferroni interval | Batches attained / eligible | Decision | Index-only R (descriptive) |
|---|---|---|---:|---|---|---|---|---:|
| W1 | 1 | work | … | … | … | … | … | … |
| W1 | 1 | latency | … | … | … | … | … | … |
| W1 | 0.3 | work | … | … | … | … | … | … |
| W1 | 0.3 | latency | … | … | … | … | … | … |
| W1 | 0.1 | work | … | … | … | … | … | … |
| W1 | 0.1 | latency | … | … | … | … | … | … |
| W1 | 0.03 | work | … | … | … | … | … | … |
| W1 | 0.03 | latency | … | … | … | … | … | … |
| W1 | 0.01 | work | … | … | … | … | … | … |
| W1 | 0.01 | latency | … | … | … | … | … | … |
| W1 | 0.003 | work | … | … | … | … | … | … |
| W1 | 0.003 | latency | … | … | … | … | … | … |
| W2 | 1 | work | … | … | … | … | … | … |
| W2 | 1 | latency | … | … | … | … | … | … |
| W2 | 0.3 | work | … | … | … | … | … | … |
| W2 | 0.3 | latency | … | … | … | … | … | … |
| W2 | 0.1 | work | … | … | … | … | … | … |
| W2 | 0.1 | latency | … | … | … | … | … | … |
| W2 | 0.03 | work | … | … | … | … | … | … |
| W2 | 0.03 | latency | … | … | … | … | … | … |
| W2 | 0.01 | work | … | … | … | … | … | … |
| W2 | 0.01 | latency | … | … | … | … | … | … |

## 3. Family F-PG-IVF (22): R(DLI-best, IVFFlat), work and latency, §5.2 + A2
| Workload | Selectivity | Metric | R | 95% interval | Bonferroni interval | Batches attained / eligible | Decision | Index-only R (descriptive) |
|---|---|---|---:|---|---|---|---|---:|
| W1 | 1 | work | … | … | … | … | … | … |
| W1 | 1 | latency | … | … | … | … | … | … |
| W1 | 0.3 | work | … | … | … | … | … | … |
| W1 | 0.3 | latency | … | … | … | … | … | … |
| W1 | 0.1 | work | … | … | … | … | … | … |
| W1 | 0.1 | latency | … | … | … | … | … | … |
| W1 | 0.03 | work | … | … | … | … | … | … |
| W1 | 0.03 | latency | … | … | … | … | … | … |
| W1 | 0.01 | work | … | … | … | … | … | … |
| W1 | 0.01 | latency | … | … | … | … | … | … |
| W1 | 0.003 | work | … | … | … | … | … | … |
| W1 | 0.003 | latency | … | … | … | … | … | … |
| W2 | 1 | work | … | … | … | … | … | … |
| W2 | 1 | latency | … | … | … | … | … | … |
| W2 | 0.3 | work | … | … | … | … | … | … |
| W2 | 0.3 | latency | … | … | … | … | … | … |
| W2 | 0.1 | work | … | … | … | … | … | … |
| W2 | 0.1 | latency | … | … | … | … | … | … |
| W2 | 0.03 | work | … | … | … | … | … | … |
| W2 | 0.03 | latency | … | … | … | … | … | … |
| W2 | 0.01 | work | … | … | … | … | … | … |
| W2 | 0.01 | latency | … | … | … | … | … | … |

## 4. Family F-PG-CLI (22): R(CLI, DLI-best) and R(C-CLI, DLI-best), total work, §5.2 + A2
CLI latency is descriptive.
| Workload | Selectivity | Arm X | R | 95% interval | Bonferroni interval | Batches attained / eligible | Decision | Index-only R (descriptive) |
|---|---|---|---:|---|---|---|---|---:|
| W1 | 1 | CLI | … | … | … | … | … | … |
| W1 | 1 | C-CLI | … | … | … | … | … | … |
| W1 | 0.3 | CLI | … | … | … | … | … | … |
| W1 | 0.3 | C-CLI | … | … | … | … | … | … |
| W1 | 0.1 | CLI | … | … | … | … | … | … |
| W1 | 0.1 | C-CLI | … | … | … | … | … | … |
| W1 | 0.03 | CLI | … | … | … | … | … | … |
| W1 | 0.03 | C-CLI | … | … | … | … | … | … |
| W1 | 0.01 | CLI | … | … | … | … | … | … |
| W1 | 0.01 | C-CLI | … | … | … | … | … | … |
| W1 | 0.003 | CLI | … | … | … | … | … | … |
| W1 | 0.003 | C-CLI | … | … | … | … | … | … |
| W2 | 1 | CLI | … | … | … | … | … | … |
| W2 | 1 | C-CLI | … | … | … | … | … | … |
| W2 | 0.3 | CLI | … | … | … | … | … | … |
| W2 | 0.3 | C-CLI | … | … | … | … | … | … |
| W2 | 0.1 | CLI | … | … | … | … | … | … |
| W2 | 0.1 | C-CLI | … | … | … | … | … | … |
| W2 | 0.03 | CLI | … | … | … | … | … | … |
| W2 | 0.03 | C-CLI | … | … | … | … | … | … |
| W2 | 0.01 | CLI | … | … | … | … | … | … |
| W2 | 0.01 | C-CLI | … | … | … | … | … | … |

## 5. Descriptive (no decisions)
- **W1 correlated** (`test_cor_0.1`, `test_cor_0.01`): the same ratios for every arm pair, without decisions.
  | Selectivity | Pair | Metric | R | 95% interval | Batches attained |
  |---|---|---|---:|---|---|
  | 0.1 / 0.01 | DLI-best/E1, DLI-best/HNSW, DLI-best/IVFFlat, CLI/DLI-best, C-CLI/DLI-best | work (and latency) | … | … | … |
- Index-only work ratio (`index_scored`) and mean rerank count (`rerank_scored`) beside every total-work row.
- Per cell: batches with k_eff = 0 (excluded), upper-bound batches, unattained batches.

## 6. Limits
- **Training realisations:** E1 and DLI-best router training is not bit-reproducible across CPU generations; cells
  split across windows pool several realisations (dated note and addendum of 10 December; diagnosis
  `TRAINING_NONDETERMINISM_2026-12-10.md`). CLI/C-CLI replays reproduce their models.
- HNSW builds are random; each window or part builds its own graph (dated note of 7 December).
- Latency is within PostgreSQL only; no cross-engine latency ratio.
- The Task 4.3 build contains the DLI page leak (fixed only on the engineering branch): it costs space, not answers.
