# PostgreSQL single-level DLI at 10.12M

MetaCentrum job 25794264 finished on November 21, 2026 with PBS exit 0.
The immutable run used PostgreSQL 18.6, pgvector 0.8.7, the v5 DLI access
method and the accepted Qdrant 768→512→3,162 frozen router. It built one
learned level on the first 10,070,191 SISAP23 vectors, appended the final
50,000 vectors to a reserved buffer list, and finally drained that list
through a regular whole-index REINDEX. All indexed vectors and query
coordinates were stored as halfvec(768) and scored with cosine distance.
The buffered and drained checkpoints each contained 10,120,191 rows.
[Job record](https://my.metacentrum.cz/jobs/25794264.pbs-m1.metacentrum.cz)

## Query results

Each setting used 20 warm-up queries, 40 validation queries, and 80 held-out
queries. The warm-up, validation and test source rows were 20–39,
1000–1039 and 2000–2079 respectively. Each timed query ran server-side
against one quiescent snapshot. Exact SQL generated the returned-ID recall
reference independently of the DLI path. The archive retains every setting,
with model cache on and off separately. The held-out results below show
the cache-on DLI sweep and the exact path.

| Checkpoint | Method | Recall@10 | Recall@30 | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---:|---:|---:|---:|---:|
| Bootstrap | Exact | 1 | 1 | 4,022.61 | 5,879.36 | 6,043.60 |
| Bootstrap | DLI, 16 probes | 0.91750 | 0.91458 | 46.28 | 63.75 | 69.28 |
| Bootstrap | DLI, 64 probes | 0.97500 | 0.97500 | 162.91 | 202.94 | 218.47 |
| Bootstrap | DLI, 256 probes | 0.99000 | 0.99625 | 626.64 | 732.12 | 749.92 |
| Buffered | Exact | 1 | 1 | 4,150.22 | 5,745.38 | 6,145.68 |
| Buffered | DLI, 16 probes | 0.91625 | 0.91542 | 72.51 | 91.49 | 99.12 |
| Buffered | DLI, 64 probes | 0.97500 | 0.97458 | 191.16 | 225.44 | 236.57 |
| Buffered | DLI, 256 probes | 0.99125 | 0.99625 | 631.24 | 732.04 | 764.13 |
| Drained | Exact | 1 | 1 | 5,453.16 | 5,588.44 | 5,655.94 |
| Drained | DLI, 16 probes | 0.91750 | 0.91542 | 51.64 | 71.28 | 80.96 |
| Drained | DLI, 64 probes | 0.98000 | 0.97458 | 187.80 | 227.03 | 257.22 |
| Drained | DLI, 256 probes | 0.99125 | 0.99625 | 670.67 | 785.27 | 793.94 |

At 16 cached probes the median paired buffered/drained latency ratio was
1.399, with the same mean Recall@30 at both checkpoints. The representative
plan accessed 21,900 shared hits and 1,015 reads while buffered, versus
11,509 hits and 1,457 reads after drain. This is consistent with additional
candidate work for the narrow buffered route. Effects at 64 and 256 probes
were mixed. Exact search also shifted from a 4.15 s median to 5.45 s on
identical live rows and identical ordered results, so a phase comparison
cannot isolate the buffer from cache, I/O, checkpoint and host effects.

Cache modes returned identical ordered IDs for every measured query and
setting. At 16 probes the buffered p50 was 89.86 ms with caching off and
72.51 ms with caching on. At 256 probes it was 625.95 ms off and 631.24 ms
on. The test queries follow one fixed order, and results come from one job
on one node. The run does not estimate between-run variance or a general
cache speedup.

## Plans and validation

The archive contains 2,520 timed observations and 24
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) checks. The exact path was
Result → Limit → Sort → Seq Scan. Every DLI point used
Result → Limit → Index Scan on full_dli_idx with session-local planner
settings selecting the intended path. The exhaustive audit ran the
first validation query separately at each checkpoint. It visited all
3,162 learned buckets and scored, in order, 10,070,191, 10,120,191 and
10,120,191 candidates. The respective buffer counts were 0, 50,000 and
0, with zero fallbacks in all three traces. The all-bucket plan spilled
about 29,700 temporary blocks in each direction, so it serves as a
correctness audit.

The job validator checks each ordered top-30 cosine score vector against
exhaustive Float64 arithmetic over the same stored halfvec values, with a
2e-6 tolerance. It also rejects missing observations, duplicate or out-of-range
IDs, unexpected plans, changed cache-mode IDs and incomplete build/append/drain
events. Returned recall is computed separately against PostgreSQL exact IDs.

The completed archive passed SHA-256 checks on MetaCentrum and locally.
The pinned raw corpus, query file, router and prepared COPY hashes were
reproduced from the canonical local HDF5 datasets and saved router. The
deployed driver then validated the complete archived observations locally.
The only changed report field was the Float64 maximum rank-score delta,
which was zero on the node and 9.99e-16 locally. All query and plan checks
passed on both machines. The local validator took 4m 50s with four BLAS
threads.

A cross-check against static job 25751324 found identical ordered results
for all 840 shared observations after the drain. The comparison uses 120
queries across exact search and six identical probe/cache settings. The
static experiment ran on farin1 with separate heaps and resource settings.
Its IVFFlat and HNSW measurements provide context, with no controlled
cross-node latency ratio.
[Verified static 10M study](../../../native/lmi/experiments/SISAP10M_METACENTRUM.md)

To reproduce the independent archive check, export the local HDF5 emb
datasets as little-endian Float16 corpus rows and little-endian Float32
query rows 20–9999. Stage the pinned router, state, driver and companion
Python modules from the submission's DEPLOYMENT.SHA256. From that isolated
directory, run the original prepare action, verify that inputs.json and
the four prepared hashes match the archive, copy the five observation and
plan inputs, and run the validate action:

    python full10m.py prepare "$work"
    python full10m.py validate "$work"

Validation reads observations.jsonl, plans.jsonl, events.jsonl, audits.jsonl
and postgres.log in addition to the reconstructed inputs. Keep the new
validation.json separate from the archived one.

## Maintenance, WAL and resources

| Operation | Statement wall time | WAL LSN delta (GiB) | Resulting index (GiB) |
|---|---:|---:|---:|
| Initial build | 04:36:03.5 | 29.68 | 15.39 |
| Append 50,000 | 8.18 s | 0.23 | 15.46 |
| Whole-index drain | 04:37:27.6 | 14.97 | 15.46 |

The append statement handled about 6,112 rows/s and grew the index by
81,911,808 bytes. The drain shrank the final index by 303,104 bytes.
The two builds accounted for about 89% of the 10:19:53 PBS walltime.
These are server statement timings. WAL figures are insert-LSN deltas.
The run did not measure commit latency, lock wait for blocked clients or
online maintenance throughput.

The job requested 8 CPUs, 128 GiB RAM and 200 GiB node-local SSD on turin9
(AMD EPYC 7543 and XFS SSD). It configured PostgreSQL builds and ordered
queries to run serially, with 12 GB shared buffers, 32 GB
maintenance_work_mem, and 512 MB work_mem. Total CPU time of 10:54:30
averages about 1.06 cores across the allocation. PBS reported memory and
virtual memory at 128 GiB. The SQL backend's largest recorded high-water
RSS was about 27.36 GiB. These are different measurements and the archive
has no breakdown of the remaining job memory or page-cache contribution.
The run exited successfully and provides no measured memory headroom.
The final database snapshot occupied about 47.01 GiB and the listed work
files plus database occupied about 76.14 GiB. Neither value is peak scratch
occupancy during REINDEX.

## Decision for the separate temporal run

This establishes the single-level append and rebuild costs, with a
validated query baseline at full scale. The multilevel campaign still
requires actual occupied-level maintenance, the local temporal 300K
correctness and cost run, and a measured resource pilot. The 128 GiB job
record is a ceiling observation for planning, and the single rebuild
cannot predict memory or WAL from a stream of selective publications.

The [verified manifest](../../../native/dli/experiments/verified_dli_full10m.json)
pins the job, original revision, runtime, inputs, archive checksums, plans,
probe grid, event timings, and validation. Full raw output is retained
locally under the ignored results directory and in the immutable cluster
archive.
