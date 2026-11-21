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

There is no approved new 10M resource reservation. Before submission, measure
at 1M the training, page/WAL/temp growth, orphan reclamation, write-blocking
duration and steady-space growth. Include the original full run's 128 GiB
scheduler ceiling as observed evidence. Choose walltime and SSD only after
measuring these costs. Validate checkpointed resumption if a single job cannot
fit. Inspect the existing job before consuming another allocation.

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

The first level-four publication is event 1,100 and includes 5.5M
source vectors. Materializing the entire raw training export asks for
8.448 GB, exceeding PostgreSQL's roughly 1 GiB single-varlena allocation
limit. The 1M pilot reaches a 550K-vector level-three training source
(844.8 MB). It can measure the level-three execution, memory and write
path. Extension 0.3 provides a range export that bounds each message
and spools the source on local scratch. The first client check proved
byte-identical input, sampling and trained model output on a 5K fixture.
Each range still traverses the locked source graph. Deep range export
and level-four training need scale measurements. A safe reclamation
mechanism or a lossless checkpointed space strategy must be measured
before committing node-local storage.
The 300K elapsed time is insufficient to project the deeper CPU and lock
costs. [300K E1 manifest](../../native/dli/experiments/verified_temporal300k_e1.json)
