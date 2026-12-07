# PostgreSQL and Qdrant CLI comparison addendum

**Status: FROZEN — 30 November 2026.** The author authorized
freezing this comparison before opening the PostgreSQL CLI
verdicts. The PostgreSQL W3 jobs had started. This is a
pre-analysis addendum and makes no change to either primary
experiment. The commit introducing this file records the freeze.

## Eligible cells

Match the SISAP23 CLIP-768 plan, ordered mutations, per-batch live
IDs, ordered query IDs and query payload hashes. Admit only complete
cells under each engine's existing gates. PostgreSQL uses frozen
Option A at seed 20261201. For every admitted row here, compare
against Qdrant A8 seed 20261201 with b_max = 500 in both engines.

| Workload | Panels | Shared CLI arms |
|---|---|---|
| W1 Insert-only | test, batches 1–20 | CLI and exploratory C-CLI. W1 CLI-I was not run in PostgreSQL (frozen Option A). |
| W2 Constant-R | test, batches 1–20 | CLI, CLI-I and exploratory C-CLI. PostgreSQL uses only the three accepted W2 retries. |
| W3 Shift | MQ, IDS and OOD separately, batches 0–19 | CLI, CLI-I and exploratory C-CLI in each panel. |

Batch 0 for W1 and W2 remains descriptive. A workload or panel
without admitted, matching data stays unavailable. Qdrant seed
20261205 and W4/W5 have no separately executed PostgreSQL
counterpart. The 20261205 W1 label gives a re-run on the same
plan (run-to-run stability) where plan identity is verified.
Use its evidence only in the peer's stability reporting.
PostgreSQL repeated windows replay a common prefix for evaluation
of disjoint ranges. This gives one plan per workload.

PostgreSQL stores halfvec with SQL exact gold over its stored
representation. Qdrant's Stage B drives an appendable Float16
cosine segment with normalized storage and its own G1 oracle.
Report the source-gold sensitivity when available. W3's Qdrant
panels each replay the plan. PostgreSQL replays one prefix per
window and evaluates all three panels in that window. Both retain
their backend-specific visibility, publication and training
paths. Descriptive cross-engine differences can reflect those
paths or representation differences.

## Estimands and reporting

- Use mean actual vectors scored at the first measured crossing
  of mean G1 Recall@30 = 0.90. Use each engine's frozen points
  and interpolation rules, label first-point bounds and report
  unbracketed cells. Use only jointly attained batches for work
  ratios and report the denominator and attainment fraction.
  Also report G1 Recall@30 interpolated at 50K actual scores.
- Compare CLI-I/CLI and C-CLI/CLI within each engine. Compare
  the resulting directions and effect sizes across engines
  descriptively on matched eligible cells. Keep C-CLI exploratory
  and report per-batch triggers and maintenance seconds as
  descriptive diagnostics with their timing scope.
- Against E1, report Qdrant's matching CLI/E1, CLI-I/E1 and
  C-CLI/E1 work ratios where the admitted A8 and E1 cells
  share the plan and panel. PostgreSQL's available E1 studies
  use other plan or panel definitions. A PostgreSQL CLI/E1 cell
  requires an independently verified same-plan, same-panel E1
  archive. Leave it unavailable otherwise. Do not divide by an
  E1 curve from R3, infer missing controls, or pool seed labels.
- Use the existing 10,000-draw batch-stratified paired query
  bootstrap with seed 20261204 within each comparison. Preserve
  pairing by batch and query. Each engine's native verdict rules
  remain in force. Across engines the comparison is descriptive
  and assigns no superiority, equivalence or replication verdict.
  Do not compare engine latency. Wait for Qdrant A8 completion
  before running the cross-engine comparison.

## Pins

- PostgreSQL Option A freeze `c3f75c60445bd36e00d5494b10afc507948b450a`.
  [Protocol](../CLI_PG_REPLICATION_PREREGISTRATION.md)
- Qdrant A8 `331ce6256e370f19f04bd329dd865fe3ec490a2e`,
  preregistration SHA-256 `64c8f8dd236b492b98e6ef0da8f6ec4af898019195a7fe0be6fc0a85ec97c213`.
  [Frozen A8](https://github.com/nico-occhino/qdrant/blob/331ce6256e370f19f04bd329dd865fe3ec490a2e/research/dli/final_benchmark/PREREGISTRATION.md#a8-2026-11-30-before-any-cli-primary-data-the-cli-arms-enter-the-primary)
- Qdrant W1 identity correction `41b787803e7ede9f0fae4c525603ad055dbf5fc0`,
  results document SHA-256 `efcc41ca37bf1727fe4d79f2656ebc384c4d5efe252077ffb05b4106c3574cc1`.
- PostgreSQL and Qdrant [plan-identity receipt](../CLI_PG_PLAN_IDENTITY.json).

Freeze recorded locally at `2026-11-30T23:00:08+01:00`.

## Plan identity verified before opening verdicts

The audit compared both shared plan ledgers and verified actual
mutation, ordered query-ID and Float32 query files against their
ledger SHA-256 entries in place. The PostgreSQL staged 20261201
ledgers, mutations and primary panels match the corresponding
Qdrant inputs in all three workloads.

| Shared plan pair, 20261201 vs 20261205 | Different live-set hashes | Different ordered query IDs or query bytes | Interpretation |
|---|---:|---|---|
| W1 | 0/21 | 0/21 in each of test, validation and calibration | Re-run on the same plan (run-to-run stability). Insert and delete payloads are byte-identical across batches. |
| W2 | 20/21 | 0/21 in each of test, validation and calibration | Distinct deletion streams with shared panels. Only batch 0 has the same live set. |
| W3 | 20/20 | 20/20 in each of MQ, IDS, OOD and their validation panels | Distinct insert streams and query panels. |

The derived receipt SHA-256 is
`287aebe142914400a9da6b27a81b3778738ec67a4892f29fa772db9e709d7002`.
PostgreSQL executed only seed 20261201 in Option A. The 20261205
comparison concerns input identity and the interpretation of the
Qdrant runs. It adds no PostgreSQL observations and changes no
verdict threshold.

## Peer completeness annotation, 1 December 2026

Qdrant primary W3 IVF, seed 20261205, job
`26079665.pbs-m1.metacentrum.cz` is **failed gate (walltime),
descriptive only**. The author reports termination at 64 hours
with 19 of 20 batches complete. Under Qdrant A7.5, report only
verified batches 1–18, paired over those same batches, with no
verdict. This IVF cell is outside the matched PostgreSQL CLI
estimands. The peer A8 CLI jobs are reported gate-passing. This
annotation was recorded before reading either engine's CLI
verdicts and changes no admission rule, metric or threshold.
