# R3 Constant-R — descriptive results

**4 December 2026.** The three PostgreSQL windows passed the archived integrity, named-plan, known-answer and cleanup-audit gates documented in [r3_replication/R3_CONSTANT_R_GATE_RESULTS.md](R3_CONSTANT_R_GATE_RESULTS.md). The author accepted the pre-data binary deviation with disclosure: the staged and locally rebuilt binaries have matching release source and compiler identification but the complete linker, flags and libraries were not established. Acceptance relies on the staged-run checks and the independent archive validator.

The descriptive frozen comparison uses the same Constant-R plan, test panel and 50,000 nominal candidate setting, E1 only. It includes all 21 snapshots, including the initial build snapshot, with 1,000 paired queries each. Intervals use 10,000 paired query bootstrap draws within batches, equal snapshot weights, seed 20261121. These quantify query sampling on this stream, not uncertainty over seeds, hosts, training runs or workloads.

| Measure | PostgreSQL E1 | Qdrant E1 | PostgreSQL − Qdrant [95% CI] |
|---|---:|---:|---:|
| Mean Recall@30 | 0.978854 | 0.979619 | −0.000765 [−0.001305, −0.000224] |
| Mean vectors scored | 35,340.93 | 35,333.50 | +7.43 [−6.24, +21.09] |

This is a small observed recall difference, not a practical-equivalence verdict or a claim that database delete semantics match. PostgreSQL uses heap MVCC, index cleanup and TID reuse; Qdrant uses its own deletion and maintenance path. There is no no-VACUUM PostgreSQL arm, so this study does not isolate a VACUUM effect. Avoid cross-engine latency comparisons: the jobs used different hosts and implementations.

## Independent check and provenance

The independently written checker reads original query rows, pairs IDs, recomputes 84 per-snapshot recall/work means and the two paired bootstraps; all agree with the frozen analyzer and no mismatch was found. The check covers the 50K quantities in this report, not every grid point or latency percentile. Checker output SHA-256 `5b767e9467e2cd6bea738458b29d36c954f932797d48306d8efded50c341c4fc`; frozen analyzer output SHA-256 `6a83c0e490123807b811ae6f9943f52f1bb6a588d903bd0ad4cb046a3ecfe453`. Raw data and the full analysis output remain on MetaCentrum under `postgresql-native-temporal-dli-20261121/r3-constant-analysis-20261204`; the small check JSON is [here](../derived/R3_CONSTANT_R_INDEPENDENT_CHECK.json).

PostgreSQL jobs 26249136, 26249139 and 26249140 used staged release vector SHA-256 `d12671f7fe2226f318474f65d1bd2190285f963600619293c7cf9c1bf5e32164`; reference Qdrant job 25859940 and shared plan hash `1c5941b81d8c32bfefcfc7392011b92119f73359b09bef730516415990045513` were checked by the analyzer. The first analysis attempt lacked psycopg; the second lacked a staged module. Both stopped before analysis; the third used the committed native source and offline psycopg 3.2.13 and completed. No benchmark was rerun.
