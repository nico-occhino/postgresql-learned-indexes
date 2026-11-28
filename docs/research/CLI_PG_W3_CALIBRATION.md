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
The corrected launcher has not run on MetaCentrum.

## Walltime rule and outstanding decisions

The [projection module](../../native/cli/experiments/project_calibration.py)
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

| Workload | Previous minimum scores per arm and seed | CLI | CLI-I | C-CLI |
|---|---:|---|---|---|
| W1 | 45,964,500,000 | Pending valid rates | Pending valid rates | Pending valid rates and capacity |
| W2 | 19,246,500,000 | Pending valid rates | Pending valid rates | Pending valid rates and capacity |
| W3 | 121,039,050,000 | Pending valid rates | Pending valid rates | Pending valid rates and capacity |

The arithmetic score floors use the archived selection-seed ledger
sizes. They exclude bucket overshoot, training, planning, validation
and I/O. They are workload sizes, not projected hours. W3 is the
largest workload even without these terms. A new calibration requires
specific author authorization. The C-CLI capacity still needs the
published peer selection. The replication draft awaits both and has
not been marked ready for freeze.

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
