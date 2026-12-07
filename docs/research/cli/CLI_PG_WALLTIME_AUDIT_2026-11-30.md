# PostgreSQL CLI walltime audit — 30 November 2026

> **Historical working record (30 November 2026).** Kept for provenance; it does not describe the present state. Read
> [STATUS.md](../STATUS.md) for that and [README.md](../README.md) for the index.

**Read-only checkpoint at 12:43 CET.** PBS showed no running
or queued PostgreSQL jobs. All eight released CLI Option A
windows had finished (PBS state F, exit 0). The five other
running jobs visible in the initial account snapshot belonged
to Qdrant. Last-five-batch runtime estimates, projected finish
times and host reboot conflicts apply to running jobs. That
cohort was empty at this checkpoint.

## Finished windows

| Workload | Arm | PBS job | Execution host | Batches done / assigned | Actual walltime / request |
|---|---|---|---|---:|---:|
| W1 | CLI | 26131252 | zenon32 | 21/21 | 12:03:16 / 24:00:00 |
| W1 | C-CLI | 26131253 | luna203 | 21/21 | 11:45:26 / 24:00:00 |
| W2 | CLI | 26132133 | zenon16 | 21/21 | 05:15:06 / 11:00:00 |
| W2 | CLI-I | 26132134 | zenon33 | 21/21 | 05:13:48 / 11:00:00 |
| W2 | C-CLI | 26132135 | luna205 | 21/21 | 03:53:32 / 11:00:00 |
| W3 | CLI | 26131259 | adan13 | 9/9 | 09:31:01 / 23:00:00 |
| W3 | CLI-I | 26131260 | adan44 | 9/9 | 09:38:31 / 23:00:00 |
| W3 | C-CLI | 26131261 | haldan11 | 9/9 | 06:15:37 / 23:00:00 |


PBS reservations were inspected with `pbs_rstat -f`. The
matching current planned reboots on zenon33 and zenon16
were both on 19 December, after these jobs had finished.
**Extensions needed: zero. Reservation-blocked extensions:
zero.** There are no qextend commands to request. A read-only
`qextend info` check gave 12 remaining requests and 624
remaining core-hours for the shared 30-day account window.
Scheduler state was left unchanged.

## W2 Constant-R retries and gates

At the first maintenance batch, the original W2 runner passed
all 45,000 insert events to a trainer whose membership was
the visible census. W2 draws deletes after applying inserts.
Of those events, 14,124 were deleted within the batch,
leaving 30,876 visible insertions. The model and bucket map
were consistent. Fix `89bef3fd894c7ea9e4e2fd8d16488c77829c8cb3`
filters the insert cohort against the census in event order
and keeps the trainer's membership check. The Constant-R
driver regression reproduces the old failure and passes after
the fix. G6 now includes same-batch overlap. All three exact
release-binary pilot arms published generation 2 and passed
the named-plan and exhaustive SQL checks.
[Implementation record](CLI_PG_IMPLEMENTATION.md#constant-r-maintenance-cohort-correction)
[Original failures and retry IDs](../CLI_PG_REPLICATION_MANIFEST.json)

All three retries completed with passing independent validators.
The reporting check verified the success markers, the replay
batch ledgers, the frozen job manifests and validator receipts
against the archived checksums in place. Full archive
`sha256sum -c --strict` rechecks then passed for all eight jobs.
The independent validators accepted every assigned query grid. The remaining
W3 windows are 9–13 (22 h), 14–18 (23 h) and 19 (8 h) for
each of three arms. Each retains the full required prefix
replay and the 24 h request ceiling.

| PBS job | Validated query settings | Archive manifest SHA-256 |
|---|---:|---|
| 26131252 | 207,672 | `c12d9fea248458f23aa32f71c0e6acb903920981ac2070f6c11ea3b4928c28f4` |
| 26131253 | 207,672 | `56affec7607e1e0204a07310de6070f007b1af136c66250df08c01144e42638e` |
| 26132133 | 194,672 | `9b86a7c80b1b5474fa6b763e308881311618ef672cbc0a40c2b878d3d343d65f` |
| 26132134 | 194,672 | `ae58b34d8d62a434f0bd36b402eb40faa5242e78eb64a6caa2ff7fdcd4edfe6d` |
| 26132135 | 194,672 | `2430fee02b458094a982ae6d510dfbd16c486e7020e941e97fa13e528a031c35` |
| 26131259 | 220,864 | `ab876b730044508492cd06141e62447b1d43f600f3bf7d76a82c7fbe8fcef333` |
| 26131260 | 220,864 | `39b02451295ca64d25a2b49b572b74b9f9d8d60bbfa9934bc6806294d19aa14c` |
| 26131261 | 220,864 | `186c1a191f3e7d970f43373705347227c9c4fdcd4eb7eb344071d72068ce3f5a` |

## Proposed killed-arm amendment — author approval pending

This proposal is prospective. Record author approval and a dated
amendment before any affected job ends. The frozen cohorts,
budgets, gates, estimands and thresholds retain their existing
definitions.

1. A window killed by walltime, a reservation or infrastructure
   fails completeness if any required batch or artifact is
   absent. Record the job, cause, last independently verified
   batch, missing batches and available archive checksums.
2. The incomplete arm supplies no confirmatory or replication
   verdict to any contrast that needs it. Mark the corresponding
   result cells missing. Other complete prespecified contrasts
   retain their own decisions.
3. Completed batches may be reported as **incomplete,
   descriptive** if their immutable archive and independent
   per-batch gates verify. Pair arms on exactly those batch and
   query keys and apply the frozen interpolation and bootstrap
   within that subset. Assign no better, equivalent or worse
   label. A batch that lacks verifiable evidence supplies no
   quantitative result.
4. A rerun or scheduler extension requires its own author
   authorization. Any future window request remains at most 24 h
   and replays its required prefix. This proposal confers no
   scheduler permission.

The reference is Qdrant A7.5 at
`442cdd73b1aa51edf6f97d65461908abe8b143d3`, preregistration
SHA-256 `9f07a8244a171232acdf05923a2e56753d7e43145e7319797d1d71d4f8316120`.
[Qdrant A7.5](https://github.com/nico-occhino/qdrant/blob/442cdd73b1aa51edf6f97d65461908abe8b143d3/research/dli/final_benchmark/PREREGISTRATION.md)
