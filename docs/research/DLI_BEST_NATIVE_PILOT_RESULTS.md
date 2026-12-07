# Native PostgreSQL DLI-best validation pilot

28 November 2026. Insert-only and Shift cleared the frozen pilot gates.
DLI-best scored **9.9% fewer vectors** than E1 at 0.90 recall on
Insert-only and **11.8–29.3% fewer** across Shift validation panels.
Its final indexes were larger and it performed four additional fits
in each workload. Constant-R stopped at an exhaustive-work mismatch
on both attempts. These outcomes support a scoped validation result
for two growth workloads.

## Jobs and data

The pilot used SISAP23 Float16 data, seed 20261121, PostgreSQL
`halfvec(768)` cosine gold and 32 validation queries per panel per
snapshot. Both arms ran on the same node within each job. DLI-best
combines threshold rebuild, consolidation (ρ = 0.25) and proportional
allocation. Neither successful run emitted a threshold rebuild
publication. The comparison does not identify separate effects of
consolidation and allocation or validate delete handling.

| Job | Workload | Runtime | PBS memory / request | Result |
|---|---|---:|---:|---|
| 26074467 | Insert-only | 02:06:07 | 45.31 / 96 GiB | 24,192 rows validated |
| 26074469 | Shift | 02:19:14 | 44.82 / 96 GiB | 69,120 rows validated |
| 26074468 | Constant-R original | 00:14:53 | 34.57 / 96 GiB | Failed in E1, batch 11 |
| 26074838 | Constant-R retry | 00:36:07 | 36.34 / 96 GiB | Failed in DLI-best, batch 4 |

Both completed jobs passed independently reproduced known-answer,
proportional-work and topology checks. Verified named temporal scans
were scored against an independent stored-halfvec sequential oracle.
The minimum exhaustive mean Recall@30 across arm/batch/panels was
1.000 both raw and with rank-30 ties excluded. The corresponding
minimum against the archived source gold was also 1.000 for these
sampled panels. Neither run crossed the 1.05 matched-work stop ratio.

## Scoring work and recall

Work is the number of data vectors scored. The fitted contrast is
the ratio of summed first crossings at mean Recall@30 = 0.90 over
jointly bracketed batches. Each crossing interpolates within the
measured grid, excluding the 2M exhaustive audit. Paired 95% intervals
use 10,000 resamples within batch. All assessed snapshots bracketed
the target for both arms, with zero one-sided attainment.

| Workload / panel | Batches | E1 → DLI-best mean scored vectors at 0.90 | DLI-best / E1 [95% CI] | E1 → DLI-best R@30 at nominal 50K |
|---|---:|---:|---:|---:|
| Insert-only / val | 21 | 13,500 → 12,169 | 0.901 [0.852, 0.988] | 97.48% → 97.74% |
| Shift / MQ | 20 | 69,787 → 61,519 | 0.882 [0.835, 0.930] | 86.88% → 88.58% |
| Shift / IDS | 20 | 68,586 → 53,417 | 0.779 [0.730, 0.825] | 86.82% → 90.65% |
| Shift / OOD | 20 | 106,377 → 75,167 | 0.707 [0.684, 0.770] | 81.57% → 86.29% |

DLI-best scored more vectors at the nominal 50K knob on every panel.
For example, Shift OOD scored 53,433 with E1 and 55,001 with DLI-best
on average. Whole-bucket selection makes the nominal knob different
from realized work. Use the matched-recall columns for efficiency.

## Storage and maintenance trade-offs

| Workload | Final learned level populations, E1 → DLI-best | Final index, GiB E1 → DLI-best | Fits E1 → DLI-best | Trainer walltime, s |
|---|---|---:|---:|---:|
| Insert-only | L1 10K / L2 440K / L3 550K → L1 50K / L2 55K / L3 895K | 3.72 → 4.27 | 22 → 26 | 89.04 → 103.19 |
| Shift | L1 20K / L2 330K / L3 550K → L1 5K / L3 895K | 3.23 → 4.12 | 20 → 24 | 75.20 → 82.17 |

Final heap-live counts were 1,000,000 and 900,508, respectively.
Both Shift arms retained 508 buffer entries. DLI-best concentrated
more postings in the deepest learned level and met the final
shallower-to-deepest ρ bound. The larger index and extra training are
part of the observed trade-off. These are relation bytes and trainer
walltime. The pilot records no application-latency comparison.

## Qdrant comparison and failed workload

Qdrant's pinned pilot also reports lower matched work on these growth
workloads. Its Insert-only ratio was 0.761, and its Shift ratios were
0.774 MQ, 0.614 IDS and 0.909 OOD. The Qdrant Shift ratios cover
11/20, 15/20 and 7/20 jointly attaining snapshots respectively.
PostgreSQL includes all 20 and retains its own stored-halfvec gold.
Qdrant failed the original raw-source known-answer gate for Insert-only
and Shift. The directions agree descriptively. Comparing the sizes of
the reductions directly would mix coverage and gold contracts.

The Constant-R retry completed all E1 snapshots and DLI-best through batch 3.
The failure occurred in **DLI-best batch 4**, after two threshold
rebuild publications. Its heap held 100,000 IDs while the census and
last captured scan counted 100,135 non-tombstoned postings. The
failed exhaustive row was never recorded. Neither failed run yields
a matched-work estimate for Constant-R. The deletion-workload gate
remains open. [Constant-R failure evidence](r3_replication/DLI_BEST_CONSTANT_R_FAILURE_26074468.md)

## Provenance

- The joint machine-readable job analysis is retained as
  `PG_JOB_RESULTS_ANALYSIS.json` in the 28 November archive. Its SHA-256
  is `6afbf2c746788bcaac33422839be4aa3b3bfc720fdb855130e5a5e8004959461`.
  The [IDS/OOD report](r3_replication/R3_SHIFT_IDS_OOD_FIRST_WINDOWS.md) pins the
  aggregation script and its inputs.

- Published runner revision `f363072d276de4c35b0196c3b1c633b27b3241a2`.
  Release `vector.so` SHA-256
  `942be0a8b9466b334d2291baf2aaa3656b4fd8d3b607d658298eb7fe850f3400`.
- Remote and copied artifact manifest SHA-256 values for the passing
  jobs are `133e82efe114e167eb6413707fd95f138550630a137e4ed382c8c89dfaa7f966`
  (Insert-only) and
  `e9adbda9e60194041d40be0a59a6e8afe46188008e65fb338f60692afdc12b45`
  (Shift). Independent validators reproduced the reports.
- Qdrant `research/dli/dli_best/RESULTS_INTEGRATION_PILOT.md`
  at `34dbeffd7517c829f305c7887859a9544de7c867`, SHA-256
  `e956d72fbcb8f7347514abbd0f33bdf71ed1be1a852857c5c195812d7df9899d`.
