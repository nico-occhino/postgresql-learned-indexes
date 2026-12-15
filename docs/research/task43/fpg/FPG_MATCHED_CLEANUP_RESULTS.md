# F-PG W2 with matched cleanup — released as descriptive, 15 December 2026

**Read this beside every released W2 row against HNSW or IVFFlat in [FPG_RESULTS.md](FPG_RESULTS.md).** In the released
runs the two controls were never vacuumed, while DLI-best was ([limitation](FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md)).
Here both controls run `VACUUM` after every delete batch. DLI-best rows are the released ones. Nothing else changed.

- **Status.** Descriptive sensitivity, chosen after the released result was known. It gives no verdict and replaces no
  released decision. The author decided on 15 December to publish it beside the released rows.
- **Agreement.** Two analyzers, each committed before opening the other's output: 3,237 numbers for the comparisons and
  11,000 for the costs, all equal at 1e-9 (Qdrant record `5e40c0df7`, `bfcc9a1b5`).
- **Source.** Job 26505586: `FPG-SENS.json` `959232ad…`, `MATCHED-COST.json` `1268de16…`
  ([hashes](../analysis-commitments-20261215/OUTPUT_SHA256SUMS)). All 20 batches attained in every row.

## What changes
- **"DLI-best beats IVFFlat on W2" does not survive equal cleanup.** DLI-best does *more* work at every selectivity
  (1.31–1.62). Its latency is lower at 1, 0.1 and 0.03 and higher at 0.3 and 0.01. The released ratios (work 0.23–0.33,
  latency 0.12–0.24) mostly measured dead entries left in the IVFFlat index.
- **HNSW stays undecided.** It passes 0.90 recall at its lowest setting in all 20 batches (‡), at 0.998 recall or more
  on average. Its cost at 0.90 is therefore an upper bound, and the ratios below are lower bounds. They show no DLI-best win.
- **W1 is unaffected.** It has no deletes.

## DLI-best / IVFFlat on W2 (below 1: DLI-best is better)
| Selectivity | Metric | Released R | Released decision | Matched R | Matched 95% CI |
|---:|---|---:|---|---:|---|
| 1 | work | 0.325 | better | 1.624 | [1.599, 1.647] |
| 0.3 | work | 0.284 | better | 1.481 | [1.468, 1.498] |
| 0.1 | work | 0.252 | better | 1.409 | [1.398, 1.425] |
| 0.03 | work | 0.241 | better | 1.392 | [1.373, 1.400] |
| 0.01 | work | 0.231 | better | 1.313 | [1.307, 1.319] |
| 1 | latency | 0.166 | better | 0.603 | [0.601, 0.605] |
| 0.3 | latency | 0.244 | better | 1.273 | [1.267, 1.281] |
| 0.1 | latency | 0.154 | better | 0.598 | [0.596, 0.600] |
| 0.03 | latency | 0.119 | better | 0.857 | [0.855, 0.858] |
| 0.01 | latency | 0.203 | better | 1.420 | [1.416, 1.424] |

## DLI-best / HNSW on W2
| Selectivity | Metric | Released R | Released decision | Matched R | Matched 95% CI |
|---:|---|---:|---|---:|---|
| 1 | work | 0.199 | not decidable (upper bound) | 0.799 ‡ | [0.789, 0.811] |
| 0.3 | work | 0.250 | not decidable (upper bound) | 1.057 ‡ | [1.044, 1.071] |
| 0.1 | work | 0.297 | not decidable (upper bound) | 1.290 ‡ | [1.278, 1.305] |
| 0.03 | work | 0.265 | not decidable (upper bound) | 0.825 ‡ | [0.816, 0.834] |
| 0.01 | work | 0.369 | not decidable (upper bound) | 0.657 ‡ | [0.652, 0.660] |
| 1 | latency | 0.054 | not decidable (upper bound) | 0.323 ‡ | [0.320, 0.326] |
| 0.3 | latency | 0.070 | not decidable (upper bound) | 0.458 ‡ | [0.454, 0.462] |
| 0.1 | latency | 0.072 | not decidable (upper bound) | 0.705 ‡ | [0.699, 0.709] |
| 0.03 | latency | 0.091 | not decidable (upper bound) | 0.299 ‡ | [0.298, 0.300] |
| 0.01 | latency | 0.099 | not decidable (upper bound) | 0.321 ‡ | [0.320, 0.322] |

‡ HNSW's crossing is an upper bound in every batch, so R is a lower bound.

## Effect of cleanup on each control
Means over batches 1–20. The VACUUM time is a cost the controls did not pay in the released runs.

| Control | Selectivity | VACUUM per batch, mean (range), s | Work at 0.90, no VACUUM → matched | Median time at 0.90, ms | Recall at that setting |
|---|---:|---:|---:|---:|---:|
| IVFFlat | 1 | 0.6 (0.5–0.8) | 26,407 → 5,285 | 42.3 → 11.6 | 0.950 → 0.951 |
| IVFFlat | 0.3 | 0.3 (0.3–0.4) | 37,392 → 7,163 | 34.1 → 6.6 | 0.923 → 0.927 |
| IVFFlat | 0.1 | 0.6 (0.3–0.7) | 57,604 → 10,289 | 68.0 → 17.5 | 0.948 → 0.946 |
| IVFFlat | 0.03 | 0.5 (0.4–0.6) | 94,726 → 16,404 | 218.8 → 30.4 | 0.956 → 0.944 |
| IVFFlat | 0.01 | 0.5 (0.3–0.8) | 157,285 → 27,658 | 350.8 → 50.2 | 0.928 → 0.925 |
| HNSW | 1 | 283.6 (255.3–308.7) | upper bounds only | 128.8 → 21.7 | 0.997 → 1.000 |
| HNSW | 0.3 | 259.8 (250.8–270.2) | upper bounds only | 119.0 → 18.2 | 0.998 → 0.999 |
| HNSW | 0.1 | 248.3 (191.2–300.1) | upper bounds only | 144.2 → 14.8 | 0.992 → 0.998 |
| HNSW | 0.03 | 270.6 (224.8–317.9) | upper bounds only | 285.2 → 87.2 | 0.993 → 0.999 |
| HNSW | 0.01 | 259.4 (200.5–288.9) | upper bounds only | 719.8 → 222.2 | 0.969 → 1.000 |

**Limits.** Each control was rebuilt in separate jobs, on machines that may differ from the released runs, so times also
carry hardware variation. Work for IVFFlat is not affected by that. No write time was isolated, so the VACUUM seconds are
not a full maintenance cost.
