# F-PG re-plan from wave 1's measured times — 8 December 2026 (projection, not a measurement)

**Status: for the author's approval; nothing submitted.** Replaces the window plan of 7 December
([FPG_1M_WINDOW_PLAN_2026-12-07.md](FPG_1M_WINDOW_PLAN_2026-12-07.md)) for everything still to run.

## What wave 1 showed (status at 13:14 UTC, 8 December)
- 78 jobs: **23 finished and passed**; **8 W2 jobs stopped at the membership gate** (delete cleanup; fixed, see the
  protocol's execution-only amendment); **47 running**, of which **22 are projected to reach 24 h** and be cut.
- The 7 December plan sized windows from 64-query timing runs and 100K costs; per-batch time grows with the live set
  and was underestimated about 2–3× for the CLI arms and the large-L cells. A cell's measured evaluated-batch time fits
  e(b) ≈ a + c·b; e.g. W1 CLI ind_1 a = 4,759 s, c = 2,438 s per batch; W2 HNSW ind_0.01 a = 6,051 s, c = 2,695 s.

Projected cuts (window → first batch not completed): E1 W1 ind_1 b0–18 → 18; DLI-best W1 ind_1 b0–18 → 18, ind_0.3
b0–20 → 18, ind_0.1 b0–20 → 14; HNSW W2 ind_0.03 b0–17 → 14, ind_0.01 b0–7 → 6; IVFFlat W1 ind_0.1 b0–18 → 17, W2
ind_0.03 b0–20 → 19, ind_0.01 b0–20 → 15; CLI W1 ind_1, ind_0.3 → 7, ind_0.1, ind_0.03 → 9, ind_0.003 → 5, cor_0.1
→ 7, cor_0.01 → 6; C-CLI W1 ind_1, ind_0.3, ind_0.1, ind_0.01, cor_0.1, cor_0.01 → 7. The actual cut points are read
from each window's runtime ledger when it ends, and the plan is regenerated from them before submission.

## Admission (protocol, "F-PG partial windows")
Cut windows: completed batches admitted, the half-written batch excluded (`tools/fpg_recover.py`). The 8 gate-stopped
W2 windows: batches before the stop admitted (each passed the strict gate after its single VACUUM); they resume from
the stopping batch on the fixed runner. The input generator already admits them with their ranges (dry run: 23
complete, 8 gate-stopped with ranges 0:5, 0:9 or 0:15).

## Plan for everything still to run (`tools/fpg_replan.py`; output `fpg-primary-plan/replan.json` SHA-256
`af41bbd32494058c2a50eb9bc4e8e14060da16710f722dbf434ee385162f1837`)
Per cell, the batches after its last completed (or projected-completed) batch, packed into windows with
1.5 × (replay of the prefix + evaluated batches) ≤ 24 h; replay costs the arm's measured per-batch maintenance from
the 1M timing runs (training included for CLI and C-CLI); a batch that cannot fit alone is split into query parts.

| Workload / arm | Jobs | Node-hours (×1) |
|---|---:|---:|
| W1 C-CLI | 134 | 1,641 |
| W1 CLI | 110 | 1,267 |
| W1 HNSW | 27 | 316 |
| W1 IVFFlat | 14 | 161 |
| W1 E1 | 14 | 155 |
| W1 DLI-best | 13 | 120 |
| W2 HNSW | 18 | 206 |
| W2 C-CLI | 10 | 140 |
| W2 CLI | 10 | 123 |
| W2 E1 | 5 | 39 |
| W2 DLI-best | 5 | 32 |
| W2 IVFFlat | 3 | 27 |
| **Total** | **363** | **4,227 (6,340 with the 1.5 factor)** |

No window projects above 16.0 h (so ≤ 24 h after the 1.5 factor); 54 windows are split into 2 or 3 query parts; no
cell is infeasible. Wave 1 itself costs at most 1,396 node-hours (244 used by finished jobs; each of the 48 running
counted at its 24 h limit), so **F-PG in total ≈ 5,600 node-hours (×1), about 7,700 with the factor** — above the
7 December estimate of ~3,070 but well below 9,000–14,000.

## Dates (projection)
Wave 1 ran about 50 jobs concurrently. At 30–50 concurrent jobs, 4,227–6,340 node-hours take about 4–9 days of
wall time after submission. Submitted after the cut windows end (by about 9 December), the primary would finish
around **13–18 December**, then two-analyzer agreement — ahead of the ~10 January freeze. No cell needs to be reported
as not completed.

## Limits of this projection
Linear per-batch growth is fitted on early batches (as few as 5 for some cells) and extrapolated to batch 20; a
convex growth would make late windows longer than projected. The 1.5 factor is the margin; a window that still
overruns is recovered by the partial-window rule and its remainder resumed, never extended.
