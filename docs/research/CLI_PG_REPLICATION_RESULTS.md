# PostgreSQL CLI replication results — PARTIAL

**Status: PARTIAL, 30 November 2026, 22:27 CET.** Sixteen of 21
execution windows passed the independent validator and archive checks.
W1 and W2 have complete coverage for their registered arms. W3 has
validated CLI and CLI-I through batch 16 and C-CLI through batch 18.
Five final W3 windows are queued. The paired primary estimates
remain pending.

- [Frozen Option A protocol](CLI_PG_REPLICATION_PREREGISTRATION.md),
  freeze commit `c3f75c60445bd36e00d5494b10afc507948b450a`.
  One plan seed (20261201), SISAP23 CLIP-768, native `halfvec(768)`
  cosine, stored-representation exact SQL gold and b_max 500.
- CLI and CLI-I use the shared v3 MLP trainer with entropy and
  imbalance triggers respectively. Exploratory C-CLI uses the
  C1 centroid router. CLI-I is retained in W2 and W3.
- Pending estimands are actual vectors scored at the first measured
  crossing of mean tie-aware R@30 = 0.90 and interpolated R@30 at
  50,000 actual scores. Use equally weighted eligible batches and
  10,000 batch-stratified paired query draws, seed 20261204. Report
  joint attainment and valid draws. The 2M exhaustive audit applies
  to 32 fixed query positions per batch/panel and stays outside the
  fitted curves.

## Jobs and gates

| Workload and panel | Arm | Finished job and window | Validator |
|---|---|---|---|
| W1 Insert-only, test | CLI | 26131252, 0–20 | Pass |
| W1 Insert-only, test | C-CLI | 26131253, 0–20 | Pass |
| W1 Insert-only, test | CLI-I | Not run in PostgreSQL (frozen Option A) | Outside design |
| W2 Constant-R, test | CLI | 26132133, 0–20 | Pass |
| W2 Constant-R, test | CLI-I | 26132134, 0–20 | Pass |
| W2 Constant-R, test | C-CLI | 26132135, 0–20 | Pass |
| W3 Shift, MQ/IDS/OOD | CLI | 26131259, 0–8 | Pass |
| W3 Shift, MQ/IDS/OOD | CLI-I | 26131260, 0–8 | Pass |
| W3 Shift, MQ/IDS/OOD | C-CLI | 26131261, 0–8 | Pass |
| W3 Shift, MQ/IDS/OOD | CLI | 26159685, 9–11 | Pass |
| W3 Shift, MQ/IDS/OOD | CLI | 26159687, 12–13 | Pass |
| W3 Shift, MQ/IDS/OOD | CLI | 26159690, 14–16 | Pass |
| W3 Shift, MQ/IDS/OOD | CLI-I | 26159686, 9–11 | Pass |
| W3 Shift, MQ/IDS/OOD | CLI-I | 26159688, 12–13 | Pass |
| W3 Shift, MQ/IDS/OOD | CLI-I | 26159691, 14–16 | Pass |
| W3 Shift, MQ/IDS/OOD | C-CLI | 26159684, 9–13 | Pass |
| W3 Shift, MQ/IDS/OOD | C-CLI | 26159689, 14–18 | Pass |

[Walltime, archive and retry audit](CLI_PG_WALLTIME_AUDIT_2026-11-30.md)

The original W2 jobs (26131254, 26131255 and 26131258) failed at
the first maintenance batch. The runner's insert-event list still
contained IDs deleted in the same batch. Their archives are excluded
from the study. The three authorized retries use the visible-cohort
correction at `89bef3fd894c7ea9e4e2fd8d16488c77829c8cb3`.
The W1 runs and first W3 windows have no deletes and used release
`6510d07`. The W2 retries retain the same frozen inputs and settings.
The W3 continuation stages are bound to release `014f309`.
[Failure and retry provenance](CLI_PG_REPLICATION_MANIFEST.json)

Require a terminal archive, its verified SHA-256 manifest, independent
receipt, live membership and stored-vector checks, named index and
sequential exact plans, accepted exhaustive control, and complete,
disjoint batch coverage. The later W3 batches are covered by the thirteen disjoint windows in
[the approved execution manifest](CLI_PG_W3_EXECUTION_WINDOWS.json).
The [W3 release checkpoint](CLI_PG_W3_CONTINUATION_2026-11-30.md) records
job IDs, walltime requests and the reboot review.

## Shared specification §7 record

All measurements in this table are pending acceptance.

| Category | Per-batch evidence required |
|---|---|
| Shape | Live rows, allocated buckets, live max/mean and bucket histogram |
| Maintenance | Split or recluster, trigger and entropy/logit diagnostics, created/removed buckets, reassignments, training and replay sizes, fine-tune epochs and seconds |
| Correctness | Exactly one membership per visible row, matching live count and known answers |
| Routing | Untouched-row L_route after fine-tuning, with centroid-only fields declared separately |
| Search | G1, strict and source-gold overlaps, vectors scored, bracketed W@0.90 and R@30 at 50K actual work |

The §7 record remains on MetaCentrum for raw verification. Only
derived JSON and documentation are retained in Git. Pending
contrasts carry no frozen verdict until all required gates and
batch coverage pass.

## Shared plan identity

Option A contributes one PostgreSQL plan per workload at seed
20261201. The peer's W1 seed 20261205 is a re-run on the same plan
(run-to-run stability). All 21 live sets, mutation files and each
query panel match. W2 differs in 20 of 21 live sets and reuses the
query panels. W3 differs in all 20 live sets and all six panels.
[Plan audit and frozen comparison](CLI_PG_CROSS_ENGINE_ADDENDUM.md)
