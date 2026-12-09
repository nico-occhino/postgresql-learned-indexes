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

## Follow-up: typed recycling for obsolete buffer anchors

DLI extension 0.9 adds an explicit single-block anchor grant to the
existing posting pool. Existing grants default to ordinary posting
grants. The code continues to support the old catalog for legacy
posting and drained-chain reuse. Anchor retirement is opt-in and
requires the 0.9 catalog and the two existing reuse options.

    ALTER EXTENSION dli UPDATE TO '0.9';
    ALTER INDEX temporal_idx SET (recycle_postings=true,
        recycle_drained_buffer=true, recycle_buffer_anchors=true);

The publisher validates the old anchor under the publication locks
and records a separate one-block grant when retiring its drained
chain. The current buffer and generation-one fallback are protected.
The grant remains ineligible in the retiring transaction. A later
compaction validates the original anchor checksum, page type, file,
component and retired generation before rewriting it as a sealed
posting page. An interrupted rewrite can leave a private sealed
image behind the restored grant. Retry revalidates that image and
still rejects active components. A chain grant never authorizes an
anchor. The event reports buffer_anchor_pages_reused separately.
Disabling the option stops new grants. Existing committed grants may
still be consumed while posting reuse remains enabled.

### Evidence

- PostgreSQL 18.6 WSL. All 34 native checks and 30 offline tests
  passed. Legacy, drained-chain and anchor-mode recycling passed
  15, 17 and 19 checks respectively.
- A flushed immediate crash after the first anchor overwrite's WAL
  record preserved the prior selector and pool. Retry consumed a
  committed anchor grant. The full suite also exercised the old
  reader and old snapshot, rollback, VACUUM, TID reuse and REINDEX.
- A stopped legacy fixture upgraded from 0.7 through 0.8 to 0.9.
  Both existing grants retained their prior fields and were tagged
  as ordinary grants. The named exact index check still passed.
- The first test build exposed that PostgreSQL's builtin array
  constructor does not support boolean. The final build uses its
  generic array constructor and passed all three pool modes.

With identical deterministic routing and drained-chain reuse, the
two 60K halfvec(768) fixtures committed 12 publications per arm.
Both passed the named exhaustive top-30 check against exact SQL.

| Final metric | Chains only | Chains and anchors |
|---|---:|---:|
| Physical pages | 24,042 | 24,033 |
| Active sealed postings | 12,000 | 12,000 |
| Protected fallback pages | 1,002 | 1,002 |
| Reusable pages | 11,000 | 11,002 |
| Unclassified pages | 33 | 22 |
| Anchor pages reused | 0 | 9 |
| Compaction WAL bytes | 529,019,280 | 529,029,776 |

The incremental physical saving was nine pages (72 KiB). This
isolates anchor ownership and recovery in a bounded fixture. Shared
hierarchy, directory and model pages still require a separate
reachability and retirement proof. Old orphaned allocations were
outside this slice. The raw results, commands and logs are under
/var/tmp/dli-anchor-final.CTq4A5zp. The scale JSONL SHA-256 is
aae5175b0ec11e13ee2f7f5c426b9ad9ae24d44e18aaad42841b99b1bafd6af9.

## Follow-up: obsolete hierarchy, directory and model pages

DLI 0.10 adds three typed metadata grants to the same locked pool.
The opt-in option is recycle_metadata and requires recycle_postings.
The retiring publication compares old and new directory and model
roots under its existing heap and index locks. It retires the former
hierarchy outside generation one, and only those directory or model
chains absent from the new graph. Retained routers stay reachable.
The reservation path checks the recorded page kind, identity,
physical file, bounds and checksum under the exclusive content lock.
It rejects active directory or model identities and the fallback
hierarchy. An already overwritten private sealed image is validated
through the existing abort/retry path.

The paired 60K halfvec(768) local probe used 12 publications per arm,
with all earlier reuse options enabled. Both exact ordered top-30
checks passed. The metadata arm consumed 19 metadata grants.
It left 24,015 physical pages and zero unclassified pages, compared
with 24,033 and 22 in the anchor-only control. Both had 12,000 active
sealed posting pages and 1,002 protected fallback pages. Compaction
WAL was 529,028,232 versus 529,030,408 bytes. The physical reduction
was 18 blocks (144 KiB). The clean fixture says nothing about reclaiming
historical orphans left by aborted allocations.

The dedicated metadata overwrite WAL interruption preserved the
previous graph and retry succeeded. Reuse of the same model remained
protected in the two-generation fixture. Native checks passed (34),
as did legacy, drained-chain, anchor and metadata modes (15, 17, 19
and 21) and the offline suite (30). Raw evidence is in
/var/tmp/dli-metadata-final.u6YK05LE. The scale JSONL SHA-256 is
1a44f8106881c77fb9748295244ac01a1123aa70702d943dcd11bbde4dd378b4.
