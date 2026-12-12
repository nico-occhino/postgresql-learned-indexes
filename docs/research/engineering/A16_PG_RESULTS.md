# A16-PG physical replication and restore at 1M — results

**Status: COMPLETE, 12 December 2026: 10 of 10 jobs passed.** Protocol frozen 11 December
([proposal](../architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md)); driver `native/dli/experiments/a16pg.py`, stage
`a15a16-stage-adaf59b` (sealed runtime 26336463), 1M W1 primary plan, test panel of 1,000 queries at each arm's M-PG knob
(E1 28,000, DLI-best 20,000, CLI 20,000, C-CLI 7,000, HNSW ef 30). Pass/fail engineering tests (no estimator).

## 1. Streaming replica with `wal_consistency_checking = 'all'` (batches 0–20)
| Arm | Job | Replay inconsistencies | Standby answers = primary (ids and distances) | Index pages identical (hole masked) | Trailing pages | WAL generated |
|---|---|---:|---|---:|---:|---:|
| E1 | 26472782 | 0 | 1,000/1,000 | 487,243 | 0 | 28.9 GB |
| DLI-best | 26472786 | 0 | 1,000/1,000 | 559,831 | 0 | 28.5 GB |
| CLI | 26472790 | 0 | 1,000/1,000 | 48,327 | 0 | 15.9 GB |
| C-CLI | 26472794 | 0 | 1,000/1,000 | 72,036 | 0 | 18.9 GB |
| HNSW | 26472798 | 0 | 1,000/1,000 | 248,033 | 0 | 129.6 GB |

**Every change the DLI and CLI access methods make is WAL-logged and replays to identical pages**, with PostgreSQL's
own consistency check on every record; the hot standby answers exactly as the primary.

## 2. Point-in-time recovery to the LSN after batch 10
| Arm | Job | Rows at target / restored | Restored answers = primary's at that LSN |
|---|---|---|---|
| E1 | 26472783 | 550,000 / 550,000 | 1,000/1,000 |
| DLI-best | 26472787 | 550,000 / 550,000 | 1,000/1,000 |
| CLI | 26472791 | 550,000 / 550,000 | 1,000/1,000 |
| C-CLI | 26472795 | 550,000 / 550,000 | 1,000/1,000 |
| HNSW | 26472799 | 550,000 / 550,000 | 1,000/1,000 |

## 3. Logical dump and restore after batch 20 (descriptive)
| Arm | Index after `pg_restore` | Learned state | Top-30 overlap with the primary at the knob |
|---|---|---|---:|
| E1 | rebuilt by `CREATE INDEX` | generation 1, untrained (rows in the buffer) | 0.908 |
| DLI-best | rebuilt | generation 1, untrained | 0.921 |
| CLI | **not restored** (`set cli.build_model and cli.build_heap_digest for a fresh CLI build`) | — | — |
| C-CLI | **not restored** (same) | — | — |
| HNSW | rebuilt (a new graph) | — | 0.950 |

A logical dump keeps the rows but not the learned state: DLI must be retrained and republished; CLI must be rebuilt
with a trained model supplied in the session. Physical backups, replicas and PITR keep everything (§1–§2).

## 4. Limits
One plan (1M W1), one knob per arm, one PITR target; the answers comparison is exact (ids and distances at 6
decimals); work counters were not compared. HNSW's WAL volume (129.6 GB) is dominated by full-page images of its graph
under `wal_consistency_checking`.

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
