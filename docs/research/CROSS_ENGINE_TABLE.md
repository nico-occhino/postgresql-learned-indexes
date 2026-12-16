# Cross-engine table: released PostgreSQL numbers beside the Qdrant study each parallels

14 December 2026. Execution records and caveats are labelled separately. For performance estimates, a PostgreSQL value is listed only after two analyzers agreed (or, for R3 and
the CLI replication, as released in [CROSS_ENGINE_SYNTHESIS.md](CROSS_ENGINE_SYNTHESIS.md)); Qdrant values are copied
from the Qdrant results compendium (`research/compendium/key_numbers.csv`, Qdrant repository at `262ea330c`, which
was checked against this repository's records on 9 December) and its named source. **Nothing here is a cross-engine
comparison of speed**: the engines differ in storage, process model, client and hardware, and several definitions
differ (column "Definitions"). Pending studies are marked pending and carry no value. Derived numbers are marked
"derived" and are arithmetic on the cited values, not new measurements.

| Pair | PostgreSQL (released or status) | Source | Qdrant (released) | Source | Definitions that differ |
|---|---|---|---|---|---|
| **R3 ↔ Phase 3** (Q1 multi-level penalty, 10M) | E1/static 2.35 [1.88, 3.19] | [DLI_10M_QUALITY_RESULTS.md](DLI_10M_QUALITY_RESULTS.md) | 2.40 [2.03, 2.79] | Qdrant Phase 3 (as quoted in the synthesis) | none for the ratio; hardware and engine differ |
| R3 ↔ Phase 3 (Q2 retraining under drift, Shift MQ, 50K) | +10.31 pp [10.05, 10.57] | [R3_SHIFT_MQ_RESULTS.md](R3_SHIFT_MQ_RESULTS.md) | +11.44 pp | as quoted in the synthesis | none for the recall gain |
| R3 ↔ Phase 3 (Q3 Insert-only, 50K) | W@0.90 E1 28,582; all 21 snapshots within ±2 pp of Qdrant | [R3_INSERT_ONLY_RESULTS.md](R3_INSERT_ONLY_RESULTS.md) | W@0.90 E1 29,102 | as quoted there | work counted per engine's scorer (same unit: vectors scored) |
| R3 ↔ Phase 3 (Q5 imbalance trigger, S2) | 39.4% of the E1R gain recovered; 50% rule unmet | [DLI_IMBALANCE_TRIGGER_RESULTS.md](DLI_IMBALANCE_TRIGGER_RESULTS.md) | 21.3%; rule unmet | as quoted in the synthesis | none for the rule |
| **CLI ↔ A8 / A14** (CLI replication, seed 20261201 plans) | C-CLI/CLI work 0.392 (W1) … 0.610 (W2); CLI-I/CLI 0.728 (W3 ids), 0.862 (W3 mq) | [cli/CLI_PG_REPLICATION_RESULTS.md](cli/CLI_PG_REPLICATION_RESULTS.md) | see the comparison document | [cli/CLI_PG_CROSS_ENGINE_COMPARISON.md](cli/CLI_PG_CROSS_ENGINE_COMPARISON.md) | frozen addendum; per-engine trainer |
| **M-PG ↔ A10.2 / A14.2** (memory budget, warm p50 per request, ms, at f = 1 / ½ / ¼) | DLI-best 27.465 / 27.512 / 50.715; HNSW 2.623 / 13.026 / 37.171; CLI 77.256 / 828.421 / 1,287.817; C-CLI 64.336 / 331.866 / 490.198 (also E1, IVFFlat) | [task43/mpg/MPG_RESULTS.md](task43/mpg/MPG_RESULTS.md) (released 9 Dec; 859 values agreed) | DLI-best 5.85 / 731.1 / 1,120.1; HNSW 0.68 / 7.97 / 9.56; CLI 424.11 / 698.71 / 1,284.58 (does not fit B + F at f = 1); C-CLI 15.96 / 269.98 / 542.86 | `RESULTS_A10_MEMORY.md`, `RESULTS_A14_2_MEMORY_CLI.md` | **B differs**: PostgreSQL B = peak anonymous + peak shared memory at 1M (423,067,648 bytes); Qdrant B = process base measured at 100K and frozen. PostgreSQL F includes all stopped data files except WAL. PostgreSQL caps a cgroup v1 (memory + swap, page cache charged) and reads pages with `read()` into shared buffers; Qdrant memory-maps. Latency endpoints per engine's client. |
| **D-PG ↔ A10.3** (distribution, 1M W1 test panel, work at W@0.90) | R(S = 2 / S = 1): DLI-best 2.183 [2.152, 2.217] worse; HNSW 1.954 [1.947, 1.959] not decidable (upper bound). R(S = 4 / S = 1): DLI-best 2.555 [2.518, 2.592] worse; HNSW 3.761 [3.746, 3.770] not decidable (upper bound). R(DLI-best / HNSW): 27.211 at S = 2, 16.547 at S = 4, worse | [task43/dpg/DPG_RESULTS.md](task43/dpg/DPG_RESULTS.md) (work cells released 9 Dec; 618 values agreed) | mean W per request: DLI-best 16,830 / 36,870 / 43,130 at S = 1 / 2 / 4; HNSW 8,354 / 16,350 / 26,890 (upper bounds). Derived ratios to S = 1: DLI-best 2.19 (S = 2), 2.56 (S = 4); HNSW 1.96, 3.22 (upper bounds) | `RESULTS_A10_DISTRIBUTED.md` §2 | **Estimator differs**: PostgreSQL R is the paired batch-stratified ratio; the Qdrant ratios here are derived from per-arm means. Shards: PostgreSQL one server per node, research coordinator, splitmix64(id) mod S; Qdrant cluster sharding. **D-PG latency** (released 11 Dec): confirmatory cells from the original runs with the cross-cluster stall as a limitation (DLI-best S = 2 / 4 vs 1: 3.68, 4.16); descriptive single-cluster rerun: 1.17, 1.21, DLI-best/HNSW 5.6 and 4.6 (§2b). |
| **D-PG ↔ A14.3** (distributed CLI) | CLI and C-CLI in execution | [Freeze](task43/primary/FREEZE_2026-12-13.md) | CLI S = 2 / S = 1 work 1.405 [1.384, 1.428]; C-CLI 1.523 [1.505, 1.543] (released 9 Dec) | `RESULTS_A14_3_DISTRIBUTED_CLI.md` | — |
| **F-PG ↔ A10.1 / A14.4** (filtering, 1M W1/W2, total work at W@0.90) | DLI-best/E1 R 0.735–0.872 (W1), 0.635–0.860 (W2), supported in 11/11 cells; DLI-best/HNSW on W1 worse wherever decidable (1.43–2.69), W2 not decidable (upper bound); C-CLI/DLI-best 0.310–0.701 (better 11/11); CLI/DLI-best better at s ≥ 0.1 (0.70–0.86), worse at W1 0.01 and 0.003 | [task43/fpg/FPG_RESULTS.md](task43/fpg/FPG_RESULTS.md) (released 11 Dec; 91 comparisons agreed) | DLI-best's edge over E1 down to 10% selectivity; HNSW leads wherever decidable; F-CLI: C-CLI 0.24–0.51× DLI-best's work at s ≥ 0.1 | `RESULTS_A10_FILTERING.md`, `RESULTS_A14_4_FILTERING_CLI.md` | filter model per engine (PostgreSQL: fixed raw cap L, payload predicate, exact rerank); selectivity grids differ (PostgreSQL down to 0.003 on W1) |
| W3–W5 | In execution | [Freeze](task43/primary/FREEZE_2026-12-13.md) | Released | [Synthesis](CROSS_ENGINE_SYNTHESIS.md) | W4 and W5 are descriptive |
| A9 | [Released 16 Dec](task43/A9_PG_RESULTS.md) | [Freeze](task43/primary/FREEZE_2026-12-13.md) | Released | [Synthesis](CROSS_ENGINE_SYNTHESIS.md) | AG News and Llama are descriptive HNSW only |
| A12 | Released as descriptive, 15 Dec | [A12-PG](task43/A12_PG_RESULTS.md) | Released | [Synthesis](CROSS_ENGINE_SYNTHESIS.md) | Harness proxy separate |
| W2 cleanup | Released W2 controls lacked batch VACUUM. Matched: DLI-best / IVFFlat work 1.31–1.62, latency 0.60–1.42; HNSW not decidable | [Matched cleanup](task43/fpg/FPG_MATCHED_CLEANUP_RESULTS.md) (descriptive) | — | — | Cross-engine cleanup parity unverified |
| Memory caps | E1 and DLI-best caps include leaked and reusable pages. With caps on the used footprint, warm p50 rises ×1.33 / ×2.91 (E1) and ×1.23 / ×4.04 (DLI-best) at ½ / ¼ | [Used footprint](task43/mpg/MPG_USED_FOOTPRINT_RESULTS.md) (descriptive) | — | — | Equal nominal fractions give different effective budgets |
| A15 ↔ crash recovery | Complete at 1M. All 160 learned-arm and 32 HNSW attempts passed recovery checks. C-CLI never reached publication. Independent recount agreed on 14 December across all 24 applicable cells. | [engineering/A15_PG_RESULTS.md](engineering/A15_PG_RESULTS.md) | DLI-best 8/8, CLI 32/32, C-CLI 32/32 | Qdrant A15 | different fault model (backend SIGKILL / immediate stop vs process SIGKILL) |
| A16 ↔ replication / restore | **A16-PG at 1M: 10/10 passed** (replicas: 0 WAL inconsistencies, identical answers and pages; PITR exact; logical dump loses learned state) | [engineering/A16_PG_RESULTS.md](engineering/A16_PG_RESULTS.md) | 4/4 snapshot/restore and shard transfer | Qdrant A16 | physical WAL replication and PITR vs snapshot transfer |

**Reading the M-PG ↔ A10.2 row.** Both engines keep answers unchanged under every cap; the shapes differ: in
PostgreSQL, DLI-best and E1 stay near their full-memory latency at f = ½ and degrade at f = ¼ (1.85× DLI-best), while
in Qdrant DLI-best degrades already at f = ½. The CLI arms degrade most in PostgreSQL (16.7× at f = ¼ for CLI), where
every query re-reads posting chains through `read()`. These are within-engine shapes; the B and storage definitions
above prevent reading the absolute numbers across engines.

**13 December clarification for F-PG.** W2 HNSW and IVFFlat lacked batch VACUUM.
The [control limitation](task43/fpg/FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md)
affects 20 comparisons. **15 December:** with [matched cleanup](task43/fpg/FPG_MATCHED_CLEANUP_RESULTS.md) the W2 work
advantage of DLI-best over IVFFlat reverses. Do not infer matched cross-engine cleanup from these rows.

**Reading the D-PG ↔ A10.3 row.** Splitting the 1M collection multiplies DLI-best's total work by about 2.2 (S = 2)
and 2.6 (S = 4) in both engines, the PostgreSQL value from the agreed paired estimator, the Qdrant value derived from
its published means; HNSW's growth is an upper bound in both.
