# Exploratory C-CLI native integration

C-CLI implements shared-spec Addendum C1, read from Qdrant commit
`3e601a0948a03f5e18dea642e06c57ac754928e4`, SHA-256
`9bd7bec3e3677160fd874ebe4507260fb5282be324a6ec3be185eb8fae259642`.
The separate Qdrant C-CLI pilot selected `b_max = 500` at
`73ea462f8f213964e7304e5c082bf03423bcbce1`, §9. This is the
replication capacity for all three arms. Fixed fixture capacities
only apply to local correctness tests.

## Model and publication

CLC1 has a 16-byte little-endian header containing magic `CLC1`,
dimensions, a zero hidden width and output count. Row-major
Float32 unit centroids follow, in stable directory order.
The native decoder checks dimensions, exact byte length,
finite coordinates and squared length within 1e-5 of one.
The generation manifest binds the model digest, output map and
posting anchors. Its existing WAL and transactional selector
publish the complete generation. Publishing into an existing
index cannot change the routing kind.

Native inference takes the dot product against the same
normalized halfvec router input used by the CLI engine.
The sorted stable-ID directory provides the lower-ID tie rule
for insertion and ordered bucket ranking. The final stored
halfvec cosine score, MVCC visibility, candidate budget and
ordinary SQL lifecycle remain those of the native CLI AM.
Zero live occupancy is handled in the same native compaction
step. CLC1 compaction copies surviving centroid rows and
preserves the stable-ID high-water mark.

Spherical k-means initializes CLC1. Splits replace the parent
centroid and add children. Growth-triggered DEDRIFT replaces
rows by selected stable IDs and appends extra centers. There
is no entropy trigger, replay or fine-tuning. Native publication
still reassigns affected rows and preserves untouched assignments.
The replication manifest and paired analyzer carry C-CLI as
exploratory, with its own capacity slot.

## Verification on PostgreSQL 18.6 under WSL

- G1 passed three C-CLI cases. These check split replacement,
  growth-driven DEDRIFT replacement order, ties and model validation.
- G2 passed named SQL, snapshot-visible membership, HOT, rollback,
  VACUUM and TID reuse with CLC1. A separate growth fixture
  advanced from two prior buckets to a 21-bucket census. The
  trainer selected DEDRIFT, published generation 3, reset the
  growth baseline and passed affected argmax, untouched rows
  and the independent exact SQL check. Native SQL also rejected
  a non-unit CLC1 payload.
- G3 passed the selector crash checks, torn-state rejection,
  and never-crashed twin. Generation, directory, centroid bytes
  and posting digests matched byte for byte. Evidence SHA-256
  `b6ae1ee119bbe8691c239a4d774ff8c3eb2a0a6fcaddf5ea0ff959d85af00746`.
- G6 passed all nine W1/W3/delete batch checks and all three
  restart checks with the real native centroid AM. The fixture
  W1/W3 capacity was 1,000 and has no selection meaning.
- The three-arm synthetic replication driver passed 144 search
  records and nine Float64 audits. Both paired analyses ran
  10,000 resamples. Native learned and corruption regression
  with the existing MLP DEDRIFT fixture passed 44 checkpoints.

```sh
python -m native.cli.tests.centroid_known
CLI_CENTROID_NATIVE=1 CLI_CENTROID_TEST_PYTHON="$PINNED_PYTHON" \
  bash native/lmi/tests/run_wsl.sh --cli-storage
CLI_CENTROID_NATIVE=1 CLI_SMOKE_PYTHON="$PINNED_PYTHON" \
  bash native/lmi/tests/run_wsl.sh --cli-storage
CLI_REPLICATION_TEST_PYTHON="$PINNED_PYTHON" CLI_DEDRIFT_PYTHON="$PINNED_PYTHON" \
  bash native/lmi/tests/run_wsl.sh --learned --corruption
```

The G6 command additionally uses the pinned
`CLI_SMOKE_PREFIXES`, `CLI_SMOKE_CORPUS` and `CLI_SMOKE_OUT`.
The final MLP regression uses an output path in
`CLI_DEDRIFT_OUT`. These fixtures collect correctness evidence
and do not estimate benchmark recall or performance.
