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
[1M manifest](../../../native/dli/experiments/verified_native1m_resource.json)

## Verified first level-four publication

Job 25820777 ran on vinca1 for 3:18:32 and exited 0. Both checksum
manifests passed on MetaCentrum and the transferred archive passed the
local verifier. It replayed 1,100 committed publications and three
exhaustive comparisons against sequential SQL. All ordered top-30 IDs
matched. The final generation was 1,101, with 5.5M entries in level four
and an empty buffer. The three named EXPLAIN ANALYZE scans ran in 8.59–8.92
seconds each on this node. The exact plan was collected without ANALYZE.
These checks establish exhaustive scoring agreement on three queries.
[Verified manifest](../../../native/dli/experiments/verified_temporal_level4.json)

| Measurement | Observed |
|---|---:|
| Ingestion and maintenance | 3:06:25 |
| Final index | 134.47 GiB |
| Maximum sampled working directory | 181.00 GiB |
| Cumulative maintenance WAL generated | 121.38 GiB |
| Last publication | 2:20:46 |
| Last publication index growth | 8.44 GiB |
| Last publication WAL generated | 8.09 GiB |
| Maximum sampled job-cgroup usage | 127.995 GiB |
| SQL backend / Python process RSS high-water marks | 12.74 / 22.83 GiB |

Publication 1,100 trained a 10,000-bucket router on 400,000 sampled
vectors and assigned 5.5M postings. The client exported the 8.448 GB
source in 55 chunks of up to 100,000 rows. Sampling took 5.44 s, FAISS
clustering 1,753.50 s and model fitting and export 172.89 s. The other
6,514.33 s cover the untimed stages together. Each range export currently
revisits the locked source graph. Native routing, page writes and WAL also
contribute during this transaction. The run did not time them separately.
This event accounted for 75.5% of ingestion and maintenance elapsed time.
Maintenance held the publication locks from the initial export until
commit, with no concurrent writer latency measurement.

PBS recorded 128 GiB and a Cgroup memsw limit exceeded diagnostic.
472 of 1,179 samples were at or above 95% of 128 GiB. The cgroup sample
is a job-wide memory charge that can include file cache. The diagnostic
concerns the combined memory and swap limit. This run captured neither
the anonymous/cache split nor the combined charge history. The two
process RSS high-water marks are separate observations.
[Linux cgroup v1 memory documentation](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v1/memory.html)

## Full-run planning

The deterministic E1 replay has 924 further publications through
10,120,191 rows. They use levels one through three and retain the
5.5M-entry level four. Combining the observed per-level training/reuse
means with those remaining event counts gives about 38 minutes of
additional maintenance as a planning scenario. It excludes later
ingestion, exact references, query sweeps, and any cache or I/O changes
as the database grows. It supplies no end-to-end walltime bound.

The full packed posting floor is 237.84 GiB. Adding the incremental
posting floor and the payload of the extra two heaps and one COPY file
to the 181 GiB sampled peak gives about 304 GiB as a first scratch
estimate for the E1 build. That estimate carries forward observed peak
overhead and leaves transient WAL, page rounding, exact-query scratch,
and recovery headroom uncertain. A 400 GiB SSD class is plausible if the
job verifies usable free space and stages a bounded reserve. The sampler
cannot prove the instantaneous high-water mark.

The 5.5M correctness gate passed. The existing 128 GiB memory class
offers insufficient demonstrated margin for the full run. The next
allocation should use a larger memory class and record cgroup cache,
anonymous memory, combined memory/swap pressure, and per-phase timing.
Verify a checkpoint-based retry before a full submission. Page retirement
remains append-only, and the latest-stage database would need separate
persistent storage to resume in a different PBS allocation.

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
[submission manifest](../../../native/dli/experiments/metacentrum_temporal_level4_submission.json)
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

The optimization preserves the canonical schedule and makes one payload
traversal, exporting only the selected 400K vectors at level four. The
128 GiB reference encountered memory-plus-swap pressure. The 192 and
256 GiB classes provide wider prospective margins but have no matched
optimized level-four measurement. Reserve selection must account
for cache, dirty pages, native construction memory, exact query scratch,
and the checkpoint footprint. The allocator still appends replacement
pages. The [scaling report](../architecture/DLI_SCALING_OPTIMIZATION.md) documents the
page census, measured A/B isolation, and recovery limits.

## Opt-in posting reclamation

A 0.7 level-four rehearsal can select the posting recycler using DLI_LEVEL4_ALLOCATOR=recycle. Keep the same E1 algorithm and exact reference. The original 128 GiB memory limit experience still applies to allocation planning until a matched optimized run measures anonymous memory, cache, swap, and native work.
[Reclamation ADR](../architecture/DLI_POSTING_RECLAMATION.md)

Replaying the geometric schedule with a five-slot physical page, an
eligible stock credited after each commit, and append-only input buffer
pages gives 25.17 GiB of packed posting allocations through 5.5M and
37.25 GiB through 10.12M. The respective append-only floors are
134.28 and 237.84 GiB. These are posting-only arithmetic estimates.
They exclude page rounding across buckets, model and directory pages,
PostgreSQL catalog storage, WAL retention, the heaps, scratch inputs and
recovery copies. The 0.7 allocator gives no independent memory guarantee.

The 5.5M job script selects the arm through `DLI_LEVEL4_ALLOCATOR`.
Stage the 0.7 release binary, the immutable source revision, the pinned
runtime and inputs, and the deployment SHA manifest. Use a new job
name and a new archive directory. Override the legacy resource
request when staging the next job. A 192 GiB memory class with 400 GiB
node-local SSD is a planning candidate until the optimized run can
measure the real envelope. Preserve the peak and combined-memory
diagnostic and collect the per-phase cgroup and PostgreSQL counters.
A clean local 125K restore passes. A durable checkpoint restored in a
different PBS allocation remains a separate gate.

If staged on node-local scratch, four raw Float16 payloads at 10.12M
represent about 57.91 GiB. They cover the canonical source, the COPY
stream, and the incoming and live heaps before page and tuple
overhead. Adding the recycling posting floor gives about 95.16 GiB of
planned components. This arithmetic has no heap/index metadata, WAL,
query temporary files, or checkpoint reserve. The 400 GiB node-local
SSD planning request remains deliberately larger while those peaks
remain unmeasured at level four.

## Conditional temporal 10.12M run

The temporal runner now accepts complete 5K publication boundaries through
5.5M rows or the pinned 10,120,191-row corpus. Its deterministic policy replay
for the full corpus contains 2,024 complete publications, 206 training events
and 1,818 model-reuse events. It ends with learned-level populations
`[0, 220000, 4400000, 5500000]`; the remaining 191 vectors stay in the mutable
buffer. The runner inserts and verifies those 191 rows after the last complete
publication and records relation size after the tail insert. These are
schedule facts, not measurements from a PostgreSQL 10M execution.

The 5.5M resource and correctness gate completed successfully as PBS job
`25828252.pbs-m1.metacentrum.cz` on `zenon25`. PBS recorded Exit 0,
4:10:20 wall time, 4:57:30 CPU time, and 100,312,804 KiB memory. The
independent archive replay verified all 1,100 publications and three
exhaustive SQL score-order audits with zero tie permutations. Its 1,484
resource samples observed a 100,884,074,496-byte cgroup peak and a
73,267,593,216-byte working-directory peak. The gate accepted those values
under its 153 GiB memory and 80 GiB sampled free-scratch thresholds. The
sampled free-space number is filesystem-level evidence, not a per-job quota
measurement. [Submission record](../../../native/dli/experiments/metacentrum_temporal_reclamation_level4_submission.json)

The dependent full run `25828450.pbs-m1.metacentrum.cz` then ran on
`alfrid2` and reached all 10,120,191 input rows. PBS recorded state F,
Exit 2, 3:00:31 wall time, 4:03:52 CPU time, and 131,330,448 KiB memory
(about 125.25 GiB). The driver wrote a successful internal validation
summary, 2,024 committed publication records, the expected 191-row final
buffer, and three exhaustive SQL audits. The full archive's
`DRIVER.SHA256` manifest verified locally. The independent replay then
verified all 2,024 publication records and all three exact score orders,
with zero tie permutations and largest level 4.

Exit 2 came from the post-run shell wrapper, after PostgreSQL had shut down:
the independent validator's CLI accepted only row counts divisible by 5,000,
while the canonical corpus has a legitimate 191-row tail
(`10,120,191 = 2,024 × 5,000 + 191`). It rejected the expected-row argument
before replay began, leaving the archived `independent-validation.json`
empty and the PBS archive with a `FAILED` marker instead of `COMPLETE`.
This is a validator-interface defect, not evidence of an index crash or a
failed DLI publication. The local validator now explicitly accepts only the
5,000-row boundaries or this pinned full-corpus size, and accepts the PBS
archive's `DRIVER.SHA256` manifest name. The corrected command passed the
independent replay on the preserved archive. The remote marker and PBS exit
status remain unchanged; the PBS job itself was not rerun.

| Full-run observation | Measured |
|---|---:|
| Rows / committed publications | 10,120,191 / 2,024 |
| Training / model-reuse events | 206 / 1,818 |
| Learned postings written | 145,750,000 |
| Insert and maintenance elapsed time | 10,132.58 s |
| Final index / observed index peak | 40,183,824,384 B |
| Cumulative maintenance WAL LSN delta | 230,254,256,992 B |
| Backend / client high-water RSS | 13,367,572 / 18,536,644 KiB |
| Maximum sampled working-directory allocation | 112,674,074,624 B |

The 1,075 periodic samples recorded a peak cgroup charge of
132,594,147,328 bytes (123.49 GiB). The final page census reports 835,400 reusable pages,
2,028,519 active posting pages, 861 active model pages, 40 active buffer
pages, 23 directory pages, one hierarchy page, zero pending retired pages,
and 2,039,405 unclassified unreachable pages. Unclassified pages are not
counted as reclaimable. No physical truncation or operating-system space
return was attempted.

The corpus SHA-256 is
`f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5`.
The deployment manifest SHA-256 is
`dc19e174b9ff0a0eda87feb76815b3cdde69e0ed9c047c905a4d4a21a3b15e24`.
The run's source revision was
`c31eb20a002eab6eb247997b05c95052d416c77c`. The tracked
[verified result manifest](../../../native/dli/experiments/verified_temporal_full10m_reclamation.json)
separates PBS status, driver status, and local replay status. Raw archives,
corpora, and logs remain excluded from Git.

This establishes successful full-corpus temporal ingestion, publication,
recycling, and the recorded exhaustive audits for this execution, subject to
the post-run packaging defect. It is not the requested static 10M
matched-recall comparison, does not compare against Qdrant, IVFFlat or HNSW,
and does not measure query recall or latency. It also does not establish crash
recovery across a node failure or a portable checkpoint for continuing this
database in a new PBS allocation. The final PBS resource record shows 125.25
GiB accounting memory under a 192 GiB request; periodic cgroup/resource
samples and filesystem-wide free space do not bound instantaneous per-job
scratch use or prove allocator/recovery behavior at every point. The PBS
Exit 2 must remain visible in reports even though local replay of the driver
artifacts passed.

The wrapper already passes the requested row count and validates against the
driver manifest in node-local scratch. The validator fix therefore needs a
new source archive and deployment manifest. Local replay passes with the
original driver manifest copied as DRIVER.SHA256. A fresh PBS run will
exercise the original invocation, archive packaging, and completion marker.

The next reclamation investigation should classify the 2,039,405 unreachable
pages by owner and generation before considering further reuse. Full-scale
crash recovery and matched-recall query measurements remain separate
experiments.

## Corrected full-scale retry

MetaCentrum accepted job 25840511.pbs-m1.metacentrum.cz on 2026-11-22.
The scheduler showed state Q in q_1d. The job uses the same 8 CPUs,
192 GiB RAM, 400 GiB node-local SSD and 24-hour limit. The stage preserves
the prior executable, SQL extension, runtime, query input and corpus.
Revision 1865196 contains the validator change. All 16 offline tests passed.
On MetaCentrum, the staged revision passed the 5.5M startup gate and replayed
the original full archive. The retry subsequently completed successfully. Its measured result is recorded below.

### Retry result

Job 25840511 completed on alfrid2 with PBS Exit 0. Wall time was 5:11:23, CPU time was 14:23:27 and PBS memory accounting was 124,612,608 KiB (about 118.84 GiB). The output contains COMPLETE, and both driver and outer artifact checksum manifests verify. Local independent replay passed all 2,024 publications and three exact ordered score audits with zero tie permutations. The run inserted and maintained all 10,120,191 halfvec vectors, with 206 trainings and 1,818 router reuses.

The driver recorded 17970.91 seconds for insertion and maintenance, final index size 40,183,824,384 bytes, maintenance WAL 230,254,306,072 bytes, backend peak RSS 13,373,832 KiB, and client peak RSS 18,133,592 KiB. Across 1,854 periodic samples, working-directory allocation peaked at 109,874,647,040 bytes and cgroup memory at 125,695,717,376 bytes. These are sampled resource observations.

The prior attempt remains recorded as PBS Exit 2 from validator argument parsing. This successful retry confirms the correction through the PBS wrapper and archive completion path. This is a temporal DLI lifecycle/resource experiment, not a static ANN recall/latency comparison.
