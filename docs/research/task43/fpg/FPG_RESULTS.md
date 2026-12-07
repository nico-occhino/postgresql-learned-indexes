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
- Waves, job IDs, admitted windows and parts: *pending*.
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
