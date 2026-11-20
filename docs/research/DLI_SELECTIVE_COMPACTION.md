# Selective compaction plan and evidence gates

A planned merge consumes the buffer, shallower source levels selected by
Bentley–Saxe, and the existing destination. Unaffected deeper levels retain
their physical roots, models and posting bytes. Keep component and bucket
identities separately from the published hierarchy generation.

For occupied E1 destinations, carry the existing router and bucket assignments
forward. A first copy-on-write implementation can rewrite the affected
destination posting chains without rerouting retained entries. Reusing
unchanged destination chains is a separate optimization. E1R rebuilds the
destination assignments with its trained model. In both arms, every unrelated
component remains address-identical.

A native fixture must compare touched and untouched roots and digest the
reachable physical pages before and after. Establish the TID multiset across
the generation, allowing obsolete physical versions only until supported
VACUUM removes them. Measure actual postings written, WAL, staged/orphaned
blocks, temporary bytes, training samples and invocations, and reader and
writer lock wait. Logical planned assignment and output counts are separate
from all physical metrics. A whole-relation copy cannot pass this gate.

## Verified native posting storage

The backend seals halfvec values and heap TIDs into immutable index pages
through Generic WAL. Each page carries a physical relation locator, component
ID, bucket ID and model digest. The reader checks this identity, page bounds,
link direction and a payload CRC. Tail-to-head writes allow the previous
components to keep their original page addresses.

The disposable fixture wrote two three-page chains, checked ordered heap TIDs
and cosine scores against SQL, and replaced one chain. All three pages of the
unaffected chain remained byte-identical after the replacement and after an
immediate shutdown and restart. The fixture also checked mismatched identities
and rejected a physical payload bit flip with PostgreSQL page checksums
temporarily disabled.

The fixture directly exercises the storage reader. The production v5 AM
still reads its existing IVF-style postings. A serving hierarchy directory
and its MVCC-aware publication, multilevel scans and VACUUM remain prerequisites
for the temporal benchmark. The v5 whole-index REINDEX remains a control.
