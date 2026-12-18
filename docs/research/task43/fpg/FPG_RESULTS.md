# F-PG filtering results (PostgreSQL, 1M) — RELEASED

> **Correction to the reading of W2, 15 December 2026.** In these runs HNSW and IVFFlat were never vacuumed on W2, while
> DLI-best was. With the same cleanup on both sides DLI-best needs *more* work than IVFFlat at every selectivity
> (1.31–1.62) and is faster at only three of five. **Do not quote the W2 rows against HNSW or IVFFlat without the
> [matched-cleanup results](FPG_MATCHED_CLEANUP_RESULTS.md).** The released numbers and decisions below are unchanged.
> W1 and the rows among learned arms are not affected.

**Status: RELEASED, 11 December 2026.** Two analyzers agree on every row: the 77 decision comparisons (10 December;
Qdrant record `c87a79bbf`) and, after the author's dated note of 11 December, the 9 added descriptive correlated rows
(index-only beside the 5 correlated work rows, 4 correlated latency rows): 91/91 comparisons, 4,562 values at 1e-9,
differences representation only (Qdrant record `9413356f4`). Tables below come from `FPG.json` `af7b83d9…` (decision
families) and `4bce38a6…1664` (with the added rows; its 77 decision comparisons are identical).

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
- **First analyzer:** `native/dli/experiments/analyze_task43.py fpg`, jobs **26446733** (analyzer `7d0057e5…b649`;
  output `FPG.json` `af7b83d9942da59e64b129441a2592bc298f0056880376f62e446e07c9a5cba5`) and **26457243** (analyzer
  `cee4ef08…`, the 9 added descriptive rows; output `FPG.json` `4bce38a6651d18e72748f91062210c2c2f1dcfca58e6261a295fd0d534aa1664`),
  input list `task43-fpg-inputs-20261210/fpg_inputs.json` `6c67d586…9ce8` (builder `85925f50…150d`) for both.
- **Independent analyzer (Qdrant side):** job 26446734 (`13ece743…`, dated note `8e0321d32`, output `02112576…`,
  committed `fb62cb168` before opening ours), and the 9-row re-check (record `9413356f4`).
- **Agreement:** 77 decision comparisons (values at 1e-9, identical decisions; `c87a79bbf`); 91/91 comparisons and
  4,562 values with the added rows (`9413356f4`).

Every table is pasted from `tools/task43_tables.py` (which stamps the source SHA-256 and the agreement); `…` marks a
placeholder. R = paired batch-stratified ratio X / Y over the evaluated batches 1–20 (10,000 resamples, seed
20261204); W@0.90 under C1 (integer rule 10·S ≥ 9·n·k); latency = order statistic s[⌊n/2⌋] at the W@0.90 grid
point. **A2 bound rule:** a crossing at the highest grid point is an upper bound; a decision that depends on an upper
bound is "not decidable (upper bound)"; attainment below 80% of eligible batches makes the row descriptive.
**Limitation beside E1 and DLI-best cells:** 25 of the 26 E1/DLI-best cells pool more than one training realisation
(dated note and addendum, 10 December); those rows carry a "†" in the tables.

## Summary of the agreed decisions (77)
| Family | Decisions |
|---|---|
| F-PG-A (11): DLI-best / E1, total work, F-A rule | **supported in 11 of 11** |
| F-PG-B (22): DLI-best / HNSW, work and latency | **worse 7** (work W1 s = 1, 0.3, 0.1, 0.03, 0.003; latency W1 0.3, 0.1), **not decidable (upper bound) 15** (all W2 rows; W1 work 0.01 and W1 latency 1, 0.03, 0.01, 0.003) |
| F-PG-IVF (22): DLI-best / IVFFlat, work and latency | **better 13** (all 10 W2 rows; W1 latency 0.1, 0.03, 0.003), **worse 6** (W1 work 0.03, 0.01, 0.003; W1 latency 1, 0.3, 0.01), equivalent 1 (W1 work 0.3), inconclusive 2 (W1 work 1, 0.1). **The ten W2 verdicts used an uncleaned control; see the correction above** |
| F-PG-CLI (22): CLI / DLI-best and C-CLI / DLI-best, total work | **C-CLI better in 11 of 11**; CLI better 6 (s ≥ 0.1 in both workloads), equivalent 3 (W1 0.03, W2 0.03, W2 0.01), worse 2 (W1 0.01, 0.003) |

## Analysis
- **DLI-best against E1 (F-PG-A).** Under a payload filter DLI-best needs less total work than E1 at matched filtered
  recall in every cell: R = 0.735–0.872 on W1 and 0.635–0.860 on W2, every interval below 1. The advantage is
  largest at mid selectivities (W2 0.3 and 0.1: 0.64) and shrinks at the narrowest filters (W1 0.003: 0.872; W2 0.01:
  0.860), where the fixed raw cap L grows and the filter, not routing, dominates the work. Index-only ratios follow
  the totals within 0.03, so rerank does not change the picture. **(Limitation: 25 of the 26 E1/DLI-best cells pool
  more than one training realisation; † in the protocol's addendum.)**
- **DLI-best against HNSW (F-PG-B).** On W1, wherever a decision exists DLI-best does more work than HNSW (R
  1.43–2.69) and, at 0.3 and 0.1, is slower (1.45, 3.06). Every W2 row and most W1 latency rows are not decidable:
  an arm's W@0.90 is only an upper bound there (its crossing falls at the highest grid point, A2), so the small ratios
  on W2 (work 0.20–0.37, latency 0.05–0.10) must not be read as DLI-best winning. A work-only verdict against HNSW is
  never reported alone.
- **DLI-best against IVFFlat (F-PG-IVF).** On W2 the released ratios favour DLI-best on work (0.23–0.33) and latency
  (0.12–0.24), but against an IVFFlat index that kept every deleted entry. **With matched cleanup the work result reverses**
  (1.31–1.62) and latency splits: lower at 1, 0.1 and 0.03, higher at 0.3 and 0.01
  ([descriptive](FPG_MATCHED_CLEANUP_RESULTS.md)). On W1 the two are close on work (0.30 equivalent; 1.04–1.20, worse at 0.03 and narrower) and split on
  latency (better at 0.1, 0.03, 0.003; worse at 1, 0.3, 0.01).
- **CLI arms against DLI-best (F-PG-CLI).** C-CLI needs 31–70% of DLI-best's work in every cell, its advantage
  shrinking as the filter narrows (W1 0.310 at s = 1 to 0.578 at 0.003). CLI is better at s ≥ 0.1, equivalent around
  0.03, and worse at the narrowest W1 filters (1.09).
- **Relation to Qdrant (A10.1 / A14.4; within-engine shapes only).** Qdrant's A10.1 found DLI-best's edge over E1
  down to 10% selectivity and HNSW leading wherever decidable; PostgreSQL shows the DLI-best/E1 edge in all 11 cells
  (down to 0.3%) and HNSW leading on W1 wherever decidable. C-CLI's work advantage over DLI-best (0.31–0.70 here) is in
  the range of Qdrant A14.4's F-CLI (0.24–0.51 at s ≥ 0.1). No cross-engine ratio is formed
  ([cross-engine table](../../CROSS_ENGINE_TABLE.md)).

## 1. Family F-PG-A (11): R(DLI-best, E1), total work, F-A rule
| Family | X / Y | Cell | Metric | R | 95% CI | Decision | Attained |
|---|---|---|---|---|---|---|---|
| F-PG-A | DLI-best / E1 | W1 ind_1 | work | 0.803 | [0.795, 0.813] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.795 | [0.786, 0.804] | descriptive | |
| F-PG-A | DLI-best / E1 | W1 ind_0.3 | work | 0.757 | [0.750, 0.766] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.755 | [0.748, 0.764] | descriptive | |
| F-PG-A | DLI-best / E1 | W1 ind_0.1 | work | 0.735 | [0.727, 0.742] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.734 | [0.726, 0.742] | descriptive | |
| F-PG-A | DLI-best / E1 | W1 ind_0.03 | work | 0.754 | [0.748, 0.760] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.753 | [0.747, 0.760] | descriptive | |
| F-PG-A | DLI-best / E1 | W1 ind_0.01 | work | 0.792 | [0.786, 0.798] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.792 | [0.786, 0.797] | descriptive | |
| F-PG-A | DLI-best / E1 | W1 ind_0.003 | work | 0.872 | [0.867, 0.878] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.872 | [0.867, 0.877] | descriptive | |
| F-PG-A | DLI-best / E1 | W2 ind_1 | work | 0.686 | [0.680, 0.695] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.659 | [0.653, 0.668] | descriptive | |
| F-PG-A | DLI-best / E1 | W2 ind_0.3 | work | 0.637 | [0.632, 0.644] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.631 | [0.625, 0.638] | descriptive | |
| F-PG-A | DLI-best / E1 | W2 ind_0.1 | work | 0.635 | [0.632, 0.640] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.633 | [0.630, 0.638] | descriptive | |
| F-PG-A | DLI-best / E1 | W2 ind_0.03 | work | 0.729 | [0.724, 0.734] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.728 | [0.723, 0.733] | descriptive | |
| F-PG-A | DLI-best / E1 | W2 ind_0.01 | work | 0.860 | [0.857, 0.862] | supported | 20/20 |
|  | (index-only work, descriptive) | | work | 0.860 | [0.857, 0.862] | descriptive | |

## 2. Family F-PG-B (22): R(DLI-best, HNSW), work and latency, §5.2 + A2

**W2 control rows.** Only the learned arm ran VACUUM after batches with deletes.
See the [limitation](FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md) and
[descriptive matched-cleanup sensitivity](SENSITIVITY_AGREEMENT_REQUEST.md).
The released estimates and decisions stand.
| Family | X / Y | Cell | Metric | R | 95% CI | Decision | Attained |
|---|---|---|---|---|---|---|---|
| F-PG-B | DLI-best / HNSW | W1 ind_1 | work | 1.705 ‡ | [1.680, 1.731] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 1.776 ‡ | [1.749, 1.804] | descriptive | |
| F-PG-B | DLI-best / HNSW | W1 ind_1 | latency | 0.502 ‡ | [0.497, 0.507] | not decidable (upper bound) | 20/20 |
| F-PG-B | DLI-best / HNSW | W1 ind_0.3 | work | 2.285 ‡ | [2.249, 2.322] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 2.324 ‡ | [2.287, 2.361] | descriptive | |
| F-PG-B | DLI-best / HNSW | W1 ind_0.3 | latency | 1.454 ‡ | [1.441, 1.467] | worse | 20/20 |
| F-PG-B | DLI-best / HNSW | W1 ind_0.1 | work | 2.687 ‡ | [2.643, 2.732] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 2.705 ‡ | [2.661, 2.750] | descriptive | |
| F-PG-B | DLI-best / HNSW | W1 ind_0.1 | latency | 3.063 ‡ | [3.031, 3.092] | worse | 20/20 |
| F-PG-B | DLI-best / HNSW | W1 ind_0.03 | work | 1.497 ‡ | [1.478, 1.516] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 1.498 ‡ | [1.480, 1.518] | descriptive | |
| F-PG-B | DLI-best / HNSW | W1 ind_0.03 | latency | 0.286 ‡ | [0.285, 0.288] | not decidable (upper bound) | 20/20 |
| F-PG-B | DLI-best / HNSW | W1 ind_0.01 | work | 1.032 ‡ | [1.020, 1.044] | not decidable (upper bound) | 20/20 |
|  | (index-only work, descriptive) | | work | 1.032 ‡ | [1.020, 1.044] | descriptive | |
| F-PG-B | DLI-best / HNSW | W1 ind_0.01 | latency | 0.387 ‡ | [0.386, 0.389] | not decidable (upper bound) | 20/20 |
| F-PG-B | DLI-best / HNSW | W1 ind_0.003 | work | 1.433 ‡ | [1.417, 1.448] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 1.434 ‡ | [1.418, 1.449] | descriptive | |
| F-PG-B | DLI-best / HNSW | W1 ind_0.003 | latency | 0.383 ‡ | [0.382, 0.384] | not decidable (upper bound) | 20/20 |
| F-PG-B | DLI-best / HNSW | W2 ind_1 | work | 0.199 ‡ | [0.196, 0.202] | not decidable (upper bound) | 20/20 |
|  | (index-only work, descriptive) | | work | 0.180 ‡ | [0.177, 0.183] | descriptive | |
| F-PG-B | DLI-best / HNSW | W2 ind_1 | latency | 0.054 ‡ | [0.054, 0.055] | not decidable (upper bound) | 20/20 |
| F-PG-B | DLI-best / HNSW | W2 ind_0.3 | work | 0.250 ‡ | [0.247, 0.253] | not decidable (upper bound) | 20/20 |
|  | (index-only work, descriptive) | | work | 0.244 ‡ | [0.241, 0.248] | descriptive | |
| F-PG-B | DLI-best / HNSW | W2 ind_0.3 | latency | 0.070 ‡ | [0.070, 0.071] | not decidable (upper bound) | 20/20 |
| F-PG-B | DLI-best / HNSW | W2 ind_0.1 | work | 0.297 ‡ | [0.294, 0.300] | not decidable (upper bound) | 20/20 |
|  | (index-only work, descriptive) | | work | 0.295 ‡ | [0.292, 0.298] | descriptive | |
| F-PG-B | DLI-best / HNSW | W2 ind_0.1 | latency | 0.072 ‡ | [0.072, 0.073] | not decidable (upper bound) | 20/20 |
| F-PG-B | DLI-best / HNSW | W2 ind_0.03 | work | 0.265 ‡ | [0.262, 0.268] | not decidable (upper bound) | 20/20 |
|  | (index-only work, descriptive) | | work | 0.264 ‡ | [0.260, 0.267] | descriptive | |
| F-PG-B | DLI-best / HNSW | W2 ind_0.03 | latency | 0.091 ‡ | [0.091, 0.092] | not decidable (upper bound) | 20/20 |
| F-PG-B | DLI-best / HNSW | W2 ind_0.01 | work | 0.369 ‡ | [0.366, 0.372] | not decidable (upper bound) | 20/20 |
|  | (index-only work, descriptive) | | work | 0.368 ‡ | [0.366, 0.371] | descriptive | |
| F-PG-B | DLI-best / HNSW | W2 ind_0.01 | latency | 0.099 ‡ | [0.099, 0.099] | not decidable (upper bound) | 20/20 |

## 3. Family F-PG-IVF (22): R(DLI-best, IVFFlat), work and latency, §5.2 + A2

**W2 control rows.** Only the learned arm ran VACUUM after batches with deletes.
See the [limitation](FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md) and
[descriptive matched-cleanup sensitivity](SENSITIVITY_AGREEMENT_REQUEST.md).
The released estimates and decisions stand.
| Family | X / Y | Cell | Metric | R | 95% CI | Decision | Attained |
|---|---|---|---|---|---|---|---|
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_1 | work | 1.038 | [1.023, 1.057] | inconclusive | 20/20 |
|  | (index-only work, descriptive) | | work | 1.041 | [1.024, 1.061] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_1 | latency | 1.075 | [1.069, 1.081] | worse | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.3 | work | 1.036 | [1.019, 1.048] | equivalent | 20/20 |
|  | (index-only work, descriptive) | | work | 1.036 | [1.019, 1.049] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.3 | latency | 1.084 | [1.079, 1.090] | worse | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.1 | work | 1.056 | [1.038, 1.077] | inconclusive | 20/20 |
|  | (index-only work, descriptive) | | work | 1.056 | [1.038, 1.077] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.1 | latency | 0.716 | [0.713, 0.720] | better | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.03 | work | 1.072 | [1.061, 1.084] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 1.072 | [1.062, 1.084] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.03 | latency | 0.676 | [0.673, 0.679] | better | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.01 | work | 1.081 | [1.071, 1.092] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 1.082 | [1.072, 1.092] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.01 | latency | 1.183 | [1.181, 1.187] | worse | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.003 | work | 1.197 | [1.186, 1.207] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 1.197 | [1.186, 1.208] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W1 ind_0.003 | latency | 0.532 | [0.531, 0.534] | better | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_1 | work | 0.325 | [0.319, 0.333] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.299 | [0.293, 0.306] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_1 | latency | 0.166 | [0.165, 0.167] | better | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_0.3 | work | 0.284 | [0.281, 0.287] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.278 | [0.275, 0.281] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_0.3 | latency | 0.244 | [0.243, 0.245] | better | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_0.1 | work | 0.252 | [0.249, 0.255] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.250 | [0.248, 0.254] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_0.1 | latency | 0.154 | [0.153, 0.154] | better | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_0.03 | work | 0.241 | [0.238, 0.243] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.240 | [0.237, 0.242] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_0.03 | latency | 0.119 | [0.119, 0.119] | better | 20/20 |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_0.01 | work | 0.231 | [0.230, 0.232] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.230 | [0.229, 0.232] | descriptive | |
| F-PG-IVF | DLI-best / IVFFlat | W2 ind_0.01 | latency | 0.203 | [0.203, 0.204] | better | 20/20 |

## 4. Family F-PG-CLI (22): R(CLI, DLI-best) and R(C-CLI, DLI-best), total work, §5.2 + A2
| Family | X / Y | Cell | Metric | R | 95% CI | Decision | Attained |
|---|---|---|---|---|---|---|---|
| F-PG-CLI | CLI / DLI-best | W1 ind_1 | work | 0.696 | [0.684, 0.709] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.679 | [0.666, 0.693] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W1 ind_0.3 | work | 0.763 | [0.751, 0.776] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.760 | [0.747, 0.773] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W1 ind_0.1 | work | 0.837 | [0.824, 0.850] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.837 | [0.823, 0.849] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W1 ind_0.03 | work | 0.982 | [0.969, 0.994] | equivalent | 20/20 |
|  | (index-only work, descriptive) | | work | 0.982 | [0.969, 0.994] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W1 ind_0.01 | work | 1.087 | [1.077, 1.098] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 1.087 | [1.077, 1.099] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W1 ind_0.003 | work | 1.092 | [1.084, 1.100] | worse | 20/20 |
|  | (index-only work, descriptive) | | work | 1.092 | [1.084, 1.100] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W2 ind_1 | work | 0.789 | [0.779, 0.798] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.761 | [0.750, 0.771] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W2 ind_0.3 | work | 0.829 | [0.819, 0.838] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.824 | [0.814, 0.833] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W2 ind_0.1 | work | 0.855 | [0.846, 0.862] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.854 | [0.845, 0.861] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W2 ind_0.03 | work | 0.972 | [0.964, 0.981] | equivalent | 20/20 |
|  | (index-only work, descriptive) | | work | 0.972 | [0.964, 0.980] | descriptive | |
| F-PG-CLI | CLI / DLI-best | W2 ind_0.01 | work | 0.960 | [0.955, 0.964] | equivalent | 20/20 |
|  | (index-only work, descriptive) | | work | 0.959 | [0.955, 0.964] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W1 ind_1 | work | 0.310 | [0.306, 0.315] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.271 | [0.267, 0.276] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W1 ind_0.3 | work | 0.322 | [0.318, 0.327] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.313 | [0.309, 0.318] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W1 ind_0.1 | work | 0.386 | [0.381, 0.391] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.384 | [0.379, 0.388] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W1 ind_0.03 | work | 0.465 | [0.459, 0.469] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.463 | [0.458, 0.468] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W1 ind_0.01 | work | 0.531 | [0.527, 0.536] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.531 | [0.526, 0.535] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W1 ind_0.003 | work | 0.578 | [0.574, 0.582] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.578 | [0.574, 0.582] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W2 ind_1 | work | 0.509 | [0.503, 0.514] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.445 | [0.439, 0.450] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W2 ind_0.3 | work | 0.496 | [0.491, 0.501] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.481 | [0.476, 0.486] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W2 ind_0.1 | work | 0.568 | [0.561, 0.572] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.564 | [0.558, 0.568] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W2 ind_0.03 | work | 0.637 | [0.632, 0.643] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.635 | [0.631, 0.641] | descriptive | |
| F-PG-CLI | C-CLI / DLI-best | W2 ind_0.01 | work | 0.701 | [0.698, 0.704] | better | 20/20 |
|  | (index-only work, descriptive) | | work | 0.700 | [0.697, 0.704] | descriptive | |

‡ an upper bound on X or Y in at least one used batch (A2); the decision column applies the bound rule. Index-only
lines are descriptive.

## 5. Descriptive (no decisions)
**W1 correlated sets** (`test_cor_0.1`, `test_cor_0.01`; coverage gate amendment of 6 December: descriptive only).
At `cor_0.1` no pair attains 0.90 in any batch (0/20). At `cor_0.01`, from 2–3 attained batches of 20:

| X / Y | Metric | R | 95% interval | Index-only R | Batches attained |
|---|---|---:|---|---:|---:|
| DLI-best / E1 | work | 0.973 | [0.961, 0.980] | 0.973 | 3/20 |
| DLI-best / HNSW | work | 1.778 ‡ | [1.697, 1.853] | 1.780 | 2/20 |
| DLI-best / HNSW | latency | 0.606 ‡ | [0.602, 0.612] | — | 2/20 |
| DLI-best / IVFFlat | work | 1.111 | [1.086, 1.133] | 1.111 | 3/20 |
| DLI-best / IVFFlat | latency | 1.039 | [1.031, 1.045] | — | 3/20 |
| CLI / DLI-best | work | 0.874 | [0.806, 0.907] | 0.873 | 3/20 |
| C-CLI / DLI-best | work | 0.860 | [0.790, 0.895] | 0.860 | 3/20 |

Read with care: two or three attained batches decide each correlated row (attainment far below 80%), so these are
descriptive only. Index-only ratios beside every total-work row of §1–§4 are in the family tables.

## 6. Limits
- **Training realisations:** E1 and DLI-best router training is not bit-reproducible across CPU generations; cells
  split across windows pool several realisations (dated note and addendum of 10 December; diagnosis
  `TRAINING_NONDETERMINISM_2026-12-10.md`). CLI/C-CLI replays reproduce their models.
- HNSW builds are random; each window or part builds its own graph (dated note of 7 December).
- Latency is within PostgreSQL only; no cross-engine latency ratio.
- **Page reuse was off** in E1 and DLI-best, so their indexes keep unreachable pages: this costs space, not answers.
  *Corrected 18 December 2026:* this line said that the fix existed only on the engineering branch. The build contains it, but our
  runs never switched it on. A [separate check](../PAGE_REUSE_RESULTS.md) (ArXiv, 1M, no filters) found identical answers and work, and
  latency within the 5% tolerance. The filtered runs themselves were not repeated.
