# PostgreSQL CLI implementation checkpoints

28 November 2026. The author approved the native design
[`CLI_PG_DESIGN.md`](CLI_PG_DESIGN.md) at
`e17cd31640dedb27e4221b6af18800c9879ecc00`, SHA-256
`ee990f2bf747fd4e8bf8fbad8c996340bd8fa2af5f97c1d70c67c2b0fb0d4741`.
The approval is recorded in Qdrant's
`research/dli/cli/CLI_SPEC_QDRANT_RESPONSE.md` at
`9f6391051ba237906f7b5d95a37c3da2c44cc153`, SHA-256
`cb1f0bcc530966279a73ceb4c9baf935cda08acb7651781ffc4e2719f7eb60c9`.
The approval covers native correctness work. Freezing the shared spec
and collecting data remain separate decisions.

## Mutable posting chains

[`cli_postings.c`](../../native/cli/fork/cli_postings.c) implements
TID-only chains in the logged index relation. A handle pairs the stable
bucket ID with the anchor block. Each page validates that handle,
index OID and physical locator, page role, bounds, links and checksum.
The strictly decreasing data-page links exclude cycles without a
visited set. Chain anchors are never recycled by this implementation.
Router outputs can change ordinals without changing the identity of
an untouched bucket's posting chain.

An append locks the anchor before the head. One Generic WAL record
updates the slot and physical count, and a new head also gets a full
page image in that record. A reader captures the head and its slots
while the anchor is held, then drops both content locks before
visiting the copied TIDs. Older pages can be tombstoned but cannot
grow. The pruning API tombstones only the TIDs supplied by the
caller's dead-TID callback. It retains physical slot counts and
recomputes checksums for changed pages.

The visit operation enumerates non-tombstoned TIDs. G2 still needs
table-AM visibility before spending the search budget or computing
the live census. A TID can remain in these pages after an aborted
heap insert. SQL visibility and VACUUM handle that lifecycle, and a
maintenance publication must preserve or defer any still-protected TID.

## Verification and remaining gates

- The local test build links a fixture-only SQL shim. Empty btree
  relations provide a reserved block zero so the fixture can call the
  native posting functions without depending on unfinished CLI DDL.
  The fixture checks post-checkpoint append and prune replay after
  immediate stop, cross-page traversal, separate buckets, wrong
  handles, and data-page checksum rejection.
- An initial crash run lost the post-checkpoint changes because the
  posting-only fixture transaction had no WAL-logged heap mutation
  to make its commit flush the index records. The corrected fixture
  commits a heap marker in the same explicitly synchronous
  transaction and checks the marker and posting contents after
  recovery. Normal AM appends accompany heap DML. Future maintenance
  requires the design's synchronous, WAL-logged selector change.
- Run the focused native fixture with
  `bash native/lmi/tests/run_wsl.sh --cli-storage`. The full
  `--learned --corruption` suite exercises the same fixture alongside
  the existing native index tests. The ordinary Python suite still
  covers the G1 algorithm rules.
- Next, persist the metapage and directory, LMI1 model and
  output-row map, then connect the serial build, insertion and
  VACUUM callbacks. Snapshot-visible scans and membership remain
  G2 work. This posting replay fixture covers part of G3. Generation
  publication faults, MVCC deferral, concurrent SQL and G4 remain open.
