# A16-PG physical replication and restore at 1M — results (skeleton, no values)

**Status: SKELETON, 11 December 2026.** Written before any A16-PG job; protocol frozen 11 December
([proposal](../architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md)). Driver: **not yet written** (A16-PG jobs are not
submitted before it exists and has passed a local rehearsal).

## 0. Jobs
| Arm | Job | Node / CPU | Wall time | Outcome |
|---|---|---|---|---|
| E1 | — | — | — | — |
| DLI-best | — | — | — | — |
| CLI | — | — | — | — |
| C-CLI | — | — | — | — |
| HNSW (control) | — | — | — | — |

## 1. Streaming replica with `wal_consistency_checking = 'all'`
| Arm | Replay without inconsistency | Standby answers = primary (test panel, ids and work at W@0.90) | Index pages identical (hole masked; trailing new pages) |
|---|---|---|---|
| — | — | — | — |

## 2. Point-in-time recovery between two publications
| Arm | Target LSN | Restored answers = primary's at that LSN |
|---|---|---|
| — | — | — |

## 3. Logical dump and restore (descriptive)
| Arm | Learned state after `pg_restore` | Retraining needed to return to the pre-dump W@0.90 |
|---|---|---|
| — | — | — |

## 4. Limits
—
