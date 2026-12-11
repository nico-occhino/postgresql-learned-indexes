# A15-PG and A16-PG: draft protocols for the author to freeze (11 December 2026)

**Status: FROZEN by the author, 11 December 2026** (protocol dated note; optional page-leak-fixed set dropped). Was: draft. PostgreSQL counterparts of Qdrant A15 (crash injection) and A16 (snapshot,
restore and shard transfer) at Task 4.3 scale. They scale up the local engineering tests of 11 December
([record](../ENGINEERING_CRASH_WAL_TESTS_2026-12-11.md)), which ran on the sealed Task 4.3 build at 60,000 rows. Every
number below that is not marked as a choice is a proposal; the author freezes or changes it before any job.

## Common setting
- **Build:** the sealed Task 4.3 runtime 26336463 (`runtime.tar.gz` `48b51ab1…`, `vector.so` `9cf5bbcb…`), unchanged,
  so the tests concern exactly the access methods that produced the Task 4.3 results. (The optional set on the page-leak-fixed build was dropped at the freeze.)
- **Data:** the 1M W1 primary plan (seed 20261201) replayed to batch 20 with the trained publications of the
  F-PG/D-PG drivers (real routers from the sealed trainer, 4 threads), for E1, DLI-best, CLI and C-CLI; HNSW as a
  control that must pass trivially.
- **Resources:** one node, 8 CPUs, 96 GB, 100 GB SSD scratch, zenon excluded, ≤ 24 h per job (split by arm).
- **Oracle per check:** live set = heap (an index scan at the exhaustive knob returns exactly the heap's ids, each
  once); exhaustive answers = brute force on the 1,000-query test panel at batch 20 (scores equal; ties by score);
  `temporal_page_census` / the CLI generation census complete (counts recorded; the known page leak is not a
  failure); after recovery, one normal maintenance step (the next plan batch with its publication) completes and the
  checks pass again.

## A15-PG: crash injection
- **Kill points (per arm):** (1) during a bulk insert batch; (2) during a delete batch; (3) during VACUUM / the
  delete-cleanup reconcile; (4) inside a publication: training export, model install, selector swap (DLI:
  `compact_temporal`; CLI/C-CLI: the trainer's publication) — placed with the existing fault-injection hooks of the
  test builds or by a kill timed from the publication's own progress messages, since random delays rarely land
  inside a ~10 ms publication (local finding); (5) during a checkpoint.
- **Kill modes:** SIGKILL of the working backend (postmaster resets all backends, crash recovery from WAL) and
  immediate stop + restart; optionally SIGKILL of the postmaster with orphan cleanup (PostgreSQL warns against it;
  report separately).
- **Trials:** 8 per kill point and arm (Qdrant A15 used 8 for DLI, 32 for CLI and C-CLI), seeded; proposed seeds
  20261215 + arm index.
- **Pass rule (to freeze):** every trial passes every check; any failure is reported with its trial record and
  stops that arm.

## A16-PG: physical replication and restore
- **Streaming replica:** primary with `wal_level = replica` and `wal_consistency_checking = 'all'`, standby from
  `pg_basebackup -R` with a physical replication slot (`max_slot_wal_keep_size` bounded), replaying the whole batch
  1–20 replay of each arm. Checks: no inconsistent page in replay; standby answers equal the primary's on the test
  panel (ids and work at the W@0.90 grid point, read on the hot standby); after a clean shutdown of both, every index
  page identical (free-space hole masked; trailing never-initialised pages allowed and counted).
- **Point-in-time recovery:** base backup plus archived WAL, restored to a target LSN between two publications; the
  restored index must answer as the primary did at that LSN (reference: answers recorded on the primary at that
  point).
- **Logical dump:** `pg_dump`/`pg_restore` rebuilds the index with `CREATE INDEX`; the learned state (generations,
  models) is lost and must be retrained (local finding). Measure the retraining needed to return to the pre-dump
  W@0.90, as a descriptive cost; not a pass/fail item.
- **Pass rule (to freeze):** replica and PITR checks pass for every arm; any mismatch is a WAL-logging defect,
  reported with a failing local fixture.

## Not proposed
- Shard transfer has no PostgreSQL counterpart in this prototype (D-PG shards are independent servers fed by a
  research coordinator); a node-replacement test would copy a shard by base backup, which A16-PG's replica already
  covers.
