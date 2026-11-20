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

The current native routing kernel and offline model policy are tested in
isolation. Native relation-level publication, selective posting writes,
multilevel VACUUM and crash injection are pending. The v5 whole-index REINDEX
remains an explicitly named control.
