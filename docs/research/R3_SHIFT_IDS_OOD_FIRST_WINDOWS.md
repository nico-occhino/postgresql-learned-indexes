# R3 Shift IDS and OOD, first windows

[Complete 20-snapshot report](R3_SHIFT_IDS_OOD_RESULTS.md).

28 November 2026. Re-fitting occupied routers improved PostgreSQL
Recall@30 at nominal 50K by **2.59 pp on IDS** and **2.68 pp on OOD**
over batches 0–4. Mean scoring work at 0.90 recall fell by **38.9%**
and **23.5%**, respectively. These are descriptive five-snapshot
prefix estimates. The later windows are required for the frozen
20-snapshot report.

## Verified jobs

| Panel | PBS job | Runtime | PBS memory / request | Archive manifest SHA-256 |
|---|---|---:|---:|---|
| IDS | 26074823 | 04:12:23 | 41.19 / 64 GiB | `d80c7885d6eedb653c26cd270f3559438a6e86c9eb4a73f4ac5dad734ad4884f` |
| OOD | 26074824 | 04:20:23 | 41.23 / 64 GiB | `8b46c5ef77ac82bbda070341ffe3e763065cfc27afb88f599a4b99463edeaa32` |

Both jobs exited 0. Source `888adc8db5fa9349bb08656228be0c2fd80f395f`,
freeze `c6dbf0cf92b1c69460f513c902035f73725c0818`. Both archives
verified remotely and after transfer. The independent validator
reproduced the reports. Each job contains five snapshots, two arms,
1,000 test and 32 validation queries per snapshot, and 17 budgets
from 1K to 320K. Each reproduced 40 exact or exhaustive known-answer
summaries, 20 bracketed curves across test and validation, and 10,320
bucket selections. Approximate traces reproduced the timed IDs and
the tested search rows recorded zero fallbacks.

## Test-panel estimates

The 50K knob buys whole buckets. The table reports realized work
separately from nominal budget. Matched work is the average of the
first interpolated work crossings at mean Recall@30 = 0.90, one
crossing per snapshot. The 95% intervals are 10,000 paired resamples
with equal batch weights, restricted to this prefix.

| Panel | PG E1 → E1R R@30 at 50K | PG gain pp [95% CI] | Mean PG vectors scored at 50K E1 → E1R | Mean PG work at 0.90 E1 → E1R |
|---|---:|---:|---:|---:|
| IDS | 94.71% → 97.30% | +2.59 [+2.37, +2.82] | 51,177 → 49,877 | 38,581 → 23,575 |
| OOD | 91.41% → 94.09% | +2.68 [+2.42, +2.94] | 51,017 → 49,823 | 51,901 → 39,685 |

| Panel | Batch | PG R@30 at 50K, E1 → E1R | PG work at 0.90, E1 → E1R | PG p95 ms at 50K, E1 → E1R |
|---|---:|---:|---:|---:|
| IDS | 0 | 99.95% → 99.95% | 16,127 → 15,769 | 18.92 → 18.79 |
| IDS | 1 | 98.10% → 98.81% | 29,291 → 18,930 | 24.02 → 27.33 |
| IDS | 2 | 95.60% → 97.00% | 36,407 → 26,648 | 32.12 → 32.38 |
| IDS | 3 | 91.70% → 95.65% | 48,155 → 27,894 | 41.36 → 36.73 |
| IDS | 4 | 88.20% → 95.10% | 62,926 → 28,634 | 48.62 → 40.97 |
| OOD | 0 | 99.90% → 99.88% | 26,744 → 23,196 | 19.46 → 18.70 |
| OOD | 1 | 96.13% → 96.72% | 36,691 → 31,938 | 23.50 → 25.45 |
| OOD | 2 | 91.72% → 93.95% | 47,110 → 38,316 | 29.25 → 30.06 |
| OOD | 3 | 86.30% → 91.22% | 66,784 → 46,262 | 38.75 → 32.92 |
| OOD | 4 | 83.03% → 88.68% | 82,177 → 58,713 | 47.40 → 36.86 |

Latency measures the same PostgreSQL job and nominal knob within
each row. The two panel jobs used different nodes. The wider work
reduction appears by batch 4, while latency at the nominal knob
varies over the prefix. The p95 values do not estimate latency at
matched recall.

## Matched Qdrant prefix

The join used Qdrant job 25859944, the same plan and the same panel
and query ordinals. The peer plan and query-row files were verified
against the archive manifest, and PostgreSQL verified the SHA-256
for each query payload against the shared plan and its own archive.

| Panel | Qdrant E1 → E1R R@30 at 50K | Qdrant gain pp [95% CI] | PG − Qdrant E1 pp [95% CI] | PG − Qdrant E1R pp [95% CI] |
|---|---:|---:|---:|---:|
| IDS | 94.59% → 97.38% | +2.79 [+2.58, +3.01] | +0.12 [−0.16, +0.40] | −0.08 [−0.30, +0.12] |
| OOD | 90.48% → 93.12% | +2.64 [+2.37, +2.92] | +0.94 [+0.68, +1.20] | +0.97 [+0.78, +1.15] |

The retraining gains are close on this prefix in both engines.
PostgreSQL's two OOD arms started from about a one-point recall
advantage. The comparison does not isolate the effect of scoring
representation, router state or search choices. These intervals are
descriptive. The frozen confirmatory Shift question used MQ.

The prefix exposed an offline analyzer assumption that every panel
had a root-level query file. IDS stores a distinct file per batch.
The correction uses frozen plan paths, verifies their hashes and
retains the full four-window requirement for the production
descriptive analyzer. The archives and protocol were unchanged.

## Reproduction

- Peer Shift plan SHA-256 `32395bddbc1f20741a75ed78f6c535d6bc04fdec12702e0175ac374fc2079760`
  and archive manifest SHA-256 `40df4592621020cabc444582a2595c7d1f5e7ec6c587fd2c8d1bb692162c2309`.
- `Research-Results/2026-11-28-pg-completed-jobs` contains
  `PG_JOB_RESULTS_ANALYSIS.json` (SHA-256
  `6afbf2c746788bcaac33422839be4aa3b3bfc720fdb855130e5a5e8004959461`)
  and `summarize_completed_jobs.py` (SHA-256
  `bb8862e2e0f66ee9c10a38429295f9e64c12f9a32f8d23a11f44a5ddea8bd168`).
  Run the script with the archive root for the seven jobs, the Qdrant
  Shift archive, and the failed PostgreSQL DLI-best archive root as
  its three arguments. Use the PostgreSQL repository on `PYTHONPATH`
  at or after analyzer fix `cbb8c85a6b5eba53d338ec1502e82a4c6a13e57f`.
