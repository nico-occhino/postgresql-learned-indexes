# F-PG driver progress — 7 December 2026

Status: integrated validation driver written; native end-to-end gate **pending**. No shared 100K filtered rows were read and no PBS job was submitted at this checkpoint. A10.3 is closed with author acceptance of the independent check.

`native/dli/experiments/run_filter_100k.py` now joins the existing components: pinned W1/W2 plan access; required validation-panel coverage; independent arm schemas and heaps; E1/DLI-best temporal publication; HNSW/IVFFlat prefix replay and initial builds; live-ID parity; payload and filtered gold verification; a sequential PostgreSQL oracle; named ANN scan checks; untimed warm-up; reconciled index and rerank score counts; and highest-work raw-candidate coverage. A failed gate writes failure evidence and stops; it does not raise a cap or retry. Each arm gets its own dedicated autocommit connection, so per-request settings remain transaction-local. The initial control indexes are built after batch 0, rather than trained on an empty heap. Grids and IVFFlat lists must be supplied explicitly; this checkpoint selects none.

`task43_filter_cohort.py` verifies query shape, finite nonzero cosine inputs, filtered live populations, effective k and shared tie membership through checked plan files. It accepts validation filtered panels only. Exact PostgreSQL answers must attain all effective-k hits in the shared G1 tie set before ANN results can be counted. Any stored-representation disagreement stops the driver for review rather than silently replacing shared gold.

## Verification

The focused suite ran **18 tests, all passed**:

```sh
python -m unittest -q tests.test_task43_filter_driver tests.test_task43_filter_cohort tests.test_task43_temporal_batch tests.test_task43_plan_replay tests.test_task43_filter_policy
python -m native.dli.experiments.run_filter_100k --help
git diff --check
```

These are offline component and configuration checks. They do not establish native integration, full batch completeness or candidate coverage. The earlier 6K trained-publication/restart gate remains separate evidence with its own binary hashes. No native extension code changed in this checkpoint.

## Remaining before a reviewable stage

1. Exercise the new driver through its normal entry point on an isolated native fixture, including deletes and repeated publication, and inspect failure evidence. Check E1 and DLI-best switches and the combined native binary against the stage manifest.
2. Verify all 21 batches of each shared 100K validation plan, the eight W1 and five W2 panel cells at each snapshot, and all four arms. Retain full EXPLAIN JSON rather than only plan summaries. Confirm actual traces, oracle population and coverage evidence.
3. Add an independent archive validator that rejects missing batch/query/grid/coverage evidence; bind it to the explicit staged configuration. Record the approved cleanup policy without introducing any new cleanup retry.
4. Update the PBS wrapper to the driver's configuration interface, add caller-owned cluster startup/shutdown and input checksums, and seal the stage from a pushed revision. The older wrapper interface remains intentionally unusable with this driver; it is not a submission-ready script.
5. Request author approval for one short timing segment, then use measured rates for projections and request the 100K rehearsal. Primary submission requires the author freeze and passing rehearsal gates.

The driver is **not yet working end to end as verified evidence**. The previously reported 4–6 engineering-day estimate remains a planning estimate. If the integrated native gate has not passed by 11 December, report the exact blocking checks then. F-PG stays the only active Task 4.3 engineering track; M-PG, D-PG and A13 have not started.
