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
