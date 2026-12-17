# Page reuse in E1 and DLI-best, released 17 December 2026

The Task 4.3 build can reuse the pages that each index publication leaves behind, but our runs never switched this on. This
check asks what changes when it is on, and whether released studies must be rerun. Protocol, analysis rules, job list
and the failure report are on the branch `engineering/metrics-leak-20261216`, in `docs/research/task43/metrics/`.

**Agreement.** Two separate analyzers give the same four decisions, and 1,138 numbers agree within 3e-16 relative. `reuse.json`
`a6dbb50e…`, Qdrant `REUSE_PG_independent.json` `825dd918…`. This side repeated the comparison on
17 December over the 1,028 numbers that both files hold directly: all agree, with all four decisions.

## Summary

- **Smaller index:** 32–36% smaller on W1 and 11–15% on W2. No unreachable page remains in any run.
- **Same results:** answers, recall, work and every trained model are identical in all 48,000 row pairs.
- **Same speed within the fixed tolerance** of 0.95–1.05 in all four cells. **No released study needs a rerun.**
- **A defect was found and fixed.** With deletes, page reuse stopped DLI-best with an error. The fix is on the separate branch.

## Paired runs (B1): ArXiv, 1M, one run per setting and order on one server

| Workload | Arm | Index off, GB | Index on, GB | Change | Unreachable pages, off → on |
|---|---|---:|---:|---:|---:|
| W1 | E1 | 3.99 | 2.56 | −36% | 200,551 → 0 |
| W1 | DLI-best | 4.59 | 3.12 | −32% | 200,765 → 0 |
| W2 | E1 | 2.19 | 1.85 | −15% | 200,396 → 0 |
| W2 | DLI-best | 2.13 | 1.90 | −11% | 201,306 → 0 |

| Workload | Arm | Latency on / off [95% CI] | Reuse second | Reuse first | Rule |
|---|---|---:|---:|---:|---|
| W1 | E1 | 1.004 [0.998, 1.010] | 1.007 | 1.000 | within tolerance |
| W1 | DLI-best | 1.006 [1.003, 1.009] | 0.998 | 1.014 | within tolerance |
| W2 | E1 | 1.011 [1.008, 1.014] | 1.009 | 1.012 | within tolerance |
| W2 | DLI-best | 0.978 [0.977, 0.979] | 0.943 | 1.015 | within tolerance |

- The ratio is the geometric mean over batches 5, 10, 15 and 20 and five budgets. The interval resamples queries only.
- **W2, DLI-best: the two orders differ more than the interval suggests**, 0.943 and 1.015. The interval does not cover the effect
  of order or machine. The pooled value passes the rule as it was frozen.

## Memory caps (B2): the rebuilt 1M snapshots, warm pass 3

Arrows read "released M-PG run → with page reuse". Recall and scored vectors are equal in every pair.

| Arm | f | Cap, MiB | p50, ms | p95, ms | Read in the pass, GB |
|---|---:|---:|---:|---:|---:|
| E1 | 1 | 5,825 → 4,459 | 30.3 → 29.7 | 35.3 → 34.5 | 0.0 → 0.0 |
| E1 | ½ | 3,114 → 2,432 | 30.9 → 32.4 | 36.0 → 39.4 | 0.0 → 0.0 |
| E1 | ¼ | 1,759 → 1,418 | 72.3 → 174.6 | 199.2 → 352.8 | 6.6 → 16.5 |
| DLI-best | 1 | 6,392 → 4,997 | 27.5 → 27.1 | 31.3 → 31.0 | 0.0 → 0.0 |
| DLI-best | ½ | 3,398 → 2,701 | 27.5 → 28.5 | 31.5 → 32.8 | 0.0 → 0.0 |
| DLI-best | ¼ | 1,901 → 1,552 | 50.7 → 116.3 | 108.7 → 234.9 | 3.3 → 11.0 |

- **The same f now means a smaller cap.** The cap is `B + f·F`, and F fell by about a quarter (E1 5.68 → 4.25 GB, DLI-best 6.28 → 4.82 GB).
- At f = ¼ the cap therefore binds harder, and p50 is about 2.4 and 2.3 times the released value. **This is a tighter cap, not evidence
  that page reuse slows searches.** At f = 1 and ½ the times stay close to the released ones.
- Read these rows with the [used-footprint results](mpg/MPG_USED_FOOTPRINT_RESULTS.md), which correct the same bias another way.

## Limits

- One dataset and one stream seed for B1. Training used one thread, while the Task 4.3 runs used four.
- W2 DLI-best ran on the fixed build `d852ba0`, the other cells on the sealed build. Each cell compares both settings within one build.
- Attempt 1 of W2 DLI-best (26570760, 26570761) failed on the defect. None of its rows is used, not even the complete "off" half.
- The two W1 E1 jobs ran at the same time on one machine.
- B2 has one run per cell and no test. HNSW, IVFFlat, CLI and C-CLI have no such pages and were not rerun.
