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

## Rehearsal (local, not a result), 11–12 December 2026
Sealed build 26336463, fixture of A15-PG (200,000 rows, 3 batches, 25% deletes), 20 queries; driver
`native/dli/experiments/a16pg.py`, `tools/a16pg_local_rehearsal.sh`.

| Arm | Phase | Result | WAL / archive |
|---|---|---|---|
| DLI-best | replica (wal_consistency_checking = 'all') | PASS: 0 inconsistencies, 20/20 answers equal, 97,614 index pages identical | 7.25 GB WAL |
| DLI-best | PITR + dump | PASS: target after batch 1 restored, 20/20 answers, 110,000 rows | archive 3.2 GB |
| CLI | replica | PASS: 0 inconsistencies, 20/20 answers equal, pages identical | 2.9 GB WAL |
| CLI | PITR + dump | PASS (PITR); **dump: the CLI index is not restored** | archive 0.7 GB |

**Finding (descriptive): a CLI index cannot be restored by `pg_restore`.** Its `CREATE INDEX` requires
`cli.build_model` and `cli.build_heap_digest` in the session ("set cli.build_model and cli.build_heap_digest for a
fresh CLI build"); `pg_restore` restores the rows and skips the index. A DLI index is rebuilt empty and needs
retraining (engineering record of 11 December). Physical backups and PITR keep both.
