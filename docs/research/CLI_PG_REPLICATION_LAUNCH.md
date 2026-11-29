# PostgreSQL CLI Option A launch

**29 November 2026.** PBS accepted the eight first windows. The
nine later W3 windows are staged and await available PostgreSQL
slots and acceptance of the initial W3 window for the corresponding
arm. The job evidence gates remain in force.

## Frozen protocol and stage admission

The author approval was recorded at 18:00:29 CET. The [protocol](CLI_PG_REPLICATION_PREREGISTRATION.md)
freeze commit is `c3f75c60445bd36e00d5494b10afc507948b450a`,
and the protocol SHA-256 is
`845941293c00cd54faacdb925dc2b586cb477dd907f238d2434d7fb26f9fae9d`.
The pushed staging revision `6510d07cc1ca051ae3c99913f4054a41a1550a32` uses the
same algorithm, plan, gold, budgets, windows and analysis. It
aligns the primary launcher with the Ubuntu 26.04 container
and offline wheels already exercised by calibration job
`26087302.pbs-m1.metacentrum.cz`.

The release uses the calibrated hook-free `vector.so`, SHA-256
`0d24e1d52c9e9ed417550896f9c111395665d5d7ac2acf4ceb8693887fdb7cd4`.
Native engine and extension source files match the calibration
revision. All 66 offline tests passed. The current fixture build
passed CLI membership, crash recovery with the never-crashed
twin, torn-state rejection, concurrent prepared search and
insert, and the three-arm driver/validator fixture. G5 reuses
the checksum-verified reference receipt on unchanged trainer
and policy code. The exact release binary passed both native
DEDRIFT paths and nine W1/W3/delete batch checks with three
post-restart checks. The stage verifier independently rehashed
354 distinct immutable files and verified complete SHA-256
coverage of all 17 window stages.

| Receipt | SHA-256 |
|---|---|
| Release metadata | `2927c9507d365334d4d535a94130f32c17af24a389bc456a0783bfb167bce8c3` |
| Binary-bound gate receipt | `04a7d2eb31290ee5a5f84912063cbc75b6cd1cd24d287195d932b33de131f6c3` |
| Stage job ledger | `079ffb58dc0becf13a1c9170f30a9433164b07617665aeda8e77892da48e1b73` |
| Local launch archive manifest | `9c90f72363d7635efac9156fff063a9526244b1bbce09528f7bcdca69e3d400f` |

## PBS first wave

Each job requests one node, 8 CPUs, 96 GiB of RAM and 60 GiB of
node-local SSD scratch. The eight jobs reserve 150 node-hours
and 1,200 CPU-hours. The remaining nine reserve 159 node-hours.
The six Qdrant final-benchmark jobs were excluded from the
PostgreSQL slot count and left to their existing scheduler runs.

| Workload, arm and batch window | PBS job | Requested walltime | State at release |
|---|---|---:|---|
| `w1-cli-00-20` | `26131252.pbs-m1.metacentrum.cz` | 24 h | Queued |
| `w1-c-cli-00-20` | `26131253.pbs-m1.metacentrum.cz` | 24 h | Queued |
| `w2-cli-00-20` | `26131254.pbs-m1.metacentrum.cz` | 11 h | Queued |
| `w2-cli-i-00-20` | `26131255.pbs-m1.metacentrum.cz` | 11 h | Queued |
| `w2-c-cli-00-20` | `26131258.pbs-m1.metacentrum.cz` | 11 h | Queued |
| `w3-cli-00-08` | `26131259.pbs-m1.metacentrum.cz` | 23 h | Queued |
| `w3-cli-i-00-08` | `26131260.pbs-m1.metacentrum.cz` | 23 h | Queued |
| `w3-c-cli-00-08` | `26131261.pbs-m1.metacentrum.cz` | 23 h | Queued |

PBS accepted all eight jobs in `q_1d`. Submission acceptance is
the scheduling receipt. Each scientific result requires its
independent validator and verified archive. Verify each archive
after copying, and hold remaining windows for a workload if a
correctness, parity, integrity or resource gate fails.

Operational evidence is archived outside Git in
`Research-Results/2026-11-29-pg-cli-replication-launch`.
