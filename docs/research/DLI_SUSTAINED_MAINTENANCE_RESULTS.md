# Sustained temporal DLI maintenance, locked-first repeat

## Verdict

The authorized repeat passed the evidence gate. The unlocked mode did not meet the locked-first pair criterion.
The paired writer service p99 difference (unlocked minus locked) was
**+205.77 ms**. The exploratory 95% paired schedule-block interval was
**[-4,982.54, +4,629.19] ms**. It resamples ten aligned 30-transaction
blocks 10,000 times with seed 20261126. It describes sensitivity to this
workload trace. The preregistered assessment uses the observed p99,
correctness and drain. This run contains a single locked-first pair, so
the interval cannot capture host or run-order variance.

## Provenance

| Item | Evidence |
|---|---|
| PBS job | [26001647](https://my.metacentrum.cz/jobs/26001647.pbs-m1.metacentrum.cz), exit 0, node alfrid1, walltime 00:15:41 |
| Resource record | 8 CPUs, 64 GiB RAM, 80 GiB scratch, 4 h. PBS memory 39617972kb |
| Harness | `6612c8f797ed3c44429f9cac278df51ae0a55c6e` |
| Release binary | `61aaee53adc02d0e6ff3a98b042320e0c72c4a025a1f5b12ceb8b9f5cdc3722e` |
| Corpus | `f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5` |
| Engineering slice | `595b2c589426c6762c3c9bccfbe4fc84d7361421c3988fa6e3ceae45a2fc33a9` |
| Deployment manifest | `f5453a6ab935f311e9c422808c1c242f203c54c90880ff804cf4e934694584a2` |
| Artifact manifest | `5b4b8d5ca9369f14295201be003bfd91bdd99988862d10401eb467fb9a049576` |
| Analysis JSON | `503ae8877c76ba13ad5fa19d52f09075041fc95268634b946ecac08725f02f20`, WSL research-admin campaign `2026-11-26-pg-sustained-maintenance` |

The original job [26000119](https://my.metacentrum.cz/jobs/26000119.pbs-m1.metacentrum.cz)
failed archive validation when its unlocked restart committed a generation
without emitting the required event before the harness stopped it. Its
archive remains separately preserved and excluded from the accepted
contrast. The repeat changes only the harness acknowledgement.

## Validation

Remote and local SHA-256 checks passed. The independent validator
reproduced the in-job validation byte for byte. Each arm completed
24,000 scheduled reads, 300 writer transactions and 10 VACUUMs.
The generation event logs reconcile with the database checkpoints.
Both workers published a committed ready buffer after restart.
Both modes recovered to 425,001 live rows with the expected ID digest,
and the named exhaustive DLI scans matched the sequential exact
top-30 references at quiescence and again after immediate PostgreSQL restart.

## Performance, progress and work

| Metric | Locked | Unlocked |
|---|---:|---:|
| Writer service p50 / p95 / p99 ms | 47.13 / 69.71 / 5,207.72 | 46.07 / 179.80 / 5,413.50 |
| Writer response p50 / p95 / p99 ms | 48.14 / 2,742.44 / 5,207.82 | 49.34 / 3,423.78 / 5,464.19 |
| Read service p50 / p95 / p99 ms | 50.57 / 76.58 / 119.08 | 49.99 / 85.28 / 170.36 |
| Read response p50 / p95 / p99 ms | 38,962.57 / 81,552.65 / 82,720.89 | 35,120.24 / 62,366.43 / 68,377.54 |
| Publications during load | 59 | 25 |
| Largest sampled buffer entries | 6,000 | 56,000 |
| Stale training attempts | 0 | 75 |
| Stale trainer walltime, seconds | 0.00 | 152.52 |
| Total stale attempt walltime, seconds | 0.00 | 169.85 |
| First observed ready to publication p50 / p95 / p99 seconds | 1.24 / 5.53 / 6.34 | 18.95 / 55.49 / 56.88 |
| Publications with observed delay | 5 / 59 | 8 / 25 |
| Post-request drain, seconds | 0.001 | 0.000 |
| Restart ready to observation, seconds | 0.723 | 0.758 |
| Index bytes after load | 1,586,626,560 | 1,595,777,024 |
| WAL bytes during load | 6,184,703,264 | 4,744,338,368 |

Service latency starts when a request actually begins. Response
latency starts at its scheduled arrival and therefore includes
queueing. Publication delay uses the first successful sample that
saw a ready generation and the local observation of the resulting
worker event. The coverage denominator excludes the initial preload
and the separate restart. The reported delay omits time before the
first ready sample, and event delivery can add time. Treat it as a
sampled observation. Stale trainer time counts fitting that could
not be published because the source changed, including attempts
that finished during an overrun of the scheduled read interval.

### Sampled backlog over time

Each entry lists peak rows / ready observations out of successful
samples / unavailable samples. Time is relative to the first
scheduled arrival. Samples that timed out on a lock are unavailable.
Intervals after 300 seconds can contain outstanding requests and
draining. This records how the buffer evolved alongside the p99
result. Fewer publications can reflect larger batches as well as
maintenance lag, so compare sampled backlog, stale work and drain
together.

| Window (seconds) | Locked peak / ready / unavailable | Unlocked peak / ready / unavailable |
|---:|---:|---:|
| 0–30 | 4,994 / 0/134 / 9 | 5,000 / 3/133 / 11 |
| 30–60 | 4,600 / 0/110 / 26 | 4,000 / 0/108 / 27 |
| 60–90 | 6,000 / 2/133 / 9 | 35,000 / 133/133 / 6 |
| 90–120 | 5,000 / 1/103 / 31 | 49,909 / 80/105 / 26 |
| 120–150 | 4,000 / 0/132 / 11 | 5,000 / 1/134 / 9 |
| 150–180 | 5,000 / 1/100 / 33 | 21,000 / 74/112 / 23 |
| 180–210 | 4,353 / 0/119 / 20 | 51,000 / 136/136 / 4 |
| 210–240 | 6,000 / 1/115 / 22 | 52,000 / 107/108 / 24 |
| 240–270 | 5,000 / 1/102 / 31 | 56,000 / 119/119 / 14 |
| 270–300 | 4,000 / 0/136 / 8 | 32,000 / 120/121 / 14 |
| 300–330 | 0 / 0/149 / 0 | 32,000 / 30/132 / 10 |
| 330–360 | 0 / 0/150 / 0 | 0 / 0/150 / 0 |
| 360–390 | 0 / 0/115 / 0 | 0 / 0/49 / 0 |

### Interpretation

The unlocked worker reached its largest sampled buffer of 56,000
entries between 240 and 270 seconds. It still had a ready buffer
in the 300–330 second interval, after the scheduled write arrivals
had ended. Successful samples in the next interval showed zero
buffer entries. The sub-millisecond post-request drain measures the
final check after **all** client requests completed. It does not mean
the buffer emptied immediately after the last scheduled write.

Unlocking did not improve writer service p99 on this node and
trace. Arrival-to-completion writer p99 also rose (5.21 to 5.46 s).
The unlocked worker finished 25 publications versus 59, discarded
75 training attempts and spent 152.52 seconds fitting those stale
models. This difference in completed maintenance matters even with
matching final rows. Both arms served their full read schedule but
accumulated queuing delay. Their read response p99 values were
82.72 and 68.38 seconds, so shorter response time in the unlocked
arm does not imply stable processing at the offered rate.

Keep the unlocked path opt-in. This pair supports investigating
which writes invalidate a fit, how much of that work can be reused,
and which remaining locks cause long writer waits. It supplies no
order-counterbalanced estimate. The evidence covers the authorized locked-first pair.

## Qdrant comparison and thesis contribution

Qdrant's pinned contention fixture used 16-dimensional vectors,
an exhaustive candidate budget, 1,500 deterministic mutations and
one, four or eight readers. It observed zero interval-visibility
violations, exact quiescent and reopen checks, and busy fallback
growth from about 2.0% to 14.9% as concurrent readers increased.
Its publication and fallback counters show a query-side cost of
coordination. This PostgreSQL experiment uses paced CLIP-768
queries, batched writes and VACUUM. It measures a distinct cost:
contending heap or index locks, and discarded router fits when
writes invalidate the source. Both experiments show why the
publication mechanism and its observability matter to a native
index. The timer boundaries and loads differ, so the results
support a mechanism comparison without an engine latency ratio.

[Qdrant source at the pinned revision](https://github.com/nico-occhino/qdrant/blob/2bbb962b244a0119dc60115e8ee732679b0a8521/research/dli/concurrency/CONCURRENT_WORKLOAD_REPORT.md) · [PostgreSQL preregistration](PREREGISTRATION_DLI_SUSTAINED_MAINTENANCE.md)

## 27 November 2026 counterbalanced replication

All four additional same-node pairs passed archive, restart, recovery,
live-ID and exact ordered top-30 checks. The original accepted pair
26001647 is included. The earlier harness failure 26000119 remains
excluded under the frozen rules. Each arm completed 24,000 reads, 300
writer commits and 10 VACUUMs. The release binary and harness remained
the amendment's 61aaee53 and 6612c8f. All four new Windows archive
copies match their MetaCentrum artifacts.

| Pair | PBS job | Node | First | Writer p99 locked / unlocked, s | Unlocked minus locked, ms |
|---:|---:|---|---|---:|---:|
| 1 | 26001647 | alfrid1 | Locked | 5.208 / 5.413 | +205.77 |
| 2 | 26074419 | turin14 | Unlocked | 5.629 / 6.692 | +1,063.31 |
| 3 | 26074463 | galdor14 | Locked | 5.835 / 6.168 | +333.19 |
| 4 | 26074464 | galdor14 | Unlocked | 5.850 / 6.327 | +476.89 |
| 5 | 26074465 | galdor13 | Locked | 5.670 / 6.538 | +868.04 |

All five differences favor locked maintenance. Median +476.89 ms,
two-sided exact sign p = 0.0625, the smallest possible p for five
nonzero pairs. The four new differences are all positive, median
+672.47 ms and p = 0.125. Pairs 3 and 4 overlapped on galdor14 with
separate CPU slots. The paired comparisons remain within their
assigned node and order, but shared I/O or memory contention may
reduce independence across pairs. The sign test has low power and
does not establish a population effect at the 5% threshold.

| Pair | Publications locked / unlocked | Mean sampled backlog locked / unlocked | Peak locked / unlocked | Stale fits unlocked | Discarded trainer wall s |
|---:|---:|---:|---:|---:|---:|
| 1 | 59 / 25 | 1,693 / 14,977 | 6K / 56K | 75 | 152.52 |
| 2 | 59 / 16 | 1,416 / 14,062 | 6K / 56K | 77 | 185.67 |
| 3 | 59 / 16 | 1,387 / 14,190 | 6K / 55K | 74 | 182.70 |
| 4 | 59 / 16 | 1,312 / 15,936 | 6K / 58K | 69 | 182.52 |
| 5 | 59 / 16 | 1,398 / 12,877 | 6K / 57K | 65 | 187.60 |

Locked maintenance discarded zero fits. The median across pairs of
30 s window-median backlog evolved as follows. The analysis archive
preserves every sample window and the unavailable observations.

| Window start, s | Locked | Unlocked |
|---:|---:|---:|
| 0 | 2,000 | 2,000 |
| 60 | 2,000 | 21,000 |
| 120 | 2,000 | 27,000 |
| 180 | 3,000 | 35,000 |
| 240 | 3,000 | 40,000 |
| 270 | 2,000 | 19,000 |

Observed median ready-to-publication delay was 0.71–1.24 s locked
and 18.95–53.77 s unlocked across the five pairs. There were 4–6
observed delays per locked arm (out of 59 publications each) and
6–8 per unlocked arm (out of 16–25). These are observed-subset
summaries with incomplete coverage. Restart and recovery evidence is
separate and all modes ended with 425,001 live rows.

**Verdict for this load.** The unlocked worker gained nothing on
writer p99 and consistently lost publications. It increased backlog,
spent time on stale training, and delayed observed publications under
both execution orders. Qdrant's pinned concurrency report measured
2–14.9% busy fraction in a 16-dimensional exhaustive fixture. It
provides operational context but lacks an equivalent paired writer and
publication treatment. These workloads do not give a cross-engine
latency ratio.

The verified Windows campaign is Research-Results/2026-11-27-pg-maint-replication.
FIVE_PAIR_ANALYSIS.json SHA-256
cb432d132aded46cb0c48b93bcec2f72bb2bfefc3c3b29a5ca481ae1dec5d943.
