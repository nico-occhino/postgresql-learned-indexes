# A12-PG secondary measures — released as descriptive, 15 December 2026

Derived from the released F-PG, D-PG and M-PG rows under the [frozen protocol](A12_PG_FREEZE_CANDIDATE.md). No new runs, no
decisions. Job 26503971, `A12-PG.json` `afac786b…`.

**Agreement.** Two analyzers: 14,971 numbers equal at 1e-9 (Qdrant record `3f65cf367`), after settling one field name.

**Field name (author, 15 December).** Both sides published `service.search_s`, which the exchange format names but does not
define. They computed two different, correct quantities. Both are kept under their own names:

| Name | Meaning | In the original PostgreSQL file | In the original Qdrant file |
|---|---|---|---|
| `search_p50_mean_s` | mean over batches of the median query time | `search_s` | from its per-batch medians |
| `search_mean_s` | mean over batches of the mean query time, 1 / QPS | 1 / `qps` | `search_s` |

The frozen cost formula uses the median, and both sides applied it. The original files are unchanged. Each side
also wrote a copy with only this key renamed: `A12-PG-renamed.json` `606929aa…` (brno2,
`lmi-metacentrum/pg-analysis-a12-renamed-20261215/`, [hash](analysis-commitments-20261215/RENAMED_OUTPUT_SHA256SUMS)) and
Qdrant's `A12_PG_independent_renamed.json` `b5b002da…` (`e0e622fad`). The renamed files agree: 14,887
numbers and 1,958 other values equal, and each side's field recomputed from the other's per-batch values in all 84
cells (Qdrant record `52bfd24fe`).

**How to read the tables.** Time and QPS are at the first setting that reaches 0.90 recall, one query at a time. Recall at
50K is interpolated at 50,000 scored vectors. Where an arm's whole grid stays below that work, recall at its largest
setting is listed as capped instead. A dash means not available.

## Filtered search (F-PG, server time)
† Control never vacuumed on W2. Use the [matched-cleanup results](fpg/FPG_MATCHED_CLEANUP_RESULTS.md) for any comparison.

| Workload | Selectivity | Arm | Recall at 50K | Capped recall (batches) | QPS | `search_p50_mean_s`, ms | `search_mean_s`, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| W1 | 1 | E1 | 0.960 | — | 44.3 | 21.34 | 22.57 |
| W1 | 1 | DLI-best | 0.970 | — | 53.7 | 18.35 | 18.62 |
| W1 | 1 | HNSW | — | 0.997 (20) | 25.9 | 36.54 | 38.64 |
| W1 | 1 | IVFFlat | 0.973 | — | 58.0 | 17.07 | 17.23 |
| W1 | 1 | CLI | 0.977 | — | 38.8 | 25.05 | 25.75 |
| W1 | 1 | C-CLI | 0.994 | — | 34.4 | 28.98 | 29.07 |
| W1 | 0.3 | E1 | 0.943 | — | 44.5 | 22.26 | 22.47 |
| W1 | 0.3 | DLI-best | 0.958 | — | 44.3 | 22.19 | 22.56 |
| W1 | 0.3 | HNSW | — | 0.994 (20) | 63.2 | 15.25 | 15.83 |
| W1 | 0.3 | IVFFlat | 0.959 | — | 48.4 | 20.46 | 20.64 |
| W1 | 0.3 | CLI | 0.966 | — | 16.7 | 59.16 | 59.87 |
| W1 | 0.3 | C-CLI | 0.990 | — | 27.0 | 36.43 | 37.09 |
| W1 | 0.1 | E1 | 0.920 | — | 36.6 | 27.14 | 27.32 |
| W1 | 0.1 | DLI-best | 0.941 | — | 27.6 | 36.04 | 36.22 |
| W1 | 0.1 | HNSW | — | 0.997 (20) | 64.5 | 11.76 | 15.51 |
| W1 | 0.1 | IVFFlat | 0.946 | — | 19.7 | 50.33 | 50.73 |
| W1 | 0.1 | CLI | 0.950 | — | 9.3 | 106.35 | 107.53 |
| W1 | 0.1 | C-CLI | 0.983 | — | 26.1 | 38.09 | 38.32 |
| W1 | 0.03 | E1 | 0.873 | — | 13.5 | 73.56 | 73.95 |
| W1 | 0.03 | DLI-best | 0.908 | — | 21.8 | 45.21 | 45.91 |
| W1 | 0.03 | HNSW | — | 0.996 (20) | 6.5 | 157.98 | 153.51 |
| W1 | 0.03 | IVFFlat | 0.915 | — | 15.1 | 66.93 | 66.39 |
| W1 | 0.03 | CLI | 0.911 | — | 5.0 | 200.69 | 201.30 |
| W1 | 0.03 | C-CLI | 0.967 | — | 8.1 | 122.27 | 124.08 |
| W1 | 0.01 | E1 | 0.787 | — | 4.9 | 201.68 | 203.02 |
| W1 | 0.01 | DLI-best | 0.844 | — | 6.4 | 156.50 | 156.72 |
| W1 | 0.01 | HNSW | — | — | 2.6 | 404.47 | 389.92 |
| W1 | 0.01 | IVFFlat | 0.857 | — | 7.7 | 132.24 | 130.54 |
| W1 | 0.01 | CLI | 0.842 | — | 3.2 | 314.96 | 316.21 |
| W1 | 0.01 | C-CLI | 0.925 | — | 4.0 | 243.26 | 247.07 |
| W1 | 0.003 | E1 | 0.632 | — | 2.6 | 387.10 | 387.78 |
| W1 | 0.003 | DLI-best | 0.709 | — | 4.3 | 231.32 | 234.51 |
| W1 | 0.003 | HNSW | — | — | 1.6 | 604.02 | 610.96 |
| W1 | 0.003 | IVFFlat | 0.756 | — | 2.3 | 434.67 | 434.94 |
| W1 | 0.003 | CLI | 0.704 | — | 1.2 | 834.23 | 836.86 |
| W1 | 0.003 | C-CLI | 0.818 | — | 1.7 | 565.09 | 571.58 |
| W2 | 1 | E1 | 0.994 | — | 60.7 | 16.33 | 16.47 |
| W2 | 1 | DLI-best | 0.996 | — | 141.1 | 7.01 | 7.09 |
| W2 | 1 | HNSW † | 0.997 (1/20) | 0.998 (11) | 7.9 | 128.85 | 126.80 |
| W2 | 1 | IVFFlat † | 0.951 | — | 22.4 | 42.29 | 44.62 |
| W2 | 1 | CLI | 0.998 | — | 78.3 | 12.63 | 12.77 |
| W2 | 1 | C-CLI | 0.999 | — | 104.8 | 9.30 | 9.54 |
| W2 | 0.3 | E1 | 0.990 | — | 68.4 | 14.50 | 14.61 |
| W2 | 0.3 | DLI-best | 0.994 | — | 117.6 | 8.34 | 8.50 |
| W2 | 0.3 | HNSW † | 0.997 (1/20) | 0.998 (11) | 8.4 | 118.97 | 118.47 |
| W2 | 0.3 | IVFFlat † | 0.929 | — | 30.1 | 34.14 | 33.25 |
| W2 | 0.3 | CLI | 0.996 | — | 92.3 | 10.78 | 10.83 |
| W2 | 0.3 | C-CLI | 0.998 | — | 84.9 | 11.26 | 11.78 |
| W2 | 0.1 | E1 | 0.983 | — | 60.0 | 16.54 | 16.66 |
| W2 | 0.1 | DLI-best | 0.990 | — | 94.2 | 10.44 | 10.62 |
| W2 | 0.1 | HNSW † | 0.989 (1/20) | 0.994 (9) | 7.2 | 144.22 | 139.36 |
| W2 | 0.1 | IVFFlat † | 0.888 | — | 15.2 | 68.03 | 66.00 |
| W2 | 0.1 | CLI | 0.993 | — | 59.5 | 16.71 | 16.81 |
| W2 | 0.1 | C-CLI | 0.997 | — | 52.8 | 18.73 | 18.94 |
| W2 | 0.03 | E1 | 0.966 | — | 28.7 | 34.65 | 34.79 |
| W2 | 0.03 | DLI-best | 0.978 | — | 38.0 | 26.08 | 26.31 |
| W2 | 0.03 | HNSW † | — | 0.999 (2) | 3.5 | 285.22 | 286.82 |
| W2 | 0.03 | IVFFlat † | 0.804 | — | 4.4 | 218.82 | 226.09 |
| W2 | 0.03 | CLI | 0.982 | — | 15.3 | 64.63 | 65.26 |
| W2 | 0.03 | C-CLI | 0.994 | — | 29.0 | 34.59 | 34.51 |
| W2 | 0.01 | E1 | 0.928 | — | 5.5 | 179.03 | 180.27 |
| W2 | 0.01 | DLI-best | 0.950 | — | 13.9 | 71.29 | 71.99 |
| W2 | 0.01 | HNSW † | — | — | 1.4 | 719.84 | 725.62 |
| W2 | 0.01 | IVFFlat † | 0.847 (6/20) | — | 2.9 | 350.81 | 348.97 |
| W2 | 0.01 | CLI | 0.958 | — | 8.1 | 122.79 | 123.57 |
| W2 | 0.01 | C-CLI | 0.982 | — | 12.0 | 83.59 | 83.16 |

## Distributed search (D-PG, client time)
The original series mixed clusters, so compare times only within the rerun.

| Series | S | Arm | Recall at 50K | Capped recall (batches) | QPS | `search_p50_mean_s`, ms | `search_mean_s`, ms |
|---|---:|---|---:|---:|---:|---:|---:|
| original | 1 | DLI-best | 0.971 | — | 70.5 | 14.18 | 14.18 |
| original | 1 | HNSW | — | 0.995 (20) | 676.4 | 1.41 | 1.48 |
| original | 2 | DLI-best | 0.929 | — | 21.8 | 52.15 | 45.79 |
| original | 2 | HNSW | — | 0.998 (20) | 48.1 | 37.58 | 20.80 |
| original | 4 | DLI-best | 0.915 | — | 20.7 | 59.05 | 48.37 |
| original | 4 | HNSW | — | 0.999 (20) | 21.6 | 66.67 | 46.38 |
| single-cluster rerun | 1 | DLI-best | 0.971 | — | 76.5 | 13.04 | 13.07 |
| single-cluster rerun | 1 | HNSW | — | 0.996 (20) | 683.0 | 1.41 | 1.46 |
| single-cluster rerun | 2 | DLI-best | 0.929 | — | 58.9 | 15.20 | 16.98 |
| single-cluster rerun | 2 | HNSW | — | 0.998 (20) | 365.0 | 2.71 | 2.74 |
| single-cluster rerun | 4 | DLI-best | 0.916 | — | 62.5 | 15.74 | 16.00 |
| single-cluster rerun | 4 | HNSW | — | 0.999 (20) | 277.9 | 3.43 | 3.60 |

## Harness cost proxy
`search_p50_mean_s + MC / (45,000 × QF)`, where MC is the mean batch update time and QF the number of queries per insert.
Below the break-even QF, DLI-best is cheaper; above it, HNSW is. MC includes `ANALYZE` and the membership checks, so this
describes this test harness, not index maintenance. HNSW search times are upper bounds in D-PG.

| Series | S | DLI-best inserts/s | HNSW inserts/s | Break-even QF |
|---|---:|---:|---:|---|
| original | 1 | 1,569 | 262 | 0.249 |
| original | 2 | 2,042 | 351 | 0.162 |
| original | 4 | 2,738 | 300 | DLI-best cheaper throughout |
| single-cluster rerun | 1 | 1,680 | 261 | 0.279 |
| single-cluster rerun | 2 | 3,560 | 234 | 0.319 |
| single-cluster rerun | 4 | 2,553 | 296 | 0.243 |

**Not available:** peak RSS, separate heap and index bytes, dead-entry counters, pure maintenance time, pure insert and
delete rates, plain-source recall. Concurrent service was not measured.
