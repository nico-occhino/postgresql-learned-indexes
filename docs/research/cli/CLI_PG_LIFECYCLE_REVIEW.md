# PostgreSQL CLI publication and maintenance lifecycle review

**Reviewed 30 November 2026.** CLI revision
`03c21f36d0b02aa2d32f8bbb4170bc22270ebe43` and the W2 repair
`89bef3fd894c7ea9e4e2fd8d16488c77829c8cb3` against its parent.
The controlled tests exercised the PostgreSQL 18.6 integration,
a private Unix socket, and disposable data. No primary experiment
was repeated.

## Findings

**Low severity — selector row survives DROP INDEX.**
`native/cli/fork/cli_am.c:85–110,378–386` writes a selector keyed
by index OID and physical locator. The release selector table
(`native/cli/extension/cli--0.1.sql:1–10`) has no relation-drop
cleanup. In the disposable `cli_native` database, rolling back
`DROP INDEX cli_items_idx` preserved the expected one selector row.
Committing the same drop left the index absent from `pg_class`
and one orphan selector row. The violated expectation is that
catalog-like auxiliary state has the same lifetime as the object
it indexes. This reproduces metadata accumulation under ordinary
DDL. It does not show mis-selection or invalidate any measured run,
which creates a fresh index in a private cluster. The smallest
correction is transactional cleanup for dropped CLI indexes, with
tests for plain drop, cascading drop and rollback. Track cleanup of
superseded index files separately.

**Disposition.** Found by review and fixed after the benchmark
release in CLI extension version 0.2. The benchmark results use
fresh indexes on the sealed 0.1 release, so the defect and this fix
do not affect them. The 0.2 upgrade removes legacy rows whose
index OID is gone, then handles future index drops transactionally
with an extension-owned `sql_drop` event trigger. The test verifies
fresh install, direct drop by an ordinary index owner, cascading
table drop and rollback, and a 0.1-to-0.2 upgrade. The native
review suite reported 13 passing checkpoints after the fix.
Rebuild locator changes remain a separate lifecycle question.

**Known scope limit — retired index pages.**
`native/cli/fork/cli_maintenance.c:374–407,483–497` allocates new
chains for changed membership and publishes a new root. Old private
chains and metadata are not reclaimed there, including physical
writes that survive an aborted publication as unreachable pages.
VACUUM tombstones callback-approved slots in the active chains
(`cli_am.c:421–454`). It does not reclaim those old generations.
The design already defers reclamation. Long-running DDL churn and
allocator exhaustion are outside the verified fixture. An eventual
reuse design must separately prove reachability, ownership and
crash safety.

## Publication and visibility trace

- Preparation takes heap ShareLock then index AccessShareLock and
  registers a fresh snapshot after locking. Publication uses the
  same order with index AccessExclusiveLock, holds both to the end
  of the transaction, rejects stale input and defers on invisible
  non-tombstoned postings. The latter rule protects older snapshots
  whose rows might otherwise be omitted during a new publication.
  [Maintenance locks and census](../../../native/cli/fork/cli_maintenance.c#L70)
- A scan binds a generation under the normal index relation lock,
  resolves each root TID through the table AM and scores only the
  snapshot-visible tuple. Scan rescan resets the per-scan memory
  context. The executor receives the root TID for its normal HOT
  lookup. Tests check the named CLI index scan and exhaustive SQL
  parity. VACUUM removes slots only when the heap callback approves.
  [Scan callbacks](../../../native/cli/fork/cli_scan.c#L62)
- Each posting append records slot and anchor changes together in
  Generic WAL. Directory, model and root pages are written before
  the transaction updates the logged selector row. The selector
  update forces synchronous local commit. Before commit the old
  root stays reachable. After commit recovery makes the new root reachable after
  replaying its earlier page writes. Loading validates the generation and
  serialized identities. [Posting WAL](../../../native/cli/fork/cli_postings.c#L215)
  [Generation serialization](../../../native/cli/fork/cli_generation.c#L302)
  [Selector switch](../../../native/cli/fork/cli_maintenance.c#L494)
- W2 applies insert and delete events, commits heap mutations, and
  runs index-cleanup VACUUM for delete batches before the maintenance
  census. The repair intersects insert events with the verified
  post-delete census, retaining plan order. Training and diagnostics
  use the same cohort. It leaves the trainer's membership check,
  native publication and WAL path intact. The original defect
  involved insert events deleted in the same batch, which the
  earlier delete fixture did not exercise. The repaired mixed
  fixture covers the same driver and independent validator used on
  W2. [W2 repair and controls](CLI_PG_IMPLEMENTATION.md)

## Verification

- `python -m unittest discover -s tests`: 67 passed.
- `CLI_REPLICATION_TEST_PYTHON="$TRAINER_PYTHON" CLI_CENTROID_TEST_PYTHON="$TRAINER_PYTHON" bash native/lmi/tests/run_wsl.sh --cli-storage`:
  all 12 reported checkpoints passed. The driver fixture covered
  three batches per arm, 144 search rows total, nine Float64 audits,
  and corrupt-work rejection. Native checks included HOT, rollback,
  TID reuse, corruption, interruption before the selector switch,
  interruption after an uncommitted switch, recovery after commit,
  and equality with a never-crashed twin. The concurrency fixture
  verified prepared search, an older snapshot, an expected VACUUM
  lock timeout, and waiting reader and writer behavior.
- The first native command reached and passed all core lifecycle
  checks but stopped at the optional driver fixture because the
  analysis environment lacked Torch. The complete rerun used the
  existing trainer environment with Torch 2.7.1+cpu, NumPy 2.2.6
  and Psycopg 3.2.13.
- The additional drop check used the same disposable test cluster.
  It verified one row after rollback and one orphan after committed
  drop. No core correctness failure was observed in the tested
  search, publication or W2 paths.

## Untested risk

The fixtures do not establish crash behavior under every interleaving
or exhaustion limit. Repeated maintenance aborts and DDL churn, online
rebuild with assignment preservation, standby query behavior during
replay, and safe page reuse need separate gates before claims about
production lifecycle support.
