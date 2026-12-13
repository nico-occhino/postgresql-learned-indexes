# PostgreSQL protocols for author review, 13 December 2026

All four notes are proposals. Freeze each separately before extraction, rehearsal or collection.
Reference Qdrant research/dli/final_benchmark/PREREGISTRATION.md at 95b02a441 and the dated
Task 4.3 PostgreSQL notes. Existing results and families remain unchanged.

## Common execution and admission

Use build 26336463 without native changes. Keep autovacuum off. For every new delete batch,
including prefix replay, run VACUUM (INDEX_CLEANUP ON) live on controls after writes, preserve
learned cleanup and log each separately. Include cleanup in maintenance. Pin plans, panels, gold,
models, grids, hardware and source hashes before staging. Require named plans, census and live-ID
digest, exhaustive gold checks where applicable, checksum verification and exact window coverage.
Stop on failure and record it. Require approval and a manifest entry for every submission or resume.
Use the reference study's paired bootstrap, attainment, bound and multiplicity rules, with PostgreSQL
total scored vectors and measured latency. Keep index-only work separate. Publish all exclusions.
Commit analyzer and production hashes before peer access. Require relative agreement within 1e-9 and
identical decisions before release.

## A12-PG and A14.1-PG

Post hoc descriptive analysis only. Use released F-PG independent test cells by workload, selectivity
and arm including CLI and C-CLI, and D-PG by shard count and arm. Separate original and single-cluster
latency. Keep M-PG budget and build evidence separate. No pooling across studies, duplicate replay,
validation panels or sensitivity replacement. Preserve the W2 control limitation. Use eligible
batches 1–20 for streams, report exclusions and denominators. No new cleanup or runs.

1. For each batch interpolate mean G1 Recall@30 at 50,000 total scores between adjacent bracketing
   mean-work points. Below the minimum mark unreachable. Above the maximum report the largest
   grid setting with its work and a capped flag. Report batch mean and range, with flag counts.
2. At first G1 crossing of 0.90 report G1 and plain source recall together where recorded,
   p50 and p95 using Task 4.3 order statistics, and mean available posting, candidate, dead-score
   and fallback counters. Mark absent fields unknown and unattained batches explicitly.
3. Separate index and heap bytes, process peak RSS and PBS memory. Report build time separately.
   Attribute each logical batch once using the first admitted query partition in ascending query
   order. Use elapsed critical path across shards only where recorded. Never sum concurrent durations.
4. Propose recording A12.1e concurrent service as unrun, as in Qdrant. Make no concurrency claim.
5. For complete, comparable streams let SC be mean batch p50 seconds at the crossing, MC mean
   batch write plus maintenance seconds and I mean inserted count. Report SC + MC/(I QF) for
   QF = 0.001, 0.01, 0.1, 1, 10, 100, 1000. Keep work separate. For DLI-best versus each
   matched comparator report positive finite (MC_X − MC_Y)/(I (SC_Y − SC_X)), otherwise
   report dominance or equality from both terms. Suppress unsupported values and explain gaps.
6. Translate to single-thread QPS from reciprocal mean query seconds, IPS and DPS from counts
   over maintenance seconds and index bytes per live point. Compare directions only with
   Sommerová Tables 4.8–4.9 and Plhák §5.2, recording hardware, budget, scale and memory definition.
   Disclose threading, node and soft-budget differences. Check units, grid boundaries, ties,
   missing counters and direct substitution at break-even on fixtures.

## A14.3-PG

Reuse task43_dpg.py CLI and C-CLI at S = 1, 2, 4, one shard per node. Await one maintenance
step per shard after each batch before evaluation. Require one cluster and CPU model across jobs,
scatter grouped by cluster and verify actual hosts. Match HNSW model and cluster for confirmatory
latency or label those contrasts descriptive. Do not mix original and rerun controls.
First compare 100K two-local-shard and two-node work and recall exactly, including known exhaustive
answers. Investigate any divergence before scaling. D-CLI size 16 follows A14.3 and §5.2 with A2,
each arm at 2 and 4 versus itself at 1 and HNSW at matched S, work and latency.

## W3–W5-PG

Use E1, DLI-best, S-LMI 10,000, IVF 10,000 and HNSW m=16. W3 uses 20261201 and 20261205,
chain order with last cluster withheld, mq, ids and ood test panels of 1,000 each, batches 0–19.
Read batch-specific ids queries. W4 and W5 use only 20261201 per A6, 45,000 inserts with
4,500 and 22,500 random deletes respectively, test 1,000, batches 1–20 and descriptive baseline.
Apply §5 paired ratios of batch means on mutual attainment and report attainment. Preserve the
reference primary families and replication rule, with A6 single-seed contrasts descriptive.
Validate all panel hashes, held-out disjointness and gold before use. Replace filter-specific
21-snapshot assumptions in a separate driver. Check split versus uninterrupted fixture replay.

## A9-PG

Propose cosine subset only, retaining the original A9 family denominators and reporting omitted
Euclidean and inner-product cells as unavailable. Confirm metric and access before inclusion.
Use imagenet-align-640-normalized, arxiv-nomic-768, landmark-nomic-768, coco-nomic-768 OOD
and conditional DreaMS 1024 (owner and licence check, 1,000 held out with 20261207).
Use W1 and W2 seed 20261206, baseline plus 20 batches, native dataset sizes and A9 test panels.
Follow A9.4 and dated amendments for E1, DLI-best, HNSW 16, S-LMI/4 and both CLI variants,
retaining exploratory labels and A9-A/B/C rules. Verify final arm mapping before freeze.
Rebuild static 10,000-bucket model at 0, 4, 8, 12, 16, 20. Require exact live delta scan and
merge between rebuilds, counting all work. Gate on disjoint coverage, deletes, ties, halfvec
rounding and exhaustive recall. Parameterize dimensions in loader, SQL, trainer and gold checks.
If the sealed runtime cannot support an arm, stop for a scope decision.

## Preliminary capacity scenarios

These are allocation scenarios, not measured durations or submission requests. A12 requires zero
new benchmark node-hours. D-PG's learned partition template gives 2 × (4 + 8×2 + 8×4) = 104
node allocations for A14.3, or 1,248 node-hours at 12 h each and 2,288 at 22 h, plus smoke.
W3–W5 give 40 arm-panel streams (30 + 5 + 5). A9 gives up to 60 (5×2×6).
One 12 h window per stream costs 480 and 720 node-hours respectively. Four cost 1,920 and
2,880. At four windows plus the 12 h distributed scenario, 6,048 node-hours require 12 continuously
occupied nodes over 21 days before queue delay, smoke and retries. Neither scenario bounds runtime.

Before authorization replace assumptions with per-arm timings. For each window sum setup,
prefix writes and maintenance, evaluation and save time, multiply by 1.5 and require at most
22 h (14 h 40 min raw). Split queries if one batch exceeds that budget. Use 8 CPUs, 96 GB,
AMD excluding zenon per node. Check file quota before staging. Prioritize A12 then A14.3,
W3–W5 and A9 pending author allocation. Target collection by 3 January.
