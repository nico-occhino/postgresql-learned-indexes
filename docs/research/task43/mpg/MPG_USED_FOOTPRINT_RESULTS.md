# M-PG with caps based on the used footprint — released as descriptive, 15 December 2026

The released [M-PG](MPG_RESULTS.md) caps are fractions of the whole index file. For E1 and DLI-best that file includes
leaked and reusable pages that no search reads ([census](MPG_PAGE_LEAK_LIMITATION_2026-12-13.md)), so "¼" left them more
useful memory than intended. This study repeats their four capped runs with the same fraction of the pages a search
can use ([protocol](MPG_USED_FOOTPRINT_2026-12-13.md)). Index, knob, queries and answers are unchanged.

- **Agreement.** 448 numbers, all equal between the two analyzers (Qdrant record `5e40c0df7`, `bfcc9a1b5`).
- **Source.** Jobs 26505456, 26505457, 26505459, 26505460; `MPG-USED.json` `09b16fef…`.

## Result
- **At ½,** warm p50 rises by about a third for E1 (×1.33) and a quarter for DLI-best (×1.23). The warm passes now read
  from disk, where the released runs read nothing.
- **At ¼,** warm p50 is ×2.9 for E1 and ×4.0 for DLI-best, about 0.21 s per query for both. The gap between
  them at the released ¼ cap (51 against 72 ms) nearly closes (205 against 211 ms).
- Answers are identical under every cap.

Arrows read "released cap → used-footprint cap".

| Arm | f | Pass | Cap, MiB | Recall | p50, ms | Ratio | p95, ms | Ratio | Read in the pass, GB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E1 | ½ | 1 (cold) | 3,114 → 1,999 | 0.911 | 33.6 → 46.1 | 1.37 | 129.4 → 143.5 | 1.11 | 1.89 → 3.21 |
| E1 | ½ | 2 | 3,114 → 1,999 | 0.911 | 30.8 → 40.9 | 1.33 | 35.8 → 76.4 | 2.13 | 0.00 → 1.35 |
| E1 | ½ | 3 | 3,114 → 1,999 | 0.911 | 30.9 → 41.3 | 1.33 | 36.0 → 75.9 | 2.11 | 0.00 → 1.35 |
| E1 | ¼ | 1 (cold) | 1,759 → 1,201 | 0.911 | 79.9 → 219.7 | 2.75 | 233.4 → 399.8 | 1.71 | 7.95 → 20.93 |
| E1 | ¼ | 2 | 1,759 → 1,201 | 0.911 | 72.2 → 210.9 | 2.92 | 201.5 → 386.7 | 1.92 | 6.63 → 20.10 |
| E1 | ¼ | 3 | 1,759 → 1,201 | 0.911 | 72.3 → 210.7 | 2.91 | 199.2 → 385.3 | 1.93 | 6.63 → 20.11 |
| DLI-best | ½ | 1 (cold) | 3,398 → 1,999 | 0.924 | 30.5 → 41.5 | 1.36 | 128.2 → 137.3 | 1.07 | 1.89 → 3.31 |
| DLI-best | ½ | 2 | 3,398 → 1,999 | 0.924 | 27.6 → 33.6 | 1.22 | 31.6 → 70.4 | 2.23 | 0.00 → 1.31 |
| DLI-best | ½ | 3 | 3,398 → 1,999 | 0.924 | 27.5 → 33.7 | 1.23 | 31.5 → 70.7 | 2.24 | 0.00 → 1.31 |
| DLI-best | ¼ | 1 (cold) | 1,901 → 1,201 | 0.924 | 61.3 → 208.8 | 3.41 | 161.3 → 341.3 | 2.12 | 5.30 → 20.20 |
| DLI-best | ¼ | 2 | 1,901 → 1,201 | 0.924 | 51.3 → 204.9 | 4.00 | 109.8 → 332.0 | 3.02 | 3.35 → 19.67 |
| DLI-best | ¼ | 3 | 1,901 → 1,201 | 0.924 | 50.7 → 205.1 | 4.04 | 108.7 → 326.2 | 3.00 | 3.33 → 19.67 |

**Limits.** This corrects the cap, not the index. Useful pages are still spread among leaked ones, so it does not show how
a build without the leak would behave. One snapshot per arm, one run per cell, machine differences possible, no
significance test. HNSW, IVFFlat, CLI and C-CLI were not rerun: do not rank them against these rows.
