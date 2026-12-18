# A13-PG 10M check of the new code: measured costs

18 December 2026. Design `check10m.json`, commit `c1b7a27`, build 26616136, stage `inputs.sha256` `7280216a2762…`. Costs only, one run per
arm, validation queries. These are not thesis results and support no comparison between arms. Recall and work were not read.

**Gate 26616312 passed** (11.5 min): stall test 0.47 s alone and 0.45 s next to a busy process; stop and resume passed for all six arms.

| Arm | Job | Whole job | First 9.5M rows | Next 500,000 rows | Processor, trial → check |
|---|---|---|---|---|---|
| E1 | 26616313 | 98 → 61 min | 4,326 → 1,715 s (2.5 times faster) | 385 → 189 s | EPYC 9474F → the same |
| CLI | 26616314 | 109 → 95 min | 4,296 → 2,873 s (1.5 times faster) | 372 → **535 s (slower)** | EPYC 9555 → EPYC 9474F |

"Trial" is the run of 17 December with the old routing code and 8 training threads. Both jobs: exit 0, output checksums verified, saved and
restored archives identical, all gates of the design passed, live set of the second step `799d5246…`.
The two changes (routing code and 4 threads) were tested together; E1's gain is not split between them.

## CLI, by phase

| Phase | First 9.5M rows, trial → check | Next 500,000 rows, trial → check |
|---|---|---|
| Insert | 115 → 90 s | 14 → 9 s |
| Export of the membership | – | 113 → 186 s |
| Training | 2,646 → 2,214 s | 25 → 120 s |
| Index build or publication | 1,535 → 570 s | 221 → 220 s |

- The index build, which routes every row, is 2.7 times faster. Publishing a split does little routing and did not change.
- **The slower export and training of the second step are not explained.** The processors differ, 4 threads replace 8, and the trainer reads
  its rows from network storage. Reading is a likely cause: computing exact answers in E1's second step, which also reads the corpus from
  there, took 147 s instead of 29 s on the same processor model. This was not tested.

## E1 at 100M, estimated again
The exact merge schedule with unit costs fitted to this run gives 0.5 h for the first 9.5M rows (measured 0.48 h; the fit uses the same
run, so this is not an independent test). For 100M rows it gives **9 to 14 h** of maintenance instead of 23 h. The range is the cost per row
with 10,000 buckets, which no run has measured: 4.1 times that of 1,000 buckets (scratch loop) or 10 times (linear). The longest single
step is 0.9 to 1.4 h. Memory is unchanged, about 210 GB.
