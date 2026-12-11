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
