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

## Verified hierarchy directory

A versioned hierarchy page maps occupied geometric positions to separate
immutable level components. A level directory binds row counts and bucket
roots to a model root and SHA-256 digest. Directory and model chunks carry
physical relation identity, bounds, linkage and CRCs. The reader validates
these fields before decoding model bytes, and the posting reader verifies
the same model and component identities. Old hierarchies can keep pointing
at the reused components.

The fixture used two real halfvec levels, including a model and a 548-bucket
directory that each cross page boundaries. Replacing the first level left
the deeper level's component, directory and model root unchanged. Both
hierarchy roots returned the same scores and TIDs as heap SQL after immediate
shutdown and recovery. The fixture rejects selecting a valid root with the
wrong generation or dimensionality.

The storage fixture opens hierarchies explicitly. The serving AM still reads
v5 postings. A production selector, buffer rotation, multilevel scans and
VACUUM integration are required before temporal scaling. Whole-index v5
REINDEX remains an independent control.

## Integrated explicit maintenance

The native maintainer uses buffer capacity 5,000 and arity 10. For each
candidate target it counts intact TIDs after VACUUM. It cascades across
shallower occupied targets until the accumulated input fits. If the
destination has a router and E1 is selected, existing destination entries
stay in their original buckets and the existing model root and SHA-256
remain. Only incoming entries are assigned. Empty levels and E1R require
a new model. The training export and publication share one transaction
and its locks, so an external trainer sees the same physical input the
backend will merge.

The fixture verifies a named ordered path after twelve publications, nine
occupied-level reuse events, a cascade, real VACUUM and recovery. It also
interrupts a new publication and successfully retries it. Fixture routers
exercise the native data path. The SISAP23 driver supplies actually
trained routers and records their provenance.

The active graph keeps untouched roots. The implementation still appends
replacement pages and retains retired and orphaned pages. Extension 0.3
returns a metadata header and numbered training ranges under the same
locks. Its client spools ranges in native traversal order, preserving both
the whole-input SHA-256 and existing sampler behavior. Each range still
walks the source, so the 5K equivalence test is only a correctness check.

## Scaling follow-up

The final 5.5M publication replaced the complete learned hierarchy, which lets the allocation ledger separate about 8.43 GiB of newest-root pages from about 126 GiB outside that graph. Extension 0.6 provides a read-only protected-root census. A WAL-backed recycler remains a separate storage change.
[Scaling report](DLI_SCALING_OPTIMIZATION.md)

## Opt-in posting reclamation

The opt-in allocator records only sealed pages from the replaced learned levels, using the existing source traversal. It leaves shared routers, retained deeper levels, and mutable pages alone. A separate census cross-checks active, protected, reusable, and unclassified pages.
[Reclamation ADR](DLI_POSTING_RECLAMATION.md)
