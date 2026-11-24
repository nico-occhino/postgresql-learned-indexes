# Opt-in drained-buffer posting reuse

The engineering branch starts from planner milestone b5cd8f7. The
frozen R3 binary and plan are separate. This slice uses the existing
transactional posting pool to recycle only the posting blocks behind
a drained mutable buffer. It preserves the buffer anchor, the entire
generation-one fallback, and hierarchy, directory and model pages.

Enable the experimental option on a temporal index with posting reuse.

    ALTER INDEX temporal_idx SET (recycle_postings=true, recycle_drained_buffer=true);

The default is off. Turning it off stops new drained-buffer grants.
Already committed grants remain consumable while posting reuse is on.
Use the new library with any index that uses this option and its pool.

## Ownership and WAL

Maintenance holds the heap ShareLock and index AccessExclusiveLock
until transaction end. The old anchor and each posting header and
payload checksum are validated before granting exactly the chain's
blocks. The component is low and odd, above one, and maps to the
retired generation by the same component arithmetic as publication.
Generation one's component is always protected. The pool remains keyed
by index OID and physical file. It grants the retired chain in the
selector transaction and excludes that transaction's own grants from
reservation.

The allocator revalidates each pinned block under an exclusive content lock. A
zero-model digest is allowed only for an original matching drained
buffer grant and its bucket zero. The current buffer, every active
learned component, and component one are rejected. After a failed
overwrite, a high private sealed component can survive physically
while the old grant remains valid. The existing abort-retry rules
handle that case. Each new sealed page is WAL-logged before the
new graph is published. Holding the index lock prevents an existing
reader from spanning reservation. PostgreSQL heap MVCC still decides
visibility for a reader whose snapshot predates the new generation.

No on-disk layout or catalog change is required. The event field
buffer_posting_pages_reused separates the newly eligible subset from
total reused postings. The proof covers pages retired by a new
publication. Previously orphaned pages and obsolete anchors,
hierarchies, directories and models remain outside this path.

## Verification

The final native suite passed 34 checks. The ordinary recycling suite
passed 15, the drained mode passed 17, and all 30 offline tests passed.
The drained mode verifies committed grants, protects original fallback
bytes, and explicitly exercises a forced-flush immediate crash after
the first overwritten drained buffer page's WAL record. The fixture
checks recovery, retry, rollback, an older heap snapshot, a blocking
reader, VACUUM, reused TIDs and REINDEX. Release deployment and hardware
power-loss testing were outside this fixture.

## Paired bounded storage measurement

Two new indexes, 60,000 deterministic halfvec(768) rows each, 12
committed publications at 5,000 rows, one node, identical geometry and
deterministic routers. The test router groups points into one bucket.
This controls physical packing and stresses repeated publication. It
does not model the production bucket distribution. Retired sealed
posting reuse was enabled in both arms. Both passed the final named
exhaustive scan against the ordered exact top 30.

| Final pages | Sealed reuse only | With drained buffer reuse |
|---|---:|---:|
| Physical index | 33,042 | 24,042 |
| Active sealed postings | 12,000 | 12,000 |
| Protected fallback | 1,002 | 1,002 |
| Reusable grants | 9,000 | 11,000 |
| Unclassified unreachable | 11,033 | 33 |

Drained reuse saved 9,000 physical blocks (70.31 MiB at 8 KiB,
27.24%) and consumed 9,000 granted buffer posting blocks. Unclassified
pages at publications 2, 6 and 12 were 1,003 / 5,015 / 11,033 in
the control and 3 / 15 / 33 with drained reuse. Summed compaction
WAL deltas were 529,009,832 and 529,020,968 bytes. Storage reduction
did not reduce WAL in this run.

Raw probe and JSONL are preserved in /var/tmp/dli-drained-verified.8uyPi2H1.
The final JSONL SHA-256 is
c6c2b4ef102c9405dfa8a5507b9eda45218958e25ba4d0fdecf28b3eee1b6525.
Two setup attempts failed before measurements due to a Psycopg
placeholder collision and an ambiguous smallint generate_series
call. The final run used a fresh database and explicit types.

The remaining bounded storage milestone is retirement of obsolete
anchors and metadata. It requires a grant kind that can validate
those page formats and account for shared router roots. Existing
relations do not gain a retroactive orphan collector from this change.
