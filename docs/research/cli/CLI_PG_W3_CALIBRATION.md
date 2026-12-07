# PostgreSQL CLI W3 platform calibration

## Job and observed outcome

The author authorized one bounded calibration on 28 November 2026.
PBS accepted `26087214.pbs-m1.metacentrum.cz` on `q_2h`
with two hours, 8 CPUs, 64 GiB memory and 60 GiB node-local scratch.
An earlier explicit queue request received “Access to queue is
denied” with no job ID. Default routing created the only job.
The selected node was `turin11`. No replication job was submitted.

| Artifact | Pin |
|---|---|
| Pushed PostgreSQL source | `8db94f3b72dd93066a8104a61960a0025e19458d` |
| Release `vector.so` SHA-256 | `2951314d0348ab61c9a16d551a108c09e6af5dbb014f0eb41c3c5aa461027e89` |
| W3 seed-20261202 plan SHA-256 | `9f56abe212fd0bcdbb146b4c016014f133af8abd020402f3c4230e491e3b2f18` |
| 1M corpus prefix SHA-256 | `6e1c72378fee6a1018b7c131d9f171e51dd6e167d81e25d62116fb5a229b1df2` |

The immutable stage contained only the first three batches' mutations
and the `mq_val`, `ids_val` and `ood_val` queries. PBS recorded
exit 127, walltime 54 seconds and memory 5,350,244 KiB. The checksum
gates, offline dependency install, PostgreSQL 18.6 startup and all
11 G1 tests passed. The next command, `/usr/bin/time`, was absent
from the minimal container. This prevented the Python driver
from starting. There are no scoring, maintenance or trainer
measurements. PBS memory accounts for the startup and failure only.

The failure archive was copied and its six checksum entries verified
under `Research-Results/2026-11-28-pg-cli-w3-calibration`.
The original stage and archive are unchanged. The PostgreSQL
zoneinfo bootstrap messages were nonfatal and preceded successful
server startup.

## Corrected launcher

The launcher now uses Bash's built-in `time`, with phase timings
and trainer RSS reported by the Python driver. The exit trap
uses an absolute container path so changing into the source
directory cannot bypass PostgreSQL shutdown. The job requires
its checksummed calibration summary before writing `COMPLETE`.
The Bash syntax check and a timing test with an empty executable
search path passed. Two offline projection tests validate rejection
of incomplete receipts and application of the 1.5× margin.
The results of the authorized corrected run are recorded below.

## Walltime projection rule

The [projection module](../../../native/cli/experiments/project_calibration.py)
first validates all 10,944 timing configuration records. It uses the
slowest of the three batch rates for each of sequential exact gold,
native exhaustive control and native grid scans. The grid score
floor is scaled by the largest observed aggregate overshoot ratio.
Ingest plus maintenance is projected from the largest observed
wall seconds per live point. The request is the ceiling, in hours,
of 1.5× estimated walltime. CLI-I and C-CLI use the CLI rate as an
explicit transfer proxy, with no assumed gain from removing MLP
training in C-CLI. Actual late-batch skew and differences among
arms remain limits of this projection.

## Corrected run and exact ledger scope

After separate author authorization, PBS accepted
`26087302.pbs-m1.metacentrum.cz` in `q_2h` with a two-hour limit.
The immutable stage uses pushed commit
`6348df7d6e18f7953102887ee86d04d825464514` and release
`vector.so` SHA-256
`0d24e1d52c9e9ed417550896f9c111395665d5d7ac2acf4ceb8693887fdb7cd4`.
The runtime, validation-only query files, plan and corpus pins
match the initial authorization. The initial stage and failure
archive were preserved.

For projection, both seeds' plan ledger checksums were verified
without opening the test queries. These are lower bounds per
arm including the exact SQL gold, the native exhaustive control,
and the grid's minimum possible work.

| Workload | Seed 20261201 | Seed 20261205 |
|---|---:|---:|
| W1 | 45,964,500,000 | 45,964,500,000 |
| W2 | 19,246,500,000 | 19,246,500,000 |
| W3 | 121,238,601,000 | 118,392,612,000 |

| Workload | Seed 20261201 ledger SHA-256 | Seed 20261205 ledger SHA-256 |
|---|---|---|
| W1 | `b152106545873b531529d951847a6a6b85cda5afa8148c2f8e2fdfbe0a5d34a6` | `4f1c44e1e53ab362e3c164500ca9c56b87cf71d135879f22b6ab0acd963542bb` |
| W2 | `1bacc292df252e583fb82a4290364c613b4cab4e64f9fa3a1661c939ca1d8be6` | `8d066b725d16cc7510bab1d650433015bf6028715abf342eeed1a8f10b3ea9c3` |
| W3 | `bb357d0cf5e78517591aa292db08cba2d4368a6fd68840a70626b0d5730b9621` | `aef348e19c436907df08b1b6fac7ab2d3825ee558691b93f3e581665ffe23350` |

The exact staged binary passed the local three-arm driver fixture
with 144 search records, nine Float64 audits and deliberate
corrupt-work rejection. All 66 offline tests passed. Local
fixture evidence does not substitute for the target-platform
calibration.

## Corrected calibration results

Job `26087302.pbs-m1.metacentrum.cz` finished on `alfrid3` with
exit 0 after **16 min 06 s**. PBS reported 8,090,676 KiB of memory
and 16 min 07 s of CPU time. The archive is under
`Research-Results/2026-11-28-pg-cli-w3-calibration`. The eight
remote and local raw checksums, the terminal marker, and a local
recomputation of the in-job summary agreed. The gate verified
576 validation queries and 10,944 query configurations, including
exact SQL and native exhaustive equality.

| Scoring phase | Aggregate vectors/s | Slowest batch vectors/s |
|---|---:|---:|
| Sequential SQL exact | 1,198,052 | 1,068,434 |
| Native exhaustive CLI control | 512,417 | 389,807 |
| Native CLI budget grid | 579,384 | 416,562 |

| Batch | Live rows | Ingest seconds | Build or maintenance seconds, including trainer | Trainer seconds |
|---|---:|---:|---:|---:|
| 0 | 46,117 | 0.65 | 9.85 | 3.91 |
| 1 | 92,234 | 21.58 | 16.90 | 4.55 |
| 2 | 138,352 | 24.20 | 24.02 | 6.58 |

Peak trainer-process RSS was 3,796,096 KiB. This is separate from
the PBS job memory report. The largest aggregate grid overshoot
multiplier was 1.003838.

The [machine-readable evidence](../CLI_PG_W3_WALLTIME_EVIDENCE.json)
records runtime, rates, both ledger seeds, and all 18 estimates.
The raw receipt SHA-256 is
`f073630dc0cdd623ecf17d167d5bed42e851de2623ebc5a32b2531162c9ab46e`.
The node summary SHA-256 is
`7cfaa02fcc224fa21465d46f9c82047508a0aad09bf92324e2089bc2ee3abf64`.

### Full-workload projection

Each cell shows estimated walltime → requested hours, with the
requested hours rounded up after applying the 1.5× margin.
CLI-I and C-CLI are explicit transfers of the CLI timing, with
no assumed centroid speedup. C-CLI's projected work assumes the
same observed overshoot and remains provisional pending its
capacity selection. The calibration did not time a full-size
snapshot, an independent verifier on the full grid, or a W2
delete run. These are workload projections, not validated
upper bounds.

| Workload | Seed | CLI | CLI-I proxy | C-CLI proxy |
|---|---:|---:|---:|---:|
| W1 | 20261201 | 27.88 → 42 h | 27.88 → 42 h | 27.88 → 42 h |
| W1 | 20261205 | 27.88 → 42 h | 27.88 → 42 h | 27.88 → 42 h |
| W2 | 20261201 | 12.36 → 19 h | 12.36 → 19 h | 12.36 → 19 h |
| W2 | 20261205 | 12.36 → 19 h | 12.36 → 19 h | 12.36 → 19 h |
| W3 | 20261201 | 71.61 → 108 h | 71.61 → 108 h | 71.61 → 108 h |
| W3 | 20261205 | 70.12 → 106 h | 70.12 → 106 h | 70.12 → 106 h |

### Proposal for a 24-hour queue limit

One full job per arm and seed is a **no-go for W1 and W3**.
The following unapproved windows keep all registered snapshots.
Each job would replay every mutation through its final batch,
including maintenance, and score queries only in its assigned
window. The projection charges each window for that replay.
A window runner and cross-window manifests would need independent
validation before any release.

| Workload | Proposed batch windows | Requested hours, 20261201 | Requested hours, 20261205 |
|---|---|---|---|
| W1 | 0–13, 14–20 | 24, 19 | 24, 19 |
| W2 | 0–20 | 19 | 19 |
| W3 | 0–5, 6–9, 10–12, 13–15, 16–18, 19 | 20, 22, 19, 21, 23, 10 | 20, 21, 18, 21, 23, 9 |

That is 54 proposed jobs across the three arms and two seeds.
The machine-readable proposal is in the verified local calibration
archive as `draft-windows.json`, SHA-256
`8c4f8704fd32550314780574203c170e596b135b3f1a2e4d55cde1438734cf7a`.
The proposal changes job partitioning while preserving the estimand.
The author must approve the job partition before protocol freeze.
No replication job was submitted.

## Identity of the projected W1 plans

The differently labelled W1 ledgers have different ledger digests.
Their mutations, all live-set hashes, and ordered query panels
match byte for byte. W1 under seed 20261205 is a re-run on the same
plan (run-to-run stability). Option A runs PostgreSQL at seed
20261201 only. [Verified plan audit](CLI_PG_CROSS_ENGINE_ADDENDUM.md)
