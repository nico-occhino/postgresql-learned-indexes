# W3–W5-PG: shift and heavy deletes, released 17 December 2026

One server, 1,000 queries per panel and batch. **W3** is the shift stream, on seeds 20261201 and 20261205, batches 0–19. **W4**
and **W5** insert 45,000 rows per batch and delete 4,500 and 22,500, on seed 20261201, batches 1–20. Rules, families and
estimator are the [frozen ones](primary/FREEZE_2026-12-13.md) with the [analysis note](primary/ANALYSIS_NOTE_2026-12-15.md).

**Agreement.** Two separate analyzers gave the same 56 decisions, and 9,338 numbers agree within 3e-15 relative
([record](primary/W3_W5_ANALYSIS_2026-12-16.md)). `w3-w5.json` `3817608b…`, Qdrant `W3_W5_PG_independent.json` `651a7601…`.

## Summary

- **DLI-best against E1 on W3:** the claim of at least 10% less work holds on both seeds only for `ids`. On `mq` and `ood` it
  holds on seed 20261205 and fails on seed 20261201. DLI-best does less work in all six cells, by 7–32%.
- **DLI-best against HNSW on W3:** worse everywhere, on both seeds, with 36–83 times the work and 69–152 times the latency.
- **DLI-best against IVFFlat on W3:** more work on `ids` and `ood` (1.14–1.50 times) on both seeds. On `mq` the seeds disagree.
  Latency is higher on `ood`; on `ids` and `mq` the seeds disagree.
- **DLI-best against S-LMI on W3:** lower latency on all three panels and less work on `mq` and `ids`, on both seeds. On `ood`
  one seed is inconclusive for work.
- **Replication:** 15 of the 21 W3 comparisons give the same decision on both seeds.
- **W4 and W5 (descriptive, one seed):** DLI-best does 18–19% less work than E1, but 3–4 times the work of S-LMI, 6–8 times that
  of IVFFlat and about 23 times that of HNSW. Its latency is less than half that of S-LMI and 2.7–3.6 times that of IVFFlat.

## How to read the tables

- Each ratio is DLI-best over the other arm at the first setting that reaches 0.90 recall. Below 1 means DLI-best is cheaper.
- Intervals are 95% paired bootstrap intervals, as the frozen rule requires. Bonferroni intervals are in `w3-w5.json`.
- *Supported* needs a ratio of at most 0.90 and an interval below 1. *Better* needs the interval below 0.95, *worse* above 1.05.
- *Replicated* needs the same decision on both seeds. *Inconclusive* never replicates.
- † HNSW already reaches 0.90 at its smallest setting in some batches. Its true cost may be lower, so the ratio shown may
  be too small. This cannot reverse a *worse* decision.
- Panel names are those of the frozen plans. All queries come from rows that are never inserted. `ids` changes with each batch.
- S-LMI and IVFFlat are built once at batch 0 and then take indexed inserts and deletes. S-LMI here is not the S-LMI/4 of A9.

## DLI-best against E1 on W3 (W3-W5-A, confirmatory, family 5)

| Panel | Seed 20261201 | Decision | Seed 20261205 | Decision | Replicated |
|---|---:|---|---:|---|---|
| mq | 0.933 [0.925, 0.943] | not supported | 0.823 [0.816, 0.830] | supported | **no** |
| ids | 0.868 [0.860, 0.876] | supported | 0.741 [0.735, 0.747] | supported | yes |
| ood | 0.930 [0.920, 0.939] | not supported | 0.675 [0.670, 0.681] | supported | **no** |

## DLI-best against HNSW on W3 (W3-W5-B, family 30)

| Panel | Measure | Seed 20261201 | Decision | Seed 20261205 | Decision | Replicated |
|---|---|---:|---|---:|---|---|
| mq | work | 66.6 [65.3, 67.8] † | worse | 65.5 [64.2, 66.6] † | worse | yes |
| mq | latency | 135.0 [133.7, 136.0] † | worse | 137.7 [137.2, 138.3] † | worse | yes |
| ids | work | 74.0 [72.6, 75.0] † | worse | 83.1 [82.4, 83.8] † | worse | yes |
| ids | latency | 143.8 [142.7, 144.8] † | worse | 152.2 [151.2, 153.4] † | worse | yes |
| ood | work | 35.5 [34.6, 36.3] | worse | 39.3 [38.5, 40.1] | worse | yes |
| ood | latency | 68.7 [68.1, 69.1] | worse | 84.1 [83.7, 84.5] | worse | yes |

## DLI-best against IVFFlat on W3 (W3-W5-B, family 30)

| Panel | Measure | Seed 20261201 | Decision | Seed 20261205 | Decision | Replicated |
|---|---|---:|---|---:|---|---|
| mq | work | 1.572 [1.547, 1.602] | worse | 0.854 [0.842, 0.864] | better | **no** |
| mq | latency | 1.575 [1.562, 1.591] | worse | 0.850 [0.842, 0.857] | better | **no** |
| ids | work | 1.142 [1.118, 1.165] | worse | 1.155 [1.137, 1.176] | worse | yes |
| ids | latency | 0.968 [0.957, 0.980] | equivalent | 1.232 [1.214, 1.255] | worse | **no** |
| ood | work | 1.503 [1.478, 1.528] | worse | 1.386 [1.366, 1.410] | worse | yes |
| ood | latency | 1.732 [1.711, 1.762] | worse | 1.601 [1.579, 1.621] | worse | yes |

## DLI-best against S-LMI on W3 (W3-W5-B, family 30)

| Panel | Measure | Seed 20261201 | Decision | Seed 20261205 | Decision | Replicated |
|---|---|---:|---|---:|---|---|
| mq | work | 0.826 [0.815, 0.840] | better | 0.562 [0.555, 0.568] | better | yes |
| mq | latency | 0.767 [0.761, 0.774] | better | 0.494 [0.491, 0.496] | better | yes |
| ids | work | 0.651 [0.640, 0.662] | better | 0.588 [0.581, 0.596] | better | yes |
| ids | latency | 0.465 [0.461, 0.472] | better | 0.489 [0.484, 0.496] | better | yes |
| ood | work | 0.945 [0.932, 0.957] | inconclusive | 0.694 [0.687, 0.703] | better | **no** |
| ood | latency | 0.912 [0.904, 0.918] | better | 0.645 [0.639, 0.651] | better | yes |

## W4 and W5, descriptive, one seed

| Against | Measure | W4 X/Y [95% CI] | W5 X/Y [95% CI] |
|---|---|---:|---:|
| E1 | work | 0.806 [0.797, 0.817] | 0.821 [0.812, 0.831] |
| HNSW | work | 23.1 [22.7, 23.5] † | 22.8 [22.4, 23.2] † |
| HNSW | latency | 21.3 [21.1, 21.5] † | 23.2 [23.0, 23.4] † |
| IVFFlat | work | 5.846 [5.730, 5.987] | 7.527 [7.389, 7.678] |
| IVFFlat | latency | 2.727 [2.713, 2.741] | 3.583 [3.564, 3.600] |
| S-LMI | work | 3.014 [2.957, 3.064] | 3.867 [3.777, 3.952] |
| S-LMI | latency | 0.442 [0.441, 0.442] | 0.440 [0.439, 0.440] |

### Mean work and recall at 50,000 scored vectors

| Arm | W4 mean W | W4 recall | W5 mean W | W5 recall |
|---|---:|---:|---:|---:|
| E1 | 21,158 | 0.9646 | 20,495 | 0.9684 |
| DLI-best | 17,054 | 0.9721 | 16,825 | 0.9738 |
| S-LMI | 5,659 | 0.9913 | 4,351 | 0.9947 |
| IVFFlat | 2,917 | 0.9947 | 2,235 | 0.9960 |
| HNSW | 738 | — | 738 | — |

HNSW scores fewer than 50,000 vectors even at its largest setting, so it has no value there.

## Beside the Qdrant primary

DLI-best over E1, work, same streams and rule. Each engine trains its own models. Sources: the first table here and Qdrant
`RESULTS_PRIMARY.md` §2. No test compares the engines.

| Cell | PostgreSQL | Qdrant |
|---|---:|---:|
| W3 `mq`, seed 20261201 | 0.933, not supported | 0.933, not supported |
| W3 `mq`, seed 20261205 | 0.823, supported | 0.835, supported |
| W3 `ids`, seed 20261201 | 0.868, supported | 0.890, supported |
| W3 `ids`, seed 20261205 | 0.741, supported | 0.733, supported |
| W3 `ood`, seed 20261201 | 0.930, **not supported** | 0.843, supported |
| W3 `ood`, seed 20261205 | 0.675, supported | 0.653, supported |
| W4, seed 20261201 | 0.806, descriptive | 0.796, supported |
| W5, seed 20261201 | 0.821, descriptive | 0.826, supported |

Five of six W3 decisions match. The `mq` split between seeds appears in both engines.

## Disclosures

- **Attainment:** every arm reaches 0.90 in every batch. No bootstrap resample was rejected.
- **HNSW upper bounds:** its smallest setting already reaches 0.90 in all 20 batches of W4 and W5, in 15 and 20 batches of W3
  `ids` and in 2 and 3 of W3 `mq`.
- **Empty replies** count as recall 0, a rule set after ten IVFFlat windows had failed and, for S-LMI, after the rows existed.
  Qdrant counts 18 for S-LMI on W3, and 50 for S-LMI and 18 for IVFFlat on W4 and W5, all at 1 probe. They do not enter any
  ratio here, because 0.90 is first reached at 32 probes or more. Only the Qdrant side publishes the S-LMI counts.
- **Reruns:** eleven W3 S-LMI windows were repeated after a [storage fault](primary/STORAGE_RECOVERY_2026-12-16.md). Three of
  them held complete rows that were never read or used. All attempts are in `not_admitted` of the input list.
- **Latency** mixes several AMD processor models. Read it with that in mind.
- **W4 and W5** have one seed. Their intervals are descriptive and support no claim.
