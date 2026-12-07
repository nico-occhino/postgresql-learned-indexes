# PostgreSQL CLI replication readiness

**FROZEN, 29 November 2026.** The author approved Option A. The
local W1 replay gate passed and PBS accepted the first wave. See
[launch and stage evidence](CLI_PG_REPLICATION_LAUNCH.md).

## Implemented and verified locally

The [primary driver](../../../native/cli/experiments/run_primary.py)
replays the sealed plan into a private PostgreSQL instance, uses the
frozen trainer settings and the shared capacity field, records a native
census after each build or maintenance, and saves exact sequential SQL
gold, named CLI plans and the actual native score counters for every
query and budget. Source overlap and strict overlap are saved next to
G1 recall. Latency in these receipts is diagnostic traced wall time.
Untraced server latency is outside the current work-comparison release.

The [independent validator](../../../native/cli/experiments/validate_primary.py)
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
panel counts from the three verified seed-20261201 plan ledgers. CLI-I and C-CLI
are timing transfers from CLI, with no assumed centroid speedup
and no measured W2 delete rate.

## Replication options for the 12 December target

The 29 November redesign supersedes the 123-job plan. Both
options use seed 20261201 and every registered snapshot of each
workload. Keep exact PostgreSQL stored-halfvec sequential SQL
gold for every query and retain the planner's original source gold
for a separate comparison. Qdrant's stored gold uses a different
storage normalization. It cannot replace the PostgreSQL SQL oracle.

Use 32 evenly spread queries per snapshot and panel for the
exhaustive CLI control. Every other query retains every finite
budget in its registered subset. The subsets are computed from
both archived b_max 500 validation curves (MLP and centroid),
using the first brackets for W@0.90 and R@30 at 50K, with one
guard point on each available side. They contain 4–12 finite
settings rather than 17 in A, and 5–11 in B. The machine-readable
[option manifest](../CLI_PG_REPLICATION_OPTIONS.json) pins all six
pilot row checksums, all three source ledgers, and every range
and budget. The [generator](../../../native/cli/experiments/design_windows.py)
verifies the hashes before projecting. It charges each prefix
again, gives no speed credit to centroid routing, and retains the
cost of all exact SQL gold.

| Option | Included W3 panels | Jobs | Requested node-hours | Requested CPU-hours at 8 CPUs/job | Eight-slot makespan |
|---|---|---:|---:|---:|---:|
| **A (recommended)** | MQ, IDS, OOD | 17 | 309 | 2,472 | 45 h |
| **B** | MQ | 11 | 192 | 1,536 | 25 h |

Both omit seed 20261205, CLI-I on W1, the finite budgets outside
the registered subsets, and 968 of 1,000 exhaustive CLI control
queries per retained snapshot/panel. B additionally drops W3 IDS
and OOD for all arms. Neither option drops test queries from its
retained finite sweeps or omits any batch. The audit cut alone
removes 113.09 billion score calls in A and 56.67 billion in B.
At the slowed native-exhaustive rate with the 1.5× margin this
removes 241.8 and 121.2 modeled hours, respectively, before
repartitioning and rounding. These are saved control costs,
independent of the unchanged exact SQL pass. Less exhaustive
coverage reduces sensitivity to rare execution defects. Narrow
grids can also miss a PostgreSQL crossing or produce wider
interpolation brackets. Report non-attainment and first-point
bounds explicitly and keep the exhaustive point out of interpolation.

| Workload and arms | A windows and request per arm | B windows and request per arm |
|---|---|---|
| W1, CLI and C-CLI | 0–20 (24 h) | 0–20 (24 h) |
| W2, CLI, CLI-I and C-CLI | 0–20 (11 h) | 0–20 (11 h) |
| W3, CLI, CLI-I and C-CLI | 0–8 (23 h), 9–13 (22 h), 14–18 (23 h), 19 (8 h) | 0–13 (23 h), 14–19 (14 h) |

The simulation assigns the longest requests first to the
earliest free of eight slots. It uses rounded requests under the
2× slowdown and additional 1.5× margin. With a 12 December
00:00 CET completion target, the latest zero-delay starts are
10 December 03:00 for A and 10 December 23:00 for B. A start on
5 December leaves about five days beyond A's modeled execution
for queueing and acceptance. Existing jobs reduce available
slots, and neither queue times nor full-scale rates were measured.
Choose A to preserve panel-level replication of the Shift
finding when capacity allows. Choose B before freeze if the
time or slot budget favors MQ only.

## Readiness and launch gates

The proposed partition uses a maximum 24 h request per job and
requires full-prefix replay. All three arms use b_max = 500.
Option A is selected for the draft. The author freezes the
protocol and authorizes submission. Final admission requires the exact
hook-free runtime and gate receipt, checksum-verified input
staging and available resources. No replication data or jobs
are part of the local verification.

## Local window-runner gate

The gate uses the archived W1 validation plan for seed 20261202,
SHA-256 `985cd223cd12bc2445d03dcc8c19fcb7ece6d53efcec0f3c483d318f50674afb`.
The fixture keeps the first three batches (100,000, 145,000 and
190,000 live rows), the actual CLIP-768 halfvec corpus prefix,
and two archived validation queries. It uses b_max 500 and one
exhaustive CLI query per snapshot to exercise the sampling path.
It opens no primary test panel.

For each arm, stage the unwindowed 0–2 control and the 0–0 and
1–2 windows from the same advertised commit. The fixture
decodes the selected generation and model bytes, including CLC1
for C-CLI, and the ordered directory and posting-chain SHA-256
values. It compares the entire serialization at each window's
first batch with the unwindowed state. The independent validator
requires only the assigned query rows and accepts the complete
prefix receipt. The archive reader also rejects missing and
duplicate coverage. The PostgreSQL probe is fixture-only.

```sh
CLI_CENTROID_NATIVE=1 CLI_REPLICATION_TEST_PYTHON="$PINNED_PYTHON" \
  bash native/lmi/tests/run_wsl.sh --cli-storage
"$PINNED_PYTHON" -m native.cli.tests.window_fixture prepare \
  --plan "$W1_VALIDATION_PLAN" --corpus "$PINNED_CORPUS" --output "$FIXTURE"
bash native/cli/experiments/stage_replication.sh \
  "$REVISION" origin "$BRANCH" "$JOB_INPUTS" "$JOB_STAGE"
bash "$JOB_STAGE/run_replication.pbs" --check-stage "$JOB_STAGE"
# Run from the source extracted from the verified stage.
"$PINNED_PYTHON" -m native.cli.tests.window_fixture run \
  --socket "$FIXTURE_SOCKET" --inputs "$JOB_STAGE/inputs" --output "$JOB_OUTPUT"
"$PINNED_PYTHON" -m native.cli.tests.window_fixture compare \
  --stages "$FIXTURE/stages" --outputs "$FIXTURE/output"
```

**Passed on PostgreSQL 18.6.** All nine staged fixture runs used
`6a066113b179bc1ba77d358e3984e2899122856f`. For each arm, the
two start-state serializations matched byte for byte. The windows
produced nine settings per arm, matching the unwindowed control's
ordered query IDs, returned neighbors, distances and counters.
The assembler rejected both missing and duplicate coverage for
every arm. Nine archive manifests and the copied aggregate
manifest verified independently. The offline suite passed all
66 tests. The staged launcher also refused a draft and wrote a
verified failure archive before invoking the primary driver.

A separate local C-CLI 1–2 run from the same stage passed the
independent validator with a hook-free build and reproduced all
six window settings. The oracle used `Seq Scan` and `Sort`.
ANN used the named `cli_primary_idx` scan with an incremental
sort. The local hook-free `vector.so` SHA-256 is
`2bcb125467b78214d69ec831daaaf7b76fef27122fa5c9d60cf3a55c8ed974d5`.
Its validation receipt SHA-256 is
`139c371f97ab64da0255919162da513480632511bdcd52ee547efdb95142753d`.
The final approved cluster runtime and its binary-bound gate
receipt still need to be packaged and admitted.

| Local evidence | SHA-256 |
|---|---|
| Derived W1 fixture plan | `dc2665938ce87050da91de3feca10dd3eb0c53979eb37af79ede212e1b7f53b7` |
| Derived W1 fixture corpus | `e920e3464635221bf075e1d498c0159146db8c7b179602a6f0787dc75ffa3222` |
| [Window fixture receipt](../CLI_PG_WINDOW_FIXTURE_EVIDENCE.json) | `ceceb1c0cd6d64a47075cfdadf3a0ac0db9a7fb114986b7eaea03c765d21f737` |
| Aggregate archive `SHA256SUMS` | `051551c78e698e8049dba17a064549f7baf046f8fc2adb8720cd33f25c2afb2d` |

Full fixture artifacts remain outside Git in
`Research-Results/2026-11-29-pg-cli-windows`.

## Interpretation of the seed labels

The shared W1 plan is identical under the two labels, so the Qdrant
20261205 result is a re-run on the same plan (run-to-run stability).
Option A evaluates a single PostgreSQL seed. W2 and W3 have
distinct peer streams. [Verified plan audit](CLI_PG_CROSS_ENGINE_ADDENDUM.md)
