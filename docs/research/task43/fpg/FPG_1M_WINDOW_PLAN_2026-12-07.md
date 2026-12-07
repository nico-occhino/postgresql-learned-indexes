# F-PG 1M primary window plan — 7 December 2026 (projection, not a measurement)

Inputs: the six 1M timing jobs 26364573–78 (W1 1M plan, 64 `val` queries as s = 1 at all 21 batches; all exit 0,
`driver_complete` true, SHA256SUMS verified for C-CLI) and the completed 100K rehearsal directories (one per arm and
set; the DLI-best/E1/IVFFlat correlated reruns replace the incomplete first attempts). Test panels: 1,000 queries per
set (`test.query_ids.u64`, 8,000 bytes), so the query factor is 1000/64 = 15.625.

Measured 1M timing totals (wall, h): E1 1.19, DLI-best 1.12, HNSW 0.99, IVFFlat 1.51, CLI 4.11, C-CLI 8.11.

## Method

Per batch b of the timing run: query part p(b) = summed request time of its rows plus an oracle allowance (DLI-best's
non-query wall at that batch, an upper bound because it also contains DLI-best ingestion); maintenance
m(b) = wall(b) − p(b), floored at 0.

- W1, set s: cost(b) = m(b) + r(s)·15.625·p(b), where r(s) is the 100K rehearsal cost of s relative to `ind_1` for
  that arm (wall ratio for single-set jobs; request-time share for the paired CLI/C-CLI jobs).
- W2 (100K live throughout): cost(b) = 15.625 × the arm's largest 100K rehearsal batch wall for s, every batch.
- Windows are packed greedily at batch boundaries so that 1.5 × (prefix replay Σ m + evaluated batches) ≤ 24 h,
  with the W1 m(b) used as the replay bound for both workloads.

## Result

230 windows and about **2,830 node-hours** for every cell except HNSW W1 `ind_0.003` (×1 projection; requests at most 24 h each). Windows per arm: E1 34,
DLI-best 25, HNSW 29, IVFFlat 38, CLI 43, C-CLI 61. Cells per arm: W1 independent 1, 0.3, 0.1, 0.03, 0.01, 0.003,
W1 correlated 0.1, 0.01 and W2 independent 1–0.01.

**Resolved (author decision, 7 December 2026): query-range parts.** HNSW W1 `ind_0.003` (100K cost ratio 20.1 × `ind_1`)
is packed batch by batch and a batch whose window would exceed 24 h after the 1.5 rule is split into equal test-query
parts (`QRANGE`, runner commit `c9b8914`): 20 jobs, windows b0-1, b2-3, then one batch each from b4 to b20, with b10
in two parts (0-500, 500-1000); the largest projection is 23.5 h (b18); about 234 node-hours (×1). The plan is therefore **250 jobs and about 3,070 node-hours**.

*Original finding:* HNSW W1 `ind_0.003`. Its late batches each project to more than 24 h after the 1.5 factor
(100K cost ratio about 20 × `ind_1`, with L = 40,000 at s = 0.003), so no batch-boundary split fits the 24 h rule. It
needs an author decision before the freeze (e.g. splitting a batch by query range as an execution-only amendment, or
recording the cell as not run). No knob, cap or query panel was changed.

Caveats: small-s cost ratios are measured at 100K and extrapolated to 1M; W2 uses its largest batch for every batch;
the oracle allowance double-counts DLI-best ingestion. Each window still runs under its own 24 h limit; a window that
overruns is recorded and resplit, never extended.

## Freeze

**F-PG frozen by the author, 7 December 2026**, on this window plan with the HNSW W1 `ind_0.003` query-range split
(amendment in `../PREREGISTRATION_TASK43_DRAFT.md`). Grids, caps, panels, gates, families and thresholds are those of the
prereg as amended to this date; none was set from test data. The freeze does not authorise the primary jobs: their job
list (250 jobs, about 3,070 projected node-hours) is submitted only on the author's explicit go.
