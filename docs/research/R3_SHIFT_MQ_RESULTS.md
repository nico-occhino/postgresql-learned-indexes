# R3 Shift MQ primary results

26 November 2026 · Frozen protocol `c6dbf0c` · Release source `888adc8`

Mean Recall@30 increased from **81.11% to 91.42%** at nominal 50K, a gain of **+10.31 pp** (paired 95% CI [+10.05, +10.57]). R3a is **supported**. The sensitivity interval preserving the same query index across batches was [+9.83, +10.78] pp. Qdrant's reference gain under the same within-engine contrast was +11.44 pp. 6/20 batches passed the ±2 pp per-batch TOST. Stream-wide equivalence was not established.

## What ran and what passed

All four jobs ran E1 (reuse an occupied router) and E1R (retrain it) on the same SISAP23 Float16 Shift plan, seed 20261121, with 1M source rows and identical replay prefixes. Each job measured five designated snapshots on the same node for both arms. Each measured snapshot used 1,000 MQ test queries and 32 MQ validation queries across 17 budgets (1K–320K). The confirmatory contrast uses only MQ test observations at 50K, weights the 20 batches equally, and uses the frozen paired bootstrap with 10,000 resamples.

| Measured batches | PBS job | Node | Walltime | PBS peak memory GiB | Artifact manifest SHA-256 |
|---|---|---|---:|---:|---|
| 0–4 | [25910367](https://my.metacentrum.cz/jobs/25910367.pbs-m1.metacentrum.cz) | turin4 | 05:48:23 | 41.19 | `396bd4bd2a761b9bab2057efe74794e6ca5ad563a702c40bb85e5d7e64e43d84` |
| 5–9 | [25940231](https://my.metacentrum.cz/jobs/25940231.pbs-m1.metacentrum.cz) | vinca2 | 12:31:45 | 30.16 | `e6067559954329e78c4e41f47865698a45a9bf5d47ad0b102ac176e04f703d50` |
| 10–14 | [25940232](https://my.metacentrum.cz/jobs/25940232.pbs-m1.metacentrum.cz) | vinca2 | 14:29:34 | 47.30 | `086805d3c4f9acaafb11fd8fa6ccc3eb95dc308435f9a2c033bb5a0b81f19adc` |
| 15–19 | [25940234](https://my.metacentrum.cz/jobs/25940234.pbs-m1.metacentrum.cz) | tyra12 | 12:10:03 | 52.64 | `e75ae4c6c4fb050e900cd0ee626d38ef4e6b4616d57508115633e5789b43f3ae` |

PBS exit 0, completion markers and remote and local SHA-256 checks passed. Re-running the independent validator reproduced each report byte for byte, including source/freeze pins and plan parity. The exact controls used sequential scans. The approximate and exhaustive DLI checks used their named index scans. The approximate traces reproduced timed IDs with zero fallbacks and 41,280 validated 50K bucket selections. All 160 arm/batch/panel/path known-answer summaries had raw and tie-excluded ID recall of 1.000. Those summaries flag 1,452 tie cases in total, counting the repeated reports across arms and paths. All 80 arm/batch/panel curves bracketed 90% recall.

## Recall, work and price of retraining

| Quantity | E1 | E1R |
|---|---:|---:|
| Equal-batch mean measured Recall@30 at nominal 50K | 81.11% | 91.42% |
| Mean vectors scored at nominal 50K | 55,689 | 51,165 |
| Mean of per-batch interpolated scores at 90% recall | 88,381 | 47,067 |
| Router training events in the full replay prefix | 20 | 180 |
| Total trainer walltime in the full replay prefix | 81.14 s | 699.08 s |

The matched-recall figures average the first interpolated crossing separately for each batch. E1R reduced this mean scoring work by 46.7%, with 8.62× trainer walltime on the final window's same-node full prefix. The trainer time covers model fitting as recorded by the runner. It is distinct from total maintenance and client latency. At batch 10, the nominal 50K setting actually scored 74,258 vectors with E1 versus 53,583 with E1R, because routing purchases whole buckets. In that batch E1R gained 30.88 pp and used about 56.7K scores at 90% recall versus 192.8K. This is a benefit under the tested distribution shift, with a measurable maintenance cost.

## Bucket structure and cross-engine comparison

The level-2 ratio uses the maximum physical bucket size divided by the mean across every allocated bucket, including empty ones. Both arms had level 2 at 18 snapshots. The largest E1 ratio was **14.15×** at batch 9 (E1R **2.23×**). The descriptive Pearson correlation between the level-2 slot imbalance difference and the paired recall gain was **0.930**. This reproduces the imbalance pattern qualitatively. The observed correlation combines a changing stream, router age, routing and level structure, so it does not isolate an independent causal effect of imbalance.

The equivalence comparison pairs PostgreSQL E1 with Qdrant E1 on identical MQ queries and the shared plan, using per-batch 90% paired t intervals. Passing batches: 0, 1, 2, 10, 12, 13. Other batches: 3, 4, 5, 6, 7, 8, 9, 11, 14, 15, 16, 17, 18, 19. The positive within-engine replication and the stricter cross-engine equivalence test answer different questions. These jobs support no cross-engine latency ratio. Their hardware varied across windows and latency compares only within a job.

### Batch 11 isolates a scheduling difference

At batch 11, PostgreSQL E1 had 55.55% recall and Qdrant E1 had 91.59%.
The paired difference was −36.04 pp (90% CI [−37.43, −34.64]). Both replays
had 540,304 live rows. PostgreSQL served 495,000 entries from its 100-bucket
level 2, 45,000 from level 1 and 304 from the buffer. Qdrant already served
500,279 entries from its 1,000-bucket level 3, with 40,000 at level 1 and 25
in its buffer. PostgreSQL first showed a level 3 at the next measured
snapshot. The E1 gap then narrowed to −0.19 pp.

The archived bucket censuses show that the same live population can be
served by different physical levels. Together with the exact, plan and
pairing checks, this points to the engines reaching a deep compaction at
different points in the stream. The topology evidence does not explain
every difference in router quality or prove how much of the 36-point
gap comes from the schedule alone. A separate replay at matched topology
could trace the scheduler decisions and distinguish timing of compaction,
router fitting and scan allocation. Batch 11 remains in every primary
estimate and the frozen equivalence decision.

### Per-batch test results

The last two columns refer to PostgreSQL E1 minus Qdrant E1 at nominal 50K. Matched work is in vectors scored at Recall@30 = 0.90.

| Batch | E1 R@30 | E1R R@30 | Gain pp | E1 matched work | E1R matched work | PG − Qdrant pp [90% CI] | Equivalent |
|---:|---:|---:|---:|---:|---:|---|---|
| 0 | 99.93% | 99.95% | +0.02 | 27,700 | 19,397 | +0.20 [+0.14, +0.25] | Yes |
| 1 | 97.25% | 98.43% | +1.17 | 32,451 | 27,586 | +0.56 [+0.26, +0.86] | Yes |
| 2 | 90.96% | 92.95% | +1.99 | 49,492 | 42,274 | -1.01 [-1.59, -0.44] | Yes |
| 3 | 81.85% | 88.06% | +6.21 | 74,327 | 58,323 | +3.43 [+2.55, +4.31] | No |
| 4 | 74.65% | 85.16% | +10.51 | 99,244 | 81,654 | +4.84 [+3.75, +5.92] | No |
| 5 | 77.81% | 90.10% | +12.29 | 95,798 | 51,261 | +1.94 [+0.78, +3.09] | No |
| 6 | 73.28% | 90.46% | +17.19 | 114,746 | 50,209 | +4.37 [+3.09, +5.65] | No |
| 7 | 70.04% | 88.24% | +18.20 | 133,979 | 61,352 | +3.79 [+2.60, +4.98] | No |
| 8 | 68.05% | 89.60% | +21.55 | 152,514 | 54,460 | +3.88 [+2.61, +5.15] | No |
| 9 | 63.50% | 85.92% | +22.42 | 163,657 | 73,508 | +1.66 [+0.26, +3.05] | No |
| 10 | 58.62% | 89.50% | +30.88 | 192,752 | 56,692 | -0.40 [-1.98, +1.18] | Yes |
| 11 | 55.55% | 83.43% | +27.88 | 215,181 | 81,770 | -36.04 [-37.43, -34.64] | No |
| 12 | 93.75% | 95.62% | +1.87 | 31,420 | 25,135 | -0.19 [-0.67, +0.30] | Yes |
| 13 | 92.47% | 93.94% | +1.46 | 38,507 | 32,675 | +1.18 [+0.61, +1.75] | Yes |
| 14 | 92.70% | 93.66% | +0.97 | 37,752 | 33,676 | +3.54 [+2.90, +4.19] | No |
| 15 | 91.78% | 93.41% | +1.63 | 44,005 | 34,286 | +4.71 [+3.96, +5.46] | No |
| 16 | 89.76% | 91.82% | +2.06 | 53,310 | 43,011 | +6.15 [+5.34, +6.96] | No |
| 17 | 87.45% | 91.15% | +3.71 | 65,519 | 44,661 | +7.06 [+6.11, +8.01] | No |
| 18 | 82.98% | 90.59% | +7.61 | 65,793 | 47,160 | +4.07 [+2.41, +5.73] | No |
| 19 | 79.85% | 96.38% | +16.53 | 79,465 | 22,255 | -1.14 [-2.44, +0.17] | No |

## Provenance and next decision

The complete analysis is `SHIFT_MQ_PRIMARY_ANALYSIS.json` in the Windows research archive `2026-11-25-pg-r3`. SHA-256 `39f2a8eb299f51a76f7751247e10d04bbf6daa460eae06d5b18c59fa07dea2c9`. The analysis checked the archived Qdrant plan and E1 rows, together with the PostgreSQL query bytes. The Qdrant archive records the query bytes by digest in the plan. Qdrant manifest SHA-256 `40df4592621020cabc444582a2595c7d1f5e7ec6c587fd2c8d1bb692162c2309`. MQ query SHA-256 `5f59b64ff7ec6b3c29c78e046c94f474ed7533a8d8efbffd7382ef6fe918cb97`.

The verified MQ data clear the workload gate for **Insert-only**. Its scientific question is whether stable growth changes the efficiency trade-off against fixed-centroid IVFFlat and the default HNSW graph. Use measured within-job timings and the HNSW first-point upper-bound rule from the freeze. Complete the remaining descriptive workloads before generalizing the retraining result. Separately, preregister an imbalance-triggered retraining policy before evaluating it on a fresh or held-out Shift stream. Use E1 and E1R as fixed reference policies, and measure training cost, publication delay, discarded work, candidate work and recall.

[Frozen protocol](r3_replication/PREREGISTRATION_R3_REPLICATION.md) · [Submission and validation checkpoints](r3_replication/R3_PRIMARY_CHECKPOINTS.md)
