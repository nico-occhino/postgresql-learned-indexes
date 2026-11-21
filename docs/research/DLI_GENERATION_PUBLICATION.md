# Generation publication design

The current v5 single-level layout and MetaCentrum job are frozen research
references. Add the first temporal format under the existing dli AM with an
explicit format discriminator. Existing v5 relations continue through their
own callbacks. Add no implicit conversion of a research result's index.

For the first blocking prototype, evaluate a transactional, WAL-logged
extension catalog row as the root selector. The row binds the index OID and
physical locator to a generation descriptor in the index's own relation. The
descriptor refers to a buffer root and level descriptors. Each level binds
bucket count, format, component identifier, model digest and posting directory
roots. Immutable components can occur unchanged in multiple hierarchy
generations, so pages bind to a component ID rather than requiring every
untouched page to change its global generation ID.

Write staged components with PostgreSQL buffer and WAL primitives before the
catalog selects them. During publication acquire the heap lock that excludes
DML plus an exclusive index relation lock. Audit lock ordering against build,
scan and VACUUM. Validate that the prepared source selector is current. Then
change the catalog selector as ordinary transactional data. No in-place
metapage update serves as the transaction's commit marker. An aborted publisher
can leave unreferenced pages that require explicit accounting and reclamation.
Consider PostgreSQL reloptions as an alternative selector only if ownership,
validation and relcache invalidation are proved.

AM callers must resolve a single committed current selector under the index
lock, with well-defined command visibility for the publisher. Using a reader's
older heap snapshot to choose old index metadata can omit later buffer entries
needed by other executions. The current index must retain every TID version
that any valid heap snapshot may see. Copy postings under the complete
maintenance lock and leave dead-version decisions to the supported VACUUM
callback. Never use an ordinary latest-visible heap projection as the source
for a moving-index generation while older snapshots can exist.

Before enabling writes, test crash during page creation, before catalog update,
during the transaction, after commit, and before reclamation. Add a clean
rollback and a reader with an older heap snapshot. The recovered selector must
identify either the old or new complete generation, and every page traversal
must reject mismatched component IDs, root bounds and malformed metadata.
The v5 REINDEX fixtures do not establish these contracts.

## Verified publication primitive

The native fixture appends a descriptor stamp to a disposable DLI index
relation with PostgreSQL Generic WAL full-page images. The stamp binds its
index OID, physical relation locator, block number and generation number to
the page checksum. The selector is a typed WAL-logged table row. The writer
holds the exclusive index lock through its selector commit, and the reader
uses SnapshotSelf while holding the shared index lock. The older ordinary
SQL snapshot kept seeing the old catalog tuple while a new selector lookup
resolved the committed descriptor.

The fixture rejected a mixed generation and foreign block. Explicit rollback
restored the old selector. During immediate shutdown, generation 3's page and
selector update had already been flushed to WAL by a separate committed
transaction. After recovery, generation 2 was selected. The independently
addressed original and uncommitted pages were both readable and passed their
identity checks. This demonstrates why the SQL selector and physical page
lifetime have to be handled separately.

## Composition with persisted levels

The hierarchy fixture uses the same transactional selection rule to address
an actual two-level index graph. The selected hierarchy lists level directories
and their persisted model and posting roots. After publishing a shallow-level
replacement, both committed roots reopen with the selected model bytes and
stored-value scores. The deeper level keeps its references.

The fixture rolls back one hierarchy publication explicitly. A separate publisher
constructs the same replacement and remains open while an unrelated commit
flushes WAL. Immediate shutdown then disconnects the publisher. Recovery
retains the committed selector and excludes the uncommitted catalog row.
Reading the staged graph directly still decodes its models and yields the
24 expected index scores. This records the need to account for orphaned pages.

A later fixture binds the active mutable anchor to the hierarchy generation.
The backend reads the anchor under a shared lock during route selection and
its optional traversal. Inference on immutable levels happens before taking
that lock. The query budgets yielded 12 candidates from one learned bucket,
24 from a learned bucket plus the buffer, and 36 across all sources. All
scores matched SQL on the original heap.

## Serving publication in extension 0.2

The metapage supplies generation one and its buffer. Extension 0.2 adds
a transactional selector keyed by index OID and physical file. Ordered
scans, inserts and VACUUM resolve it under their existing index locks.
Regular REINDEX creates a new physical file and starts at generation one.

Explicit maintenance takes a heap ShareLock before taking the index
AccessExclusiveLock. It counts postings that have survived VACUUM, including
older versions still reachable by a valid heap snapshot. It seals a private
replacement, opens a fresh buffer and selects the new graph by updating the
catalog. These locks stay held through transaction end. Selection uses
SnapshotSelf so an older heap snapshot can still read the latest complete
index graph, with PostgreSQL applying the query snapshot to heap tuples.

The 65K SQL fixture exercises real publication, explicit rollback,
interrupted publication after an unrelated commit flushed WAL, recovery of
the prior selector and successful retry. The compactor retains the deeper
level's roots across a subsequent lower-level flush. Physical retirement
and reuse of obsolete pages remain open. The first implementation retains
orphaned and retired pages and blocks readers and writers during training
and maintenance.

## Scaling follow-up

The streamed exporter retains the same publication locks across export, training and publication. The footer records the source generation, and the client verifies it against the committed replacement. The current physical format remains append-only.
[Scaling report](DLI_SCALING_OPTIMIZATION.md)

## Opt-in posting reclamation

Opt-in 0.7 records retirement atomically with selector publication. Only a later top-level transaction can reserve those blocks. Generic WAL may replay an aborted overwrite into a free block, while the committed selector and free-space ownership remain recoverable.
[Reclamation ADR](DLI_POSTING_RECLAMATION.md)
