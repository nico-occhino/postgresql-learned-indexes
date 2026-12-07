# Native temporal DLI scaling diagnosis and export optimization

## Accepted 5.5M baseline

MetaCentrum job `25820777.pbs-m1.metacentrum.cz` ran the range exporter
at source revision `77284dea046b2375b698fa3a0f8ffb7df6f0532f`. Its two
checksum manifests and the 1,100-publication replay passed. Publication
1,100 took 8,446.17 seconds. Sampling, model fitting/export and clustering
accounted for 1,931.84 seconds, leaving 6,514.33 seconds without individual
timers. The accepted manifest records the observations.
[5.5M baseline](../../../native/dli/experiments/verified_temporal_level4.json)

The old exporter invokes the planner on every range request. It then starts
the payload traversal at the first eligible posting and continues through
the last one, even after it has filled the requested slice. At 5.5M rows,
55 chunks cause 302.5M eligible callback visits for copying the payload.
Including the initial metadata request and the count traversal in each
request gives 56 additional full logical count traversals over those
compaction sources. This is an inference from the code and fixed
no-deletion workload. At most five 768-dimensional slots fit on each
posting page, which gives a lower bound of 60.5M payload page visits or
122.1M visits including those count passes. Page visits can hit cache.
The original run has no physical-read or phase evidence to assign its
6,514 seconds to this loop alone.

The same job recorded 127.995 GiB sampled cgroup usage and a
memory-plus-swap limit diagnostic. Backend and client RSS peaks were
12.74 and 22.83 GiB measured separately. The archived job does not contain
the anonymous, cache, dirty-page or swap split. Neither the old Qdrant
results nor the PBS allocation establish a lower memory requirement for
an equivalent successful level-four event.
[Linux cgroup memory controller](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v1/memory.html)

## Transport and publication

Extension 0.5 adds `temporal_training_stream`. The client drives a
target-list value-per-call SRF using Psycopg single-row delivery. PostgreSQL
makes one payload traversal while hashing all eligible stored-halfvec
values in the old network byte order. It writes the selected rows to
a PostgreSQL-managed buffered temporary file and emits frames of at most
4 MiB. The complete result does not accumulate in backend memory.
The spool uses PostgreSQL's temporary-file lifecycle. The native count
traversals for the metadata handshake and stream plan still run to
check the source shape and geometry.

The sampled mode generates the original Torch permutation prefix,
passes sorted source ordinals to PostgreSQL, and reconstructs the sample
in the original Torch order in a little-endian mmap. The trainer then
runs the same normalization, spherical FAISS and MLP work. The training
record contains ordered sample bytes, ordinal order, complete
ordered-source and model digests. The legacy range path and one-pass
full mode remain selectable for controlled comparisons. At level four,
sample mode transfers 614.4 MB of vector payload versus 8,448 MB and
uses 614.4 MB of vector staging per side. These are calculated payload
sizes and exclude metadata, buffers and trainer allocations.

The client keeps the export and publication in one PostgreSQL transaction.
The backend uses the established heap then index lock order. The native
export reports the source generation, and the client verifies it against
the published generation. Validation rejects duplicate or out-of-range
sample ordinals and a short or inconsistent stream. The hash commits to
the complete ordered vector bytes, with record count and generation
checked separately.
[PostgreSQL C SRF API](https://www.postgresql.org/docs/18/xfunc-c.html)

Native timings separate maintenance lock acquisition, hierarchy lookup,
source count, model write/load, routing and collection, sealing with WAL,
directory/hierarchy construction and selector update. Python records
export transfer plus client staging, native-call and transaction-commit
time. The sampled stream records server traversal including native spool
writes. Range RPC timings include backend processing and transfer. Cgroup
and process snapshots at deep publication phase boundaries preserve
unavailable counters as null. The archived first run lacks these counters
and cannot be retrospectively apportioned.

## Fixed-source export comparison

The local fixture used 120,000 canonical SISAP23 rows. A real 50K
publication built the first learned level. The next 70K were buffered
without publishing a replacement. All exporters inspected that same
locked physical snapshot and trained the same 100,000-row sample. The
range arm used 10,000-row RPCs to exercise 12 repeated walks on the smaller
fixture. Two repetitions ran in reverse order on the same host. The table
includes the initial plan handshake and ordinal preparation, but excludes
FAISS and MLP training. This is a warm fixed-source comparison.

| Export mode | Median export wall time | Payload callback visits | Vector payload sent |
|---|---:|---:|---:|
| A0 bounded ranges | 2.249 s | 1,440,000 | 184.32 MB |
| A1 one-pass full | 0.770 s | 120,000 | 184.32 MB |
| A2 one-pass sample | 0.704 s | 120,000 | 153.60 MB |

All six runs matched the complete source digest, sample bytes in original
Torch order, and complete router bytes. Invalid ordinals were rejected.
The native query plan was `ProjectSet`, and stopping the stream at
`LIMIT 1` allowed another command in the same backend. Sampled export
took 68.7% less export wall time than ranges on this fixture. Its median
native spool/hash traversal was 0.207 s. This comparison has no measured
level-four walltime or memory delta.

## Optimized 300K and restore verification

The real optimized 300K E1 run independently passed 60 publications,
4,140 timed observations, 35 sampled plans and 14 exhaustive audits.
It trained seven routers and reused 53. Maintenance took 65.02 s
including commit, with 33.90 s for native routing and bucket collection
and 13.90 s for sealing with WAL. The final index was 4,226,580,480 bytes,
equal to the previous E1 control. Both runs use canonical vectors and
the same exact reference. The new run was a separate local execution,
so the 65.02 s versus 90.10 s difference is descriptive.

All seven fresh events had the same complete source and ordinal hashes
as the historical 300K E1 run. Six fresh router hashes matched. The
first event creates a router that is reused for the first ten
publications. A fresh-interpreter reproduction showed variation within
the **range** path itself, despite identical full-source, raw sample and
ordinal hashes. Both sample repetitions and a full-stream repetition
reproduced the historical range hash. The six locked 120K comparisons
were byte-identical. This distinguishes proven transport equivalence
from a global guarantee of byte-deterministic multithreaded training.
The individual training operation responsible for the 5K variation
remains unmeasured. The historical and optimized 300K archives returned
identical ordered ID lists for all 4,140 timed observations.

A clean-stop physical copy of the canonical 120K fixture preserved all
file hashes. The copy took 40.58 s on the local backing disk. The
restored 0.5 database reopened generation two and 70K buffered entries.
After upgrading the clone to 0.6, it passed the named top-30 SQL check,
accepted 5K more rows, and committed sampled publication three. A
second restart, using immediate shutdown to exercise WAL replay,
reproduced the selector, SQL results and page census.

## Deep publication profile

The 1M optimized pilot passed 200 publications, three exhaustive
top-30 checks and independent ledger replay. It trained 22 routers,
reused 178 and finished with 10K, 440K and 550K learned entries.
Ingest and maintenance took 757.30 s, and the final 16.77 GiB index
matched the earlier pilot's size. Backend RSS high-water was 3.14 GiB
in both executions to two decimal places. Python RSS high-water was
3.53 GiB in this execution and 4.72 GiB in the earlier one. These
separate local executions give descriptive RSS observations. Small
validation fixtures also used the same WSL host during the 1M pilot.

At the first level-three event the sampled exporter read 550,000
postings and shipped 100,000 halfvec values. The transport dropped from
844.8 MB to 153.6 MB of vector payload. The legacy and new deep router
and whole-source hashes matched, with the same page count and index
size at publication. The matched source order is important because
5.5M uses the same sampling mechanism with a larger sample.

| Level-three phase | Observed wall time |
|---|---:|
| Header, ordinal choice, transfer and client spool | 4.38 s |
| Backend payload traversal and spool, included in the row above | 1.98 s |
| Sample normalization and digest | 11.78 s |
| FAISS clustering | 87.16 s |
| MLP fit and model export | 10.20 s |
| Native routing and bucket collection | 60.62 s |
| Page sealing with WAL | 18.15 s |
| Transaction commit | 0.05 s |
| Full publication | 193.04 s |

The earlier range-based 1M pilot measured 176.68 s for this event in a
separate run. The deeper profile establishes byte and schedule agreement
and exposes where measured time went. It supplies no end-to-end speedup
claim. Clustering was the largest individual stage and native routing
and collection dominated the C portion. The native counters do not yet
separate inference from copies or Generic WAL generation from sealing.

Immediately after export the local WSL cgroup reported 20.53 GiB of
file charge and 0.65 GiB of anonymous charge, with less than 1 MiB
charged to swap. This was the WSL init scope, which can include other
processes, sampled at phase boundaries. The historical cluster run's
memory split remains unknown. Process status and I/O plus PostgreSQL
statistics are preserved in the local resource archive.

## Physical target reclamation

The final baseline publication trained a new router, replaced all source
levels, retained zero deeper levels and rotated to an empty buffer. It
appended 1,104,807 blocks. Those blocks contain the newest level's posting
chains, model and directory, the new hierarchy and buffer anchor. The
metapage is separate. This gives approximately 8.43 GiB rooted through
the newest publication and approximately 126 GiB outside it. The latter
is an allocation-ledger calculation for this complete replacement,
including superseded and potentially orphan pages. Generation one still
has a metapage fallback reference. The ledger cannot distinguish historical
commits from aborted allocation at the individual-block level, or
certify any of those blocks reusable. The current allocator recycles
none of them.

Physical reuse is feasible as a separate format milestone. Extension 0.6
implements the read-only mark traversal under the maintenance lock barrier.
It validates and follows the actual selector and the protected metapage
fallback, then walks the buffer, learned posting, model and directory
chains. It validates each component identity and rejects duplicate
physical block references. Blocks outside both graphs are unclassified,
and an allocation/retirement ledger is still needed to distinguish
uncommitted orphans from superseded pages. The SQL fixture reconciles
the categories with relation size, checks orphaned pages after rollback
and verifies the same census after immediate shutdown and recovery.

    SELECT dli_research.temporal_page_census('temporal_idx');

Start reuse with sealed posting pages. The current readers require
descending next-block links. Directory and hierarchy pages must also
sort after the roots they reference, and a buffer head must sort after
its anchor. Reserve recycled posting blocks in ascending order for the
existing tail-to-head writer, and keep new metadata and mutable pages
append-only in the first design. Preserve per-bucket posting order so
reuse cannot change future training ordinals. The allocator must record
reservations and releases under WAL protection, serialize allocation,
and handle aborted reservations without handing out the same block twice.

Retire pages only after selector commit and a reader barrier. Protect
reused router pages, retained deeper levels and roots reachable through
any permitted fallback. Older heap snapshots must still resolve all
required heap versions through the new hierarchy. Verify that property
with concurrent VACUUM and TID reuse. Interrupt the allocator before and
after marking, reservation, overwrite and selector commit. Recovery must
reopen every protected root and leave the free-space state consistent.
Neither the exporter nor the page census authorizes page reuse by itself.

The 125K restored fixture measured 60,156 main-fork blocks. Its active
graph and metapage accounted for 25,096 blocks. The initial fallback
protected 10,002 blocks, and 25,058 were outside both graphs. The page
census reproduced these counts after immediate restart. This is actual
page-level evidence for a fixture. The accepted 5.5M total above comes
from the allocation ledger because the old node-local database was
ephemeral.

A deterministic full E1 replay provides scale for the reclamation
design. One packed live posting copy at 10,120,191 rows has a roughly
15.44 GiB floor. The largest simultaneous old active population plus
private replacement is 14.3M postings at event 1,980, with a roughly
21.82 GiB floor. Those arithmetic floors exclude metadata, fallback
pages, fragmentation, and free pools. They show why physical reclamation
could change the storage envelope, while the measured 237.84 GiB packed
append-only projection remains the relevant starting point today.

## Reproduction

    bash native/lmi/tests/run_wsl.sh --learned --corruption
    ./.venv/Scripts/python.exe -m unittest discover -s tests -q
    bash native/dli/tests/run_trainer.sh "$runtime" "$python"

On a fresh disposable PostgreSQL 18.6 cluster with the overlay and the
pinned binary COPY input, the transport test is

    python -m native.dli.tests.training_export "$inputs/corpus.copy" --threads 4 --chunk-rows 10000

The canonical runners and their independent validators are

    bash native/dli/experiments/run_native300k.sh "$runtime" "$inputs" "$exact" "$warmup" "$new300k" "$python" --training-export sample
    python -m native.dli.experiments.validate_native300k "$new300k/output" "$exact"
    bash native/dli/experiments/run_native_resource_pilot.sh "$runtime" "$corpus" "$queries" "$new1m" "$python" --training-export sample
    python -m native.dli.experiments.validate_temporal_resource_pilot "$new1m/out" --expected-rows 1000000

The restore fixture used a fast stop and checked `pg_controldata` for
a shut-down state, with local WAL and no external tablespaces. It used
`cp -a --reflink=auto` into a new directory and compared file SHA-256
before starting that directory. This verifies the local clone boundary.
Cross-allocation continuation still needs a durable archive, storage
and restore-time measurements, and a validated input cursor and ledger.

## Full-scale decision

The export change passes its local correctness gates. Full submission
remains gated on instrumented optimized level-four measurements and a
persistent recovery drill. The accepted 5.5M scratch directory was
ephemeral. Take a supported clean-stop or physical backup before the
next level-four event, pin the input cursor, and replay A0 and A2 on
the same node if capacity and walltime allow. Measure swap and cache
pressure using both interval sampling and the publication markers.
The earlier 128 GiB limit diagnostic precludes treating 128 GiB as
validated headroom. The larger resource classes are planning scenarios
until there is measured evidence.

[Machine-readable scaling evidence](../../../native/dli/experiments/verified_temporal_scaling.json)

## Opt-in posting reclamation

The transport and census measurements in this report are the 0.5 and 0.6 controls. Extension 0.7 adds an opt-in sealed posting-page recycler. Its correctness proof and separate allocator measurements are in the reclamation ADR.
[Reclamation ADR](DLI_POSTING_RECLAMATION.md)
