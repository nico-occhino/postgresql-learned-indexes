# PostgreSQL CLI replication readiness

## Implemented and verified locally

The [primary driver](../../native/cli/experiments/run_primary.py)
replays the sealed plan into a private PostgreSQL instance, uses the
frozen trainer settings and the shared capacity field, records a native
census after each build or maintenance, and saves exact sequential SQL
gold, named CLI plans and the actual native score counters for every
query and budget. Source overlap and strict overlap are saved next to
G1 recall. Latency in these receipts is diagnostic traced wall time.
Untraced server latency is outside the current work-comparison release.

The [independent validator](../../native/cli/experiments/validate_primary.py)
replays the mutation ledger itself. It checks every expected record,
native versus sequential plans, score counters, ordered IDs and
strict/source/G1 recall. It independently recomputes the first ordered
query of each batch/panel in Float64, checks the stored-byte sample at
both endpoints, and requires exhaustive G1 ≥ 0.999. The paired analysis
requires matching validated artifacts, recomputes first crossings over
10,000 paired, batch-stratified draws, and reports non-attainment and
invalid draws.

The two-arm synthetic PostgreSQL 18.6 rehearsal used 168 vectors,
three snapshots per arm, four queries and four settings. It verified
96 search rows, six independent Float64 audits, and 576 read-back
rows in total. The validator rejected an impossible score counter in
each arm and the paired analysis completed all 10,000 draws. Three
offline analysis tests cover first crossing, the fixed-work bracket and
invalid draws. The first rehearsal exposed inconsistent identifier
quoting in the shared COPY/census calls. Both calls now use the same
typed SQL identifier and the fresh-cluster rehearsal passed.

```sh
CLI_REPLICATION_TEST_PYTHON="$PINNED_PYTHON" \
  bash native/lmi/tests/run_wsl.sh --learned --corruption
python -m unittest discover -s tests
```

The staged PBS wrapper invokes the reviewed driver and validator
from the archived source revision. The release bundle must supply:

- `job.json`, `selection.json`, `frozen_protocol.sha256` and
  `plan/plan.json` with its hashed mutation, query-ID, query and source
  gold payloads, plus the exact corpus prefix as `corpus.f16le`.
- `runtime.tar.gz` with relocatable `postgres/` and `python/`
  trees. The PostgreSQL tree follows the PostgreSQL 18 package layout
  and contains the pinned extension artifacts. The Python tree
  includes the pinned CPU trainer and Psycopg.
- `release.json` with pushed source revision, native binary and
  extension checksums, and the checksum of `gates.json`.
  The gate receipt binds the same source/binary to G1, G2, the G3 twin,
  G4, G5, G6 and the two-trigger DEDRIFT fixture. The in-job G1
  checks run again. A platform-equivalent release receipt and the
  actual MetaCentrum runtime packaging remain to be verified.

## Target-node calibration

The [calibration report](CLI_PG_W3_CALIBRATION.md) records job
`26087302.pbs-m1.metacentrum.cz` on `alfrid3`. It exited 0
after 16 min 06 s. The archive SHA-256 manifest and independent
receipt check verified 576 validation queries and 10,944 settings.
PBS reported 8,090,676 KiB of job memory (7.72 GiB). Trainer-process
peak RSS was 3,796,096 KiB (3.62 GiB).

| Phase | Aggregate scored vectors/s | Slowest measured batch vectors/s | Slow-host planning rate |
|---|---:|---:|---:|
| Exact SQL | 1,198,052 | 1,068,434 | 534,217 |
| Native exhaustive CLI | 512,417 | 389,807 | 194,903 |
| Native CLI budget grid | 579,384 | 416,562 | 208,281 |

| Batch | Live rows | Ingest seconds | Build or maintenance seconds, including trainer | Trainer seconds |
|---|---:|---:|---:|---:|
| 0 | 46,117 | 0.65 | 9.85 | 3.91 |
| 1 | 92,234 | 21.58 | 16.90 | 4.55 |
| 2 | 138,352 | 24.20 | 24.02 | 6.58 |

## Projection for slower eligible hosts

Qdrant final-benchmark preregistration amendment A7, verified at
`6c1aa1ca43cc0bee65c45e3ca59e81159d38a081`, SHA-256
`4b294e6264287f01d87525b07f80bdcc02442f131c4263c3605c19d2644b39e0`,
records four authorized walltime extensions and attributes the
pressure to host speed and large live sets. Its original and revised
requests are distinct from measured slowdown ratios. For planning,
use the upper end, **2.0×**, of the author's reported 1.8–2×
slowdown as a conservative combined host and large-live-set
scenario. No slow PostgreSQL node or full-size PostgreSQL snapshot
has been measured. This is an admission scenario, not a verified
upper bound.

Use half the slowest calibration-batch rate for each scoring phase
and double the maximum measured ingest-plus-maintenance seconds per
live row. The grid also retains the observed overshoot multiplier
of 1.003838. Then apply **1.5×** to the modeled slow-host duration
and round up to full request hours. Use the real batch sizes and
panel counts from the six verified plan ledgers. CLI-I and C-CLI
are timing transfers from CLI, with no assumed centroid speedup
and no measured W2 delete rate.

| Workload | Seed | CLI projected → requested | CLI-I proxy | C-CLI proxy |
|---|---:|---:|---:|---:|
| W1 | Both | 55.75 → 84 h | 55.75 → 84 h | 55.75 → 84 h |
| W2 | Both | 24.72 → 38 h | 24.72 → 38 h | 24.72 → 38 h |
| W3 | 20261201 | 143.22 → 215 h | 143.22 → 215 h | 143.22 → 215 h |
| W3 | 20261205 | 140.24 → 211 h | 140.24 → 211 h | 140.24 → 211 h |

The [machine-readable projection](CLI_PG_SLOW_HOST_PROJECTION.json)
pins the ledger and calibration hashes and lists every window.
The previous calibration-node proposal of 54 jobs is superseded
for scheduling. All three whole-workload requests exceed 24 h,
and W3 remains binding.

## Proposed submission plan and deadline

Use one job per seed, arm and batch window. Extend each window
through the latest successive batch that fits the 24-hour request
limit. Charge each job for all mutations and maintenance from
batch 0 through its endpoint, and for queries only in its
assigned window. The windows below apply to each of CLI, CLI-I
and C-CLI independently.

| Workload | Seed | Inclusive batch windows | Walltime requests in window order |
|---|---:|---|---|
| W1 | Both | 0–7, 8–12, 13–16, 17–19, 20 | 23, 22, 21, 19, 10 h |
| W2 | Both | 0–12, 13–20 | 23, 15 h |
| W3 | 20261201 | 0–3, 4–5, 6–7, 8–9, then each batch 10–19 separately | 22, 18, 21, 23, 13, 13, 14, 15, 15, 16, 17, 17, 18, 19 h |
| W3 | 20261205 | 0–3, 4–5, 6–7, 8–9, 10–11, then each batch 12–19 separately | 22, 18, 20, 22, 24, 14, 14, 15, 16, 16, 17, 18, 18 h |

| Workload | Jobs, all arms and seeds | Requested node-hours | Requested CPU-hours at 8 CPUs/job |
|---|---:|---:|---:|
| W1 | 30 | 570 | 4,560 |
| W2 | 12 | 228 | 1,824 |
| W3 | 81 | 1,425 | 11,400 |
| **Total** | **123** | **2,223** | **17,784** |

At eight continuously available PostgreSQL slots the total
requests imply a hard scheduling lower bound of about 278 hours.
A longest-request-first simulation completes in **283 hours
(11 days 19 hours)** with all jobs eligible immediately. This
counts reserved walltime. Queue delays, staging, retries, merge
validation and overlap with other PostgreSQL jobs are outside
that simulation. At six continuously available slots the
arithmetic minimum alone is 370.5 hours.

To leave 19 December for final archive checks before the
**20 December 2026 results freeze**, plan to finish execution
by the start of 19 December (Europe/Rome). The eight-slot model
puts the latest start at about **7 December, 05:00** with zero
queue or validation delay. Target release by **5 December** to
leave about two days for those delays under the model. Neither
eight slots nor that start date is guaranteed. If queue or replay
evidence invalidates the schedule, report it before relying on
an extension. No registered batch or arm can be omitted under
this draft.

## Current blockers

**Draft, not ready for freeze.** All three arms now use
`b_max = 500`; the separate C-CLI choice is pinned in the
[preregistration](CLI_PG_REPLICATION_PREREGISTRATION.md). The
corrected calibration passed and the earlier failed attempt is
retained in the archive. The proposed 123-job partition needs
the author's approval. The current runner still scores the
whole plan and has no batch-window interface. Implement and
validate window scoping, full-prefix replay, cross-window
completeness and exact release staging before declaring
readiness. A release-equivalent checksum-bound runtime/gate
receipt is still required. The author freezes the verified
protocol and authorizes submission in one step. No replication
test panels were opened and no replication jobs were submitted.
