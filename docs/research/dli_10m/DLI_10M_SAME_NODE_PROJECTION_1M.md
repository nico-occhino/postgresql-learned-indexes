# 10.12M same-node resource decision from the completed 1M series

**Hold under the 40 h admission gate.** With 20% contingency, the projection
is **42.90 h** using final rates and **48.38 h** under the late-window stress
case. Both cases precede any new benchmark data. This applies the
[48 h walltime amendment](DLI_10M_SAME_NODE_AMENDMENT_2026-11-27.md)
without changing the scientific protocol or submitting a job.

## Measured inputs and modeled phases

All 21 accepted Insert-only snapshots from six jobs are bound to the
analysis SHA-256
8b061aefa6ffd96f0a7abcb14a3694890c416391ede701d2d5536e6fbd4cd413.
The last 45K maintenance intervals at 1M were 2.508 s IVFFlat, 227.408 s
default HNSW and 77.295 s smaller HNSW. Over the last three snapshots
the maxima were 2.544, 251.670 and 82.955 s. Use those rates as
heap-load and append-build proxies, scaled by target rows. The HNSW
rate has an explicit log-population multiplier of 1.1675. It is
an extrapolation of online insertion costs to a bulk-build workload.
Actual graph spill and peak memory may shift it in either direction.

| Phase | Final-rate h | Stress h |
|---|---:|---:|
| E1 ingestion and non-exact sweep | 5.20 | 5.20 |
| Four exact control audits | 0.75 | 0.75 |
| IVFFlat training | 0.49 | 0.49 |
| IVFFlat heap load, assignment and writes | 4.99 | 5.06 |
| Default HNSW heap load and build | 16.59 | 18.36 |
| Small HNSW heap load and build | 5.64 | 6.05 |
| IVFFlat control sweep | 1.08 | 3.38 |
| HNSW control sweeps | 0.03 | 0.03 |
| Stage, validation and archive allowance | 1.00 | 1.00 |
| **Subtotal** | **35.75** | **40.31** |
| **With 20% contingency** | **42.90** | **48.38** |

The E1 phase uses the slower previous 10.12M ingestion and the measured
723 s non-exact quality phase on haldan11. The previous exact phase
was 678 s. Charge it once per arm's copy. The stage/validation allowance
is a one-hour planning assumption.

The 100-list 100K R3 initial IVFFlat build took 3.461 s. The separate
local 548-list 50K build took 13.230 s. pgvector 0.8.7 samples
max(10,000, 50 × lists) subject to available rows. At 3,182 lists it
samples 159,100 rows. Scaling both **whole-build** times by sample count
times list count gives training proxies of 0.487 h and 0.124 h. Use
the larger proxy. Both include work beyond training in the anchors,
and clustering convergence and pruning are unmeasured at scale.
The dense float32 lower-bound array alone takes 1.886 GiB. IVFFlat
assignment/write time scales the measured 100-list append interval by
rows and by the list count ratio. This models assignment cost with
fixed per-distance throughput and conservatively scales other append work.

For the 288-query control sweeps, use the last measured per-setting
mean on the 1M snapshot, one warm and one timed traversal. Extend
larger controls linearly from the largest measured effort. IVFFlat's
central proxy scales by physical population per list relative to 1M,
and the stress proxy keeps its 1M per-probe cost. HNSW's control time
uses the log multiplier. These are planning scenarios. They give
neither hardware-independent timings nor strict bounds.

Linear index footprint estimates are 37.62 GiB E1, 15.45 GiB IVFFlat
and 19.15–19.18 GiB for HNSW. Sequential arms reduce simultaneous
disk occupancy. Prior E1 work-directory and cgroup peaks were
104.7 GiB and 124.7 GiB. Those historical peaks do not bound the
10M pgvector builds against 400 GiB scratch and 192 GiB RAM.
Any change to this resource decision needs the author's review.

[Machine-readable projection](../../../native/dli/experiments/dli_10m_same_node_projection_1m.json)
· [Projection code](../../../native/dli/experiments/project_dli_10m_same_node.py)
