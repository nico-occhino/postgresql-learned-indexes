# Temporal 10M resource plan

The arithmetic replay starts empty, with ordered inserts and no deletions,
buffer capacity 5,000, arity 10, and a drain every time the buffer fills. It
leaves 191 points buffered at 10,120,191. Figures below are planning counts,
before real posting writes, contention, failures or retention of MVCC versions.

| Quantity | E1 | E1R |
|---|---:|---:|
| Publications | 2,024 | 2,024 |
| Empty destination training calls | 206 | 206 |
| Occupied destination training calls | 0 | 1,818 |
| Router assignments | 33,180,000 | 145,750,000 |
| Cumulative selected training samples | 2,565,000 | 68,445,000 |

The level 4 publication uses 10,000 buckets and plans to sample 400,000
vectors. A 128-hidden-unit, 768-dimensional model fits the old single-model
byte limit at this fanout. The training labels, batches, native posting layout,
selection costs and simultaneous generations still need scaling measurements.
The number of publications dominates the need to measure lock, WAL and cleanup
overheads at 300K and 1M.

## Measured single-level reference

Job 25794264 completed in 10:19:53. The one-level whole-index drain took
4:37:27.6, generated a 14.97 GiB WAL LSN delta and finished with a 15.46 GiB
index. The final database used 47.01 GiB. The archive does not contain the
peak temporary space occupancy during index replacement.

PBS memory accounting reached 128 GiB. The measured SQL backend high-water
RSS was about 27.36 GiB, and the job averaged about 1.06 CPUs with serial
index builds and scans. These measurements describe the reference job's
resource envelope. The temporal pilot must measure total memory and
transient space during live selective publications before reserving the
full-scale allocation. [Reference evidence](DLI_10M_RESULTS.md)

## Projection from actual 300K E1

The 60-publication local run wrote 2,275,000 learned posting entries and
300,000 buffer entries. At halfvec(768), a posting occupies 1,542 payload
bytes and a page packs up to five entries. Packed posting pages predict
3.93 GiB, close to the 3.94 GiB measured index size. The difference covers
page rounding and directory, model and buffer metadata.

The corresponding exact schedule for 10,120,191 inputs assigns 33,180,000
entries and writes 145,750,000 learned slots plus 10,120,191 initial
buffer slots. With the current append-only format these consume about
237.84 GiB before directories, models, heap, WAL or scratch copies.
Cumulative maintenance WAL scaled by the observed 300K bytes per written
entry is approximately 214 GiB. This is a projection for WAL generated
over the run, with local retention governed by checkpointing. These
figures reject the previous 200 GiB scratch request for this implementation.
The final live populations, before post-ingest mutations, are 0, 220,000,
4,400,000 and 5,500,000 in learned levels, plus 191 buffered.

## Measured 1M local E1 resource pilot

The pilot used the first 1,000,000 canonical SISAP23 vectors, the same
5K buffer and arity 10, and bounded 100K-row training exports. It finished
200 publications in 650.73 seconds including ingestion and maintenance,
with 22 router trainings, 178 occupied-level reuses and 9.97M learned
postings written. The final three learned levels held 10K, 440K and 550K.
Independent archive replay checked every publication and router identity.
Three exhaustive native scans matched exact sequential SQL in ordered
top-30 IDs and used the named temporal index.

| Pilot measurement | Observed |
|---|---:|
| Final index | 16.77 GiB |
| Cumulative maintenance WAL | 14.67 GiB |
| Highest sampled working-directory disk usage | 22.35 GiB |
| SQL backend high-water RSS during ingestion and maintenance | 3.14 GiB |
| Client process high-water RSS | 4.72 GiB |
| First level-three publication under maintenance locks | 176.68 s |
| Its FAISS clustering | 88.20 s |

The level-three publication trained 1,000 buckets from a 100K sample of
550K postings. The backend and client RSS peaks are separate,
and the scratch samples are spaced about 20 seconds apart. Neither
provides a total-memory or instantaneous disk ceiling on a compute node.
[1M manifest](../../native/dli/experiments/verified_native1m_resource.json)

## Remaining full-run gates

The first level-four publication is event 1,100. It trains 10,000 buckets
from a planned 400K sample and assigns 5.5M live vectors. The source
matrix is 8.448 GB. A single bytea would exceed PostgreSQL's allocation
limit. At the pilot's range size this requires 55 export chunks, each
currently traversing the locked source graph. The transport passed at
550K rows. Measure level four directly before reserving walltime or
memory. The 1M result precludes a linear walltime estimate from 300K.

Retired pages remain in the append-only relation. The approximately
238 GiB posting-only estimate excludes the heap, corpus copy, WAL
retention, model directories, and temporary files. A 400 GiB node-local
SSD is a candidate for preflight. Measure filesystem and cgroup high
water marks, time under publication locks, and recoverable checkpoint
boundaries. Demonstrate a conservative stop-before-full bound, or add
safe reclamation and prove it with WAL and old-snapshot tests.

Replaying just the first 1,100 publications gives a packed posting floor
of 144,179,200,000 bytes (134.28 GiB). On November 21 the local Ubuntu
virtual disk reported more logical free space than its Windows host.
The Ubuntu distribution was confirmed to live on C:, which reported
about 145.16 GiB free. The experiment would also need the incoming and
live heaps, the binary COPY staging file, and transient WAL. A full
local level-four rehearsal would exceed the backing disk.

The MetaCentrum login host reported Python 3.13.5. The inspected local
wheel closure uses CPython 3.12, so the preflight must supply a matching
interpreter or rebuild and verify the closure for the chosen runtime.
The earlier container and base PostgreSQL archive remain available.

The portable interpreter and pinned PostgreSQL/pgvector runtime passed
the 15K compute-node preflight. The full-size reservation remains gated
on verified level-four measurements and a measured scratch and recovery
envelope. Keep the accepted single-level job and its archive separate.

## First level-four rehearsal command

The resource pilot keeps its one-million-row default. Supply the following
options on a node with suitable scratch to follow the faithful source-order
E1 schedule through its first level-four publication.

    bash native/dli/experiments/run_native_resource_pilot.sh \
      "$runtime" "$canonical_corpus" "$pinned_queries" "$new_run" "$python" \
      --rows 5500000 --scratch-reserve-gib 32

The initial filesystem check includes the packed posting floor, one
binary COPY file, and the payload of both heaps. The reserve is an
operator-supplied threshold checked again at publication boundaries.
It cannot bound instantaneous scratch use during a single publication.
Keep independent filesystem and cgroup samples for that event. The
output retains exact and named plans, publication records, and per-event
filesystem and backend RSS evidence under an artifact checksum manifest.

On MetaCentrum, `run_temporal_level4.pbs` reuses the validated runtime
and wheel inputs from the 15K compute preflight. It requests 8 CPUs,
128 GiB RAM, 400 GiB local SSD, and 12 hours. It records 10-second
filesystem and available job cgroup samples, then independently replays
every publication and verifies the archived exhaustive score order.
This request bounds the rehearsal allocation and does not project
10M runtime. No 10.12M temporal submission is authorized by this result
alone.

PBS accepted the bounded rehearsal as job 25820777. Its
[submission manifest](../../native/dli/experiments/metacentrum_temporal_level4_submission.json)
pins the deployed commit, deployment checksum, and resource request.
The full campaign remains gated on independently verified level-four
output and a measured scratch and recovery envelope.

Once PBS reports a successful final state, retrieve the archived files
and final accounting into a new local directory. Run the archive check
against the original submission record.

    qstat -xf -F json 25820777.pbs-m1.metacentrum.cz > pbs-final.json
    python -m native.dli.experiments.validate_temporal_level4_archive \
      "$archive" native/dli/experiments/metacentrum_temporal_level4_submission.json \
      pbs-final.json > verified_level4.json

The verifier checks the final PBS state, completion marker, staged revision,
and both checksum manifests. It replays the publication ledger locally,
compares the replay with compute-node validation, and extracts observed
filesystem and cgroup samples separately from PBS accounting. The verified
manifest provides measurements for the full-scale decision.
