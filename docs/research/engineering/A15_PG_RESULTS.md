# A15-PG crash injection at 1M — results (skeleton, no values)

**Status: SKELETON, 11 December 2026.** Written before any A15-PG job. Protocol frozen 11 December
([proposal](../architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md), protocol dated note); the execution questions at the
end of the proposal (workload, HNSW oracle, job split, unreached kill points) are answered by the author before any
job. Driver `native/dli/experiments/a15pg.py`; local rehearsal `tools/a15pg_local_rehearsal.sh`.

## 0. Jobs
| Arm | Seed | Kill points | Job | Node / CPU | Wall time | Outcome |
|---|---|---|---|---|---|---|
| E1 | 20261215 | — | — | — | — | — |
| DLI-best | 20261216 | — | — | — | — | — |
| CLI | 20261217 | — | — | — | — | — |
| C-CLI | 20261218 | — | — | — | — | — |
| HNSW (control) | 20261219 | — | — | — | — | — |

Build: the sealed Task 4.3 runtime 26336463 (`vector.so` `9cf5bbcb…`); plan — ; base batch 18, trial batch 19, next
batch 20.

## 1. Trials per arm and kill point (8 each; classification counted exactly)
Classification: **mid-statement proven** (the working transaction aborted after recovery, or its xid was never
durable; for VACUUM, WAL written inside the active statement; for the checkpoint, a checkpoint started and not
completed before the crash), **kill after completion**, **killed, not proven**, **not reached**. Only proven trials count
as crash trials; the others are reported, not dropped.

| Arm | Kill point | Proven | After completion | Not proven | Not reached | Passed (all checks) |
|---|---|---:|---:|---:|---:|---:|
| — | insert | — | — | — | — | — |
| — | delete | — | — | — | — | — |
| — | vacuum | — | — | — | — | — |
| — | publication | — | — | — | — | — |
| — | checkpoint | — | — | — | — | — |

## 2. Checks (after the crash; after the completed batch and the next batch)
Per trial: server recovered; census (after the crash recorded or its refusal noted; after maintenance required);
live set through the index at the exhaustive knob = heap; exhaustive 30 best distances = brute force on the 1,000-query
panel (|Δ| ≤ 1e-4); HNSW control: no phantom ids (recall recorded). — 

## 3. Failures
Any failed trial stops its arm (frozen pass rule) and goes to the author with its record and a failing local fixture. —

## 4. Limits
— (scale, one plan, one seed per arm, kill modes, what a passed trial does and does not show)

## Rehearsal (local, not a result), 11 December 2026
Sealed build 26336463 (`vector.so` `9cf5bbcb…` checked), synthetic plan `tools/make_a15pg_fixture.py --rows 200000
--delete-fraction 0.25` (batch 0: 120,000 inserts; batch 1: 40,000 inserts and 50,000 deletes; batch 2 likewise),
base batch 0, 20 queries, `shared_buffers=2GB`. Classifications recomputed with the final rule (a never-durable xid
counts as an aborted transaction).

| Arm | Kill point | Proven | After completion | Not proven | Not reached | Passed |
|---|---|---:|---:|---:|---:|---:|
| DLI-best | insert | 8 | 0 | 0 | 0 | 8/8 |
| DLI-best | delete | 6 | 0 | 2 (killed before the DELETE assigned an xid or wrote WAL) | 0 | 8/8 |
| DLI-best | vacuum | 6 | 0 | 0 | 2 | 8/8 |
| DLI-best | publication (after export, native call, after training) | 8 | 0 | 0 | 0 | 8/8 |
| DLI-best | checkpoint | 0 | 0 | 2 (every started checkpoint had completed) | 6 | 8/8 |

**Checkpoint point: not hit reliably in the rehearsal.** The driver keeps issuing CHECKPOINTs while the batch runs, but
on this machine `/tmp` is an in-memory filesystem and a checkpoint completes within the watcher's 5 ms poll; no trial
landed inside one. Whether the point is hit at 1M (SSD scratch, gigabytes of dirty buffers per batch) is not yet
shown; the 1M jobs report the counts exactly.

**Rehearsal, all arms (11–12 December 2026; same fixture; final driver delays: delete 20 ms, VACUUM 50 ms, CLI
publication 20 ms).** Every trial passed every check. Proven mid-statement kills per kill point:

| Arm | insert | delete | vacuum | publication | checkpoint | trials passed |
|---|---|---|---|---|---|---|
| DLI-best | 8 | 6 (2 not proven) | 6 (2 not reached) | 8 | 0 (2 not proven, 6 not reached) | 40/40 |
| E1 | 8 | 7 (1 not proven) | 6 (2 not reached) | 3 (5 not reached) | 0 (6 not proven, 2 not reached) | 40/40 |
| CLI | 8 | 8 | 8 (rerun at 50 ms; 0 at 1 s) | 7 (1 not reached) | 1 (7 not proven) | 48/48 |
| C-CLI | 7 (1 not proven) | 8 | 8 (rerun at 50 ms) | 0 (no publication in the fixture's trial batch) | 1 (6 not proven, 1 not reached) | 56/56 |
| HNSW (control) | 8 | 8 | — | — | — | 18/18 (stopped after 2 vacuum trials) |

**Not applicable to HNSW:** the HNSW control's controller (`BatchApply`, as in F-PG) runs no VACUUM and has no
publication; those points can only be "not reached" for HNSW, at 1M too. **Checkpoint:** hit rarely here (in-memory
`/tmp`); the 1M counts decide. **C-CLI publication:** its maintenance did not publish in the fixture's trial batch.
