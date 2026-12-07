# Model training and reuse

The temporal planner exposes planned assignments and training work for E1 and
E1R. For an occupied destination E1 requires the existing validated model
descriptor and weight digest. Source postings are reassigned through those
weights. Prior destination assignments are retained. E1R instead fits from the
same permitted union and reassigns every destination entry. The two arms share
capacities, bucket counts and search policy.

The optional CPU trainer reads an immutable ordered Float16 matrix and writes
an LMI1 model plus a manifest with the input hash, sample order hash, sample
count, seed, epoch count, runtime versions, model digest and actual training
invocation count. PyTorch and FAISS are needed only for model generation. Native
training publication must pin the parent generation, source membership and
destination population. A path to an arbitrary training file cannot prove
causal sample membership.

The training integration fixture fits the same 400-row input twice. It checks
byte-identical output, compares C logits to independent inference, builds the
one-level halfvec AM using the trained digest, and checks the named index path
against sequential exact search. The measured model hash on PyTorch 2.7.1+cpu
and FAISS 1.11.0 was
265f84387c04ff8597ce1408caa4496f4e45f168f2f710fb427e737bd5a79768.

A native temporal publication record must report before and after router hashes
and actual trainer invocation counts. The planner's reuse action expresses
intent. Evidence of a real reuse merge requires the physical publication
fixture and a verified result with identical destination weights.

## Verified physical router reuse

A trained model now has an identity separate from its current posting
component. An occupied-level fixture creates a new posting component with
the exact existing model root and digest. The component and level directory
change, and the root of the unaffected level stays identical. The router
page has the same SHA-256 before and after recovery.

The index grew by exactly five 8 KiB blocks in this fixture. Three are the
12 replacement postings and the remaining two are the level directory and
hierarchy. This verifies physical reuse for a prepared replacement. The
serving maintenance scheduler still has to invoke the reuse path for real
occupied destinations and report assignments, training work and WAL.

In the verified real SISAP23 E1 workload, the serving maintainer used seven
fresh models and reused 53 occupied routers. Independent replay matches
each event to the expected level, assignment count and unchanged model
root and SHA-256. Existing destination entries are written into their
original buckets. Deeper levels keep their complete physical graph. The
60000-row fixture hashes the untouched deeper model, directory and its
posting-page range before and after the replacement.
