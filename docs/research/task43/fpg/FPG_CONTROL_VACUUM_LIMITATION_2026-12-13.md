# Control arms were never vacuumed on W2: limitation note (13 December 2026)

**Status: finding for the author to decide on. No released number is changed by this note.**

## What the code did

| Controller | Arms | VACUUM after a batch with deletes |
|---|---|---|
| `task43_temporal_batch.py` (`TemporalBatch`) | E1, DLI-best | yes: `VACUUM (INDEX_CLEANUP ON) live` + bounded `reconcile_dli` (line ~87) |
| `task43_dpg.py` (`CliShard`) | CLI, C-CLI | yes: `VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) live` + `reconcile_cli` (line ~102) |
| `task43_batch_apply.py` (`BatchApply`) | **HNSW, IVFFlat** | **no**: COPY and DELETE only |

All Task 4.3 servers run with `autovacuum=off`, so the HNSW and IVFFlat indexes kept every deleted row's entry for the
whole replay. The A15-PG driver gained a VACUUM after the HNSW batch on 12 December (dated note of that day); every
earlier study used `BatchApply` unchanged.

## Which released results are affected

The asymmetry only exists where the plan deletes. W1 is insert-only (21 batches, 1,000,000 inserts, 0 deletes), so
no arm ever vacuumed there. W2 has 1,000,000 inserts and 900,000 deletes, so by the late batches most entries in the
HNSW and IVFFlat indexes belong to deleted rows.

| Study | Plan | Affected? |
|---|---|---|
| F-PG W1 rows (all families) | W1 | no |
| **F-PG W2 rows with HNSW or IVFFlat** | W2 | **yes**: F-PG-B DLI-best/HNSW, 10 rows (W2 s = 1, 0.3, 0.1, 0.03, 0.01; work and latency), all released as "not decidable (upper bound)"; **F-PG-IVF DLI-best/IVFFlat, 10 rows, all released as "better"** (10 of the family's 13 "better" verdicts) |
| F-PG W2 rows among learned arms (DLI-best/E1, C-CLI and CLI vs DLI-best) | W2 | no: both sides vacuumed |
| M-PG (last W1 snapshot) | W1 | no |
| D-PG (W1 plan) | W1 | no |
| A16-PG (1M W1) | W1 | no |
| A15-PG learned arms | W2 | no (learned controllers vacuum); the HNSW control rerun uses the 12 December controller |
| `CROSS_ENGINE_TABLE.md`, F-PG row | W1/W2 | the W2 control part, as above |

**Expected direction (not measured):** an index scan still visits the entries of deleted rows and discards them only
at the heap check. For IVFFlat that adds distance computations in every probed list. For HNSW, dead elements are
also traversed and take candidate slots, so the index does more work, and recall at a given `ef_search` can be lower.
Both effects work against the controls, so they favour DLI-best in the affected rows. Their size is unknown and may
be large late in W2.

## Qdrant's HNSW arm

Qdrant marks deleted points and removes them when its vacuum optimiser rebuilds a segment, by default once a segment's
deleted fraction exceeds `deleted_threshold` (0.2) and it holds at least `vacuum_min_vector_number` (1,000) vectors.
That is Qdrant's documented default, not something verified here. Whether the Qdrant HNSW rows are comparable depends
on two things only the Qdrant side can confirm: the optimiser configuration its harness used, and whether measurement
waited for optimisation to finish after each batch. The PostgreSQL W2 controls, by contrast, were never cleaned.

## Options for the author (not applied)

1. Keep the released numbers and report this as a limitation of the W2 control rows. The DLI-best/IVFFlat W2
   "better" verdicts would carry the caveat.
2. Add a descriptive sensitivity: rerun only F-PG W2 HNSW and IVFFlat with the batch's VACUUM after each batch (the
   learned arms' cleanup), keeping the confirmatory numbers unchanged, as was done for the D-PG latency rerun.
3. Treat the vacuumed rerun as a corrected confirmatory row. That would change a released result and needs an explicit
   protocol decision.

## Outcome, 15 December 2026
The author chose option 2. The 33 reruns agreed between both analyzers and are published as
[FPG_MATCHED_CLEANUP_RESULTS.md](FPG_MATCHED_CLEANUP_RESULTS.md). The expected direction was right, and the effect is
large: with cleanup IVFFlat needs about a fifth of the work, and DLI-best no longer beats it on work at any selectivity.
Released decisions stay on record with a correction beside them.
