# A14.3-PG: distributed CLI and C-CLI, released 17 December 2026

W1 (insert-only, 1M, seed 20261201), 1,000 test queries, batches 1–20, on S = 1, 2 and 4 PostgreSQL servers, one per machine.
Work is the sum over all shards. Latency is client time, including the fan-out and merge. Rules and family are the
[frozen ones](primary/FREEZE_2026-12-13.md) with the [analysis note](primary/ANALYSIS_NOTE_2026-12-15.md).

**Agreement.** Two separate analyzers give the same 16 decisions, and 2,338 numbers agree within 6e-16 relative, **after one
correction in the second analyzer** ([record](primary/A14_3_ANALYSIS_2026-12-17.md)).

## Summary

- **Sharding costs work and saves time.** On 2 servers CLI scores 1.37 times the vectors of one server, on 4 servers 2.02 times.
  C-CLI scores 1.57 and 2.53 times. Latency falls by 36–45% in all four cases.
- **Four servers barely help CLI over two:** its latency is 0.595 of one server's on 4 and 0.583 on 2. C-CLI still gains, 0.552 after
  0.640.
- **Against HNSW on the same servers:** worse everywhere. CLI does 9–12 times the work at 4.6–6.1 times the latency. C-CLI does
  4.5–5.4 times the work at 4.8–7.5 times the latency.
- **C-CLI is exploratory.** It does less work than CLI at every S, but is not faster: see the table per arm.

## Family D-CLI (size 16)

| Comparison | Work X/Y [95% CI] | Decision | Latency X/Y [95% CI] | Decision |
|---|---:|---|---:|---|
| CLI, S = 2 / S = 1 | 1.374 [1.351, 1.396] | worse | 0.583 [0.581, 0.584] | better |
| CLI, S = 4 / S = 1 | 2.022 [1.987, 2.055] | worse | 0.595 [0.594, 0.597] | better |
| C-CLI, S = 2 / S = 1 | 1.565 [1.545, 1.585] | worse | 0.640 [0.640, 0.641] | better |
| C-CLI, S = 4 / S = 1 | 2.525 [2.488, 2.551] | worse | 0.552 [0.551, 0.554] | better |
| CLI / HNSW, S = 2 | 11.7 [11.5, 12.0] † | worse | 6.078 [6.054, 6.098] † | worse |
| CLI / HNSW, S = 4 | 8.907 [8.749, 9.075] † | worse | 4.602 [4.585, 4.618] † | worse |
| C-CLI / HNSW, S = 2 | 5.405 [5.309, 5.512] † | worse | 7.471 [7.446, 7.493] † | worse |
| C-CLI / HNSW, S = 4 | 4.510 [4.441, 4.571] † | worse | 4.775 [4.759, 4.792] † | worse |

† HNSW already reaches 0.90 at its smallest setting in all 20 batches, so its true cost may be lower and the ratio may be too
small. This cannot reverse a *worse* decision. *Better* needs the interval below 0.95, *worse* above 1.05. Bonferroni
intervals are in `a14.3.json`.

## Per arm, mean over batches 1–20 (descriptive)

| Arm | S | Work, all shards | Latency, ms |
|---|---:|---:|---:|
| CLI | 1 | 11,849 | 28.94 |
| CLI | 2 | 16,280 | 16.86 |
| CLI | 4 | 23,962 | 17.23 |
| C-CLI | 1 | 4,805 | 32.36 |
| C-CLI | 2 | 7,521 | 20.73 |
| C-CLI | 4 | 12,132 | 17.88 |
| HNSW | 2 | 1,391 † | 2.77 |
| HNSW | 4 | 2,690 † | 3.74 |

## Beside Qdrant A14.3

Same stream and rule, but another sharding mechanism and other machines. No test compares the engines. Source: Qdrant
`RESULTS_A14_3_DISTRIBUTED_CLI.md` §1.

| Comparison | Work, PostgreSQL | Work, Qdrant | Latency, PostgreSQL | Latency, Qdrant |
|---|---:|---:|---:|---:|
| CLI, S = 2 / S = 1 | 1.374 | 1.405 | 0.583 | 0.771 |
| CLI, S = 4 / S = 1 | 2.022 | 2.015 | 0.595 | 0.576 |
| C-CLI, S = 2 / S = 1 | 1.565 | 1.523 | 0.640 | 0.824 |
| C-CLI, S = 4 / S = 1 | 2.525 | 2.466 | 0.552 | 0.795 |

All eight decisions are the same: more work, lower latency. Against HNSW, Qdrant's work rows are not decidable, because its HNSW
work was an upper bound and the ratios were below 1. They are *worse* here.

## Disclosures

- **Correction in the second analyzer.** Its first output (`a1b76343…`) differed in four latency ratios, the ones with S = 1 as
  the base. It had used server time at S = 1, while the note frozen on 15 December says client time. Work and all 16 decisions
  already agreed. It was corrected after the two outputs had been compared. The first output is kept.
- **Both sides compared the files.** This side repeated the comparison on 17 December with the same result: 2,338 numbers and all
  16 decisions. The page was written before that repeat, from the agreed Qdrant output.
- **Placement.** Every job ran on the `adan` cluster with EPYC 9554. Windows that had used machine `adan42` were repeated elsewhere, and the
  last one was moved once more ([note](primary/PLACEMENT_2026-12-16.md)).
- **Model loading is part of the latency (note of 17 December, after the release).** This build reads and decodes the routing model in every search.
  For C-CLI the model grows to 10.6 MB, and loading it is probably most of its latency at S = 1. Do not read "C-CLI is not faster than CLI"
  as a property of centroid routing ([evidence](A13_PG_FEASIBILITY_2026-12-17.md)). Work and recall are not affected.
- **S = 1 is not HNSW-matched:** the freeze has no HNSW comparison at S = 1.
