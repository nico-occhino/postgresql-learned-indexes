# Imbalance-triggered retraining on PostgreSQL S2

The frozen 8× trigger improved mean MQ Recall@30 at the nominal 50K
budget by **1.20 percentage points** over E1. It recovered **39.4%**
of the E1R gain and used **12.1%** of E1R's trainer wall time. The
preregistered criterion required at least 50% recovery, a positive
lower confidence bound, and no more than 50% of E1R trainer time.
The recovery criterion was unmet. The threshold fired once and
remains at its preregistered value.

## Scope and quality

The independent S2 Shift stream used seed 20261127, source rows
1,000,001–2,000,000, stored-halfvec cosine gold and the fixed MQ
validation/test panels. All seven disjoint measurement windows passed
archive and validator checks. The test mean weights all 20 snapshots
equally with the same 1,000 query IDs per snapshot. All 1,052,640
timed rows across validation and test passed the scope checks.

| Arm | Mean MQ R@30 at 50K | Final R@30 at 50K | Final scored vectors at R@30 = 0.90 |
|---|---:|---:|---:|
| E1 | 80.83% | 84.77% | 76,410 |
| 8× trigger | 82.03% | 84.42% | 77,502 |
| E1R | 83.88% | 83.53% | 101,178 |

All three arms bracketed 0.90 in all 20 snapshots. Work is actual
vector scores, interpolated within measured brackets. The final
snapshot is descriptive and can rank the arms differently from the
pooled fixed-budget contrast.

| Paired contrast at 50K | Delta (pp) | Primary 95% CI (pp) | Shared-query 95% CI (pp) |
|---|---:|---:|---:|
| Trigger − E1 | +1.20 | [+1.03, +1.39] | [+0.86, +1.55] |
| E1R − E1 | +3.05 | [+2.84, +3.27] | [+2.63, +3.47] |
| Trigger − E1R | −1.85 | [−2.04, −1.65] | [−2.21, −1.50] |

The frozen bootstrap uses 10,000 resamples. The sensitivity interval
resamples the same query IDs jointly across batches.

## Mechanism and cost

The policy retrained once beyond ordinary E1 fitting, at publication
44 on level 2, where the largest bucket was 9.868× the mean. The
largest recorded occupied level-1 ratio was 5.571×. The archived
analysis provides maxima and means by batch and occupied target level.
The triggered publication took 31.47 s, with 11.51 s trainer wall time
in the final replay.

| Arm | Publications | Fits | Trainer wall (s) | Synchronous maintenance total (s) | Publication p95 (s) |
|---|---:|---:|---:|---:|---:|
| E1 | 183 | 20 | 70.69 | 336.65 | 5.63 |
| 8× trigger | 183 | 21 | 82.13 | 416.00 | 5.86 |
| E1R | 183 | 183 | 679.40 | 1,500.40 | 31.19 |

All costs here use the final job's single full-prefix replay, once.
The trigger's decision census took 50.51 s in that replay. The archive
does not contain per-arm trainer CPU or independent buffer-ready
timestamps. Publication duration is synchronous maintenance start to
commit. The sustained-write operational criterion is a separate test.
The selective policy bought a modest recall improvement for little
training. One S2 stream does not establish transfer to another stream,
and the Qdrant S1 run uses a different plan. Cross-engine comparison
requires validated reciprocal S2 evidence.

## Provenance

Frozen protocol `7dedbad`; release revision
`c9d290202c7d8f4ae0483f1bd5f1d25d631d794f`. The retained
`2026-11-28-pg-completed-jobs/TRIGGER_PRIMARY_ANALYSIS.json` stores all
curves, paired intervals and occupied-level imbalance, SHA-256
`ff5d76e9e22b84570d92a08236ebfd8270064eae8b099dbca34c788b840694d1`.

| PBS job | Batches | Archive manifest SHA-256 |
|---|---|---|
| 26000095 | 0–2 | `4fb0872bd6c96d967beb47cc97e8ae7c5f849d501c00dec49a0f78171b1ed4c2` |
| 26041878 | 3–5 | `aca24356be9af0325bcda1d03514bd7605c5c820c13c85bc7da7564404655a5b` |
| 26041881 | 6–8 | `0ea92b5c863a1a06ec9a7931d4434ca722cd7f90597878a5da4f1cc5ec89d297` |
| 26041906 | 9–11 | `6c3612d75fff8154d540e6510a870c0d7112483e7bd815a9a42a33efbc520366` |
| 26074473 | 12–14 | `fcc7b2f0f79d5af9af585c549fb6c43ccaadf2ca14b74595cf9c95bc11b671b5` |
| 26074818 | 15–17 | `090c23a516b9e7bbd1da72fa65ffadc43b0533a3e6f9796b031af4cf5c52b99e` |
| 26074822 | 18–19 | `6a5d6e67dd3c6ee84ac309349d974104df4edf150c30095bfaf5d14d236b0b22` |
