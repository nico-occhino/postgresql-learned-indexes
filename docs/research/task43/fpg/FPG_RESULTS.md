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

## 1. Family F-PG-A (11): R(DLI-best, E1), total work, F-A rule
*Pending agreement.*

## 2. Family F-PG-B (22): R(DLI-best, HNSW), work and latency, §5.2 + A2
*Pending agreement.* A work-only verdict against HNSW is never reported alone.

## 3. Family F-PG-IVF (22): R(DLI-best, IVFFlat), work and latency
*Pending agreement.*

## 4. Family F-PG-CLI (22): R(CLI, DLI-best) and R(C-CLI, DLI-best), total work
*Pending agreement.* CLI latency is descriptive.

## 5. Descriptive
- Index-only work ratio and mean rerank count beside every total-work row.
- W1 correlated 0.1 and 0.01: ratios without decisions.
- Batches with k_eff = 0 (excluded), upper-bound batches, unattained batches per cell.

## 6. Limits
- HNSW builds are random; each window or part builds its own graph (D-PG dated note; the same property here).
- Latency is within PostgreSQL only; no cross-engine latency ratio.
