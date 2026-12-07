# PostgreSQL CLI replication results

**Status: complete, 1 December 2026.** All 21 scheduled windows passed.
The original three W2 jobs remain excluded. W1 CLI-I was **not run,
frozen Option A**. PostgreSQL used one mutation plan per workload and
matched Qdrant's seed-20261201 inputs. Peer W1 seed 20261205 is a
re-run on the same plan (run-to-run stability).
[Plan identity and frozen cross-engine comparison](CLI_PG_CROSS_ENGINE_ADDENDUM.md)

## Registered comparisons

W@0.90 is the mean actual vectors scored at the first measured
crossing of mean G1 Recall@30 = 0.90. R50 is G1 Recall@30 at
50,000 actual scores. Work ratios are variant divided by CLI.
Recall differences are variant minus CLI in percentage points.
Each contrast uses its own jointly attained batches, with equal
batch weights. Intervals use 10,000 paired, batch-stratified
query resamples, seed 20261204. C-CLI and work cells below 80%
joint attainment are descriptive. No extrapolation was used.

| Workload | Panel | Variant | Mean W@0.90 CLI → variant | Work ratio [95% CI] | Joint W batches / valid draws | R50 difference pp [95% CI] | Joint R50 batches / valid draws | Interpretation |
|---|---|---|---:|---|---:|---:|---:|---|
| W1 | test | C-CLI | 12,157 → 4,766 | 0.392 [0.385, 0.399] | 20/20; 10,000 | 1.715 [1.642, 1.791] | 20/20; 10,000 | Exploratory |
| W2 | test | C-CLI | 5,529 → 3,374 | 0.610 [0.603, 0.617] | 20/20; 10,000 | 0.096 [0.083, 0.109] | 20/20; 10,000 | Exploratory |
| W2 | test | CLI-I | 5,529 → 5,529 | 1.000 [1.000, 1.000] | 20/20; 10,000 | 0.000 [0.000, 0.000] | 20/20; 10,000 | Direction unresolved |
| W3 | ids | C-CLI | 17,019 → 6,821 | 0.401 [0.392, 0.410] | 19/20; 10,000 | 2.155 [2.074, 2.239] | 19/20; 10,000 | Exploratory |
| W3 | mq | C-CLI | 40,217 → 16,069 | 0.400 [0.393, 0.407] | 20/20; 10,000 | 5.356 [5.227, 5.483] | 19/20; 10,000 | Exploratory |
| W3 | ood | C-CLI | 58,524 → 29,511 | 0.504 [0.496, 0.512] | 12/20; 5,946 | 7.271 [7.118, 7.423] | 19/20; 10,000 | Exploratory |
| W3 | ids | CLI-I | 17,019 → 12,384 | 0.728 [0.712, 0.744] | 19/20; 10,000 | 0.742 [0.658, 0.828] | 19/20; 10,000 | Work CI below parity |
| W3 | mq | CLI-I | 40,217 → 34,650 | 0.862 [0.846, 0.877] | 20/20; 10,000 | 1.012 [0.881, 1.139] | 19/20; 10,000 | Work CI below parity |
| W3 | ood | CLI-I | 59,848 → 61,166 | 1.022 [1.006, 1.039] | 11/20; 5,762 | -0.393 [-0.555, -0.229] | 19/20; 10,000 | Descriptive (attainment) |

The derived analysis records every measured crossing, first-point upper
bound, unattained batch and valid-draw count. A CI that includes parity
gives no directional conclusion under the PostgreSQL analysis. This is
a single-plan result for each workload. The PostgreSQL experiment contains
no same-plan E1 arm and no cross-engine latency comparison.

### Interpretation

CLI-I used 13.8% fewer scores on Shift MQ and 27.2% fewer on
IDS at Recall@30 = 0.90. Its work interval was below parity on
both panels. OOD jointly attained the target in 11 of 20 batches
and remains descriptive. On Constant-R, the two MLP arms returned
equal estimated work and R50 on this plan. Neither drift trigger
fired. All 21 batches have matching logged model and bucket state.
[Per-batch W2 audit](CLI_PG_W2_TRIGGER_AUDIT.md)

Exploratory C-CLI used 39–61% of CLI's matched-recall work across
the reported cells. Its OOD estimate covers only 12 of 20 batches.
Lower scoring work need not imply cheaper index maintenance.
For example, the logged Shift CLI-I preparation and publication
intervals sum to 2,979.46 s versus 921.04 s for CLI, with nine
versus three DEDRIFT events. The windows span different hosts, so
these observed totals describe the configuration and run costs
without isolating a treatment effect on time.

## Archive admission

| Workload | Arm | Batch range | PBS job | Minimum exhaustive G1 |
|---|---|---|---|---:|
| W1 | CLI | 0–20 | 26131252 | 1.000000 |
| W1 | C-CLI | 0–20 | 26131253 | 1.000000 |
| W2 | CLI | 0–20 | 26132133 | 1.000000 |
| W2 | CLI-I | 0–20 | 26132134 | 1.000000 |
| W2 | C-CLI | 0–20 | 26132135 | 1.000000 |
| W3 | CLI | 0–8 | 26131259 | 1.000000 |
| W3 | CLI | 9–11 | 26159685 | 1.000000 |
| W3 | CLI | 12–13 | 26159687 | 1.000000 |
| W3 | CLI | 14–16 | 26159690 | 1.000000 |
| W3 | CLI | 17–18 | 26175253 | 1.000000 |
| W3 | CLI | 19–19 | 26175256 | 1.000000 |
| W3 | CLI-I | 0–8 | 26131260 | 1.000000 |
| W3 | CLI-I | 9–11 | 26159686 | 1.000000 |
| W3 | CLI-I | 12–13 | 26159688 | 1.000000 |
| W3 | CLI-I | 14–16 | 26159691 | 1.000000 |
| W3 | CLI-I | 17–18 | 26175254 | 1.000000 |
| W3 | CLI-I | 19–19 | 26175258 | 1.000000 |
| W3 | C-CLI | 0–8 | 26131261 | 1.000000 |
| W3 | C-CLI | 9–13 | 26159684 | 1.000000 |
| W3 | C-CLI | 14–18 | 26159689 | 1.000000 |
| W3 | C-CLI | 19–19 | 26175255 | 1.000000 |

The original W2 jobs (26131254, 26131255 and 26131258) failed at
the first maintenance batch. The runner's insert-event list still
contained IDs deleted in the same batch. Their archives are excluded
from the study. The three authorized retries use the visible-cohort
correction at `89bef3fd894c7ea9e4e2fd8d16488c77829c8cb3`.
The W1 runs and first W3 windows have no deletes and used release
`6510d07`. The W2 retries retain the same frozen inputs and settings.
The W3 continuation stages are bound to release `014f309`.
[Failure and retry provenance](../CLI_PG_REPLICATION_MANIFEST.json)

The final five W3 archives were checked with the independent validator
again. All regenerated receipts equal the archived receipts. The W3
audit verified every archived checksum manifest in place. The earlier
W1 and W2 receipts were already independently admitted and were
rechecked against the saved analysis inputs and result hashes.
All five final jobs exited zero. PBS showed no planned reboot overlap
on the assigned hosts at the live and post-run checks.

## Cross-window reproducibility, descriptive

| Arm | Shared batch | Logged logical state | Preparation digest | Differing logical fields |
|---|---:|---|---|---|
| C-CLI | 8 | identical | identical | None observed |
| C-CLI | 13 | identical | identical | None observed |
| C-CLI | 18 | differing | differing | allocated_buckets, bucket_ids, bucket_sizes, model_sha256, trigger history |
| CLI | 8 | differing | differing | allocated_buckets, bucket_ids, bucket_sizes, model_sha256, trigger history |
| CLI | 11 | identical | identical | None observed |
| CLI | 13 | differing | differing | allocated_buckets, bucket_ids, bucket_sizes, model_sha256, trigger history |
| CLI | 16 | differing | differing | allocated_buckets, bucket_ids, bucket_sizes, model_sha256, trigger history |
| CLI | 18 | differing | differing | allocated_buckets, bucket_ids, bucket_sizes, model_sha256, trigger history |
| CLI-I | 8 | differing | differing | allocated_buckets, bucket_ids, bucket_sizes, model_sha256, trigger history |
| CLI-I | 11 | identical | identical | None observed |
| CLI-I | 13 | identical | identical | None observed |
| CLI-I | 16 | differing | differing | allocated_buckets, bucket_ids, bucket_sizes, model_sha256, trigger history |
| CLI-I | 18 | differing | differing | allocated_buckets, bucket_ids, bucket_sizes, model_sha256, trigger history |

The preparation digest binds physical identifiers. Matching the logged
logical state cannot establish identical per-bucket membership because
the release did not log canonical membership hashes. A replay
difference carries no added acceptance rule. The eight differing
boundaries all retained identical live-ID hashes. Each used a
different CPU model across its two replays. The C-CLI model first
differed at batch 3 in the pair compared at batch 18. C-CLI
has no MLP, so the data cannot isolate training variability as
the sole explanation. The experiment did not isolate host effects.
The paired bootstrap conditions on the observed replay trajectories
and does not estimate uncertainty from re-running them.
[Local C-CLI numerical-dispatch diagnostic](CLI_PG_CCLI_REPLAY_DIAGNOSIS.md)

## Maintenance and routing record

| Workload / arm | Post-build batches | Growth triggers | Drift triggers | DEDRIFT | Trainer and preparation s | Publication s |
|---|---:|---:|---:|---:|---:|---:|
| W1/C-CLI | 20 | 0 | N/A | 0 | 12.34 | 2267.41 |
| W1/CLI | 20 | 0 | 0 | 0 | 1311.74 | 802.39 |
| W2/C-CLI | 20 | 0 | N/A | 0 | 1.31 | 35.51 |
| W2/CLI | 20 | 0 | 0 | 0 | 61.49 | 66.22 |
| W2/CLI-I | 20 | 0 | 0 | 0 | 60.55 | 66.15 |
| W3/C-CLI | 19 | 1 | N/A | 1 | 98.27 | 1561.72 |
| W3/CLI | 19 | 0 | 3 | 3 | 433.20 | 487.84 |
| W3/CLI-I | 19 | 0 | 9 | 9 | 1695.71 | 1283.75 |

Times are sums of logged maintenance intervals for assigned batches.
They exclude batch 0, ingest, prefix duplicates, and uninstrumented
work. W3 windows may use different hosts. These are descriptive
operational measurements. The derived admission record also retains
live and bucket counts, entropy, logits, replay, epoch, space and
routing fields when logged.

## Reproducibility

MetaCentrum analysis directory, relative to the project archive root `postgresql-cli-replication-20261129/analysis-20261201.GxI9rCco`.
The in-place driver `analyze_verified.py` has SHA-256
`f200327d03cc0a346c72dd5517ab9eb980bae98c868de3818f90e98458479747`.
It used the tracked analysis and validation code at `4a37c18`
with NumPy 2.2.4.
Raw archives stay under the campaign's `runs/` tree. Only derived
evidence is tracked here. Cross-engine conclusions are a separate
descriptive comparison under the frozen addendum.

- [CLI_PG_PRIMARY_ADMISSION.json](../CLI_PG_PRIMARY_ADMISSION.json), SHA-256 `89933575726c27162d26ac204f3d486b030d4d673a8dd967336ee65994cf46a8`.
- [CLI_PG_W3_BOUNDARY_ANALYSIS.json](../CLI_PG_W3_BOUNDARY_ANALYSIS.json), SHA-256 `d387d8bfc60f741abb456fe6c74a4274d778baa2b1f927fa9bfaad373e0a0829`.
- [CLI_PG_PRIMARY_ANALYSIS.json](../CLI_PG_PRIMARY_ANALYSIS.json), SHA-256 `d082cf37cf958060187fbf158bf8c8d16a07b49be9cdc362915abdd8b7543edd`.

Qdrant primary W3 IVF, seed 20261205, job 26079665, remains
**failed gate (walltime), descriptive only**. A7.5 admits batches
1–18 on the same paired batches and assigns no verdict.
