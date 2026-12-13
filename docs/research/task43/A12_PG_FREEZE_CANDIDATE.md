# A12-PG final proposal for author freeze, 13 December 2026

Post hoc, descriptive. This supersedes the earlier secondary draft. The audit read schema
keys and operational runtimes for scheduling. No new secondary performance results computed.
No concurrency runs or claims (A12.1e). No new cleanup. Preserve all prior decisions.

## Availability and units

Each listed arm inherits the whole row. The schema audit sampled existing W1 and W2
test_ind_1 logs for all six arms, all six 1M build and capped evaluation schemas, and
D-PG rerun parts for both arms at S=1,2,4. Verify every admitted archive at extraction.
Six means E1, DLI-best, CLI, C-CLI, HNSW and IVFFlat. Never pool sources.

| Source and scope | Direct observations | Derived quantities possible | Missing or incompatible |
|---|---|---|---|
| F-PG six, W1 and W2 separately by independent selectivity | scored_total, index/rerank, raw_candidates, hits, k_eff, server_ns, budget | fixed-work recall, target recall and serial server QPS | filtered only, no clean write interval or IPS/DPS, AC or break-even |
| F-PG W2 matched HNSW and IVFFlat | same plus explicit cleanup seconds | separate matched note only | scheduled cleanup differs from released controls |
| D-PG W1 DLI-best and HNSW by S and run series | summed and shard scores, executor scores, hits, client and shard times, composite maintenance_seconds | fixed-work and crossing recall, client QPS, descriptive harness update rates and cost below | no isolated write or index-only maintenance time, original latency placement confound |
| M-PG W1 six builds at S=1 | full grid at batch 20, hits, work, client and server time, composite setup and batch intervals | batch 20 recall and client QPS only, separate harness update rates | no stream search average or AC |
| M-PG W1 six capped evaluations by cap and pass | selected knob only, scored, recall, client and server time, cap and cgroup observations | selected-setting recall and client QPS by pass | no new crossing, 50K interpolation or write phase |

For every row, dead-entry counts, unlogged candidates, isolated relation sizes and peak
process RSS are unknown unless independently recorded with units and identity. The audited
query schemas do not supply them. Do not equate M-PG F, a snapshot archive, a cap, cgroup
peaks or PBS memory to heap, index bytes or RSS. No footprints inferred. No plain source
gold from G1. Only report plain recall if matching source gold IDs and tie semantics are
verified, otherwise unknown. A filtered panel with k_eff below 30 is labelled by its actual
denominator. Exclude k=0 explicitly. W2 original HNSW and IVF lack batch cleanup. Learned
arms clean after deletes. W1 has no deletes. Do not translate filtered results to unfiltered.

## Locked definitions proposed

Use the released input hashes and admissions. Require checksums, complete grids, unique
(arm, study, workload, S, panel, batch, query, knob, series, cap, pass) and queries 0–999.
Exclude prefix-only records. For timings repeated across partitions use exactly the partition
containing query 0. Reject duplicates and incomplete coverage. Use snapshots 1–20 except
M-PG search at 20. Report all missing cells, flags and denominators. No imputation.

Use actual scored_total. Scan ascending knob order. Use the first exact 50,000 or adjacent
straddling pair and linear interpolation of mean G1 in mean work. Mark unreachable above
the budget throughout and capped at largest knob below it throughout. Report capped rows
separately. For each crossing use first 10 × integer hits ≥ 9 × n × k, no interpolated timing.
Report mean batch recall and range, raw candidate mean if observed, p50 and p95 using
zero-based floor(p n). QPS is reciprocal mean query seconds over equally weighted complete
batches, no parallelism implied. Mark missing crossings and suppress incomplete-stream rates.

D-PG and M-PG maintenance_seconds include ANALYZE, membership checks and census.
Propose reporting separately labelled harness throughput (insert count divided by this
interval, aggregate by ratio of sums). No delete rates on insert-only streams. Pure IPS,
DPS, AC and break-even remain unavailable without compatible timing boundaries. Do not
substitute wall_seconds. If the author approves a separate D-PG harness proxy, use only
matched, complete W1 streams within each S and series. SC is mean client p50 seconds at
the crossing, MC mean composite interval and I=45,000. Report SC + MC/(I QF) for
QF = 0.001, 0.01, 0.1, 1, 10, 100, 1000, and positive finite
(MC_X − MC_Y)/(I (SC_Y − SC_X)) for DLI-best versus HNSW. Otherwise dominance or equality.
Disclose hardware mixture, independent rebuilds and serialized maintenance. No clean
algorithmic comparison from original cross-cluster times. Without proxy approval suppress it.

A12.3 translation cites Sommerová Tables 4.8–4.9 and Plhák §5.2 only after checking
hardware, dataset, budget and unit compatibility. Directional comparison only.
Use tools/pg_secondary.py reductions after independent input validation and author freeze.
Commit extraction, admission and output hashes before peer review. Require relative
agreement 1e-9 and identical exclusions and flags. No new inferential decisions.
