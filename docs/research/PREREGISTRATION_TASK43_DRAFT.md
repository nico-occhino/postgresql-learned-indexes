# PostgreSQL Task 4.3 counterpart — draft

2 December 2026. **Draft only; not frozen.** Shared reference: Qdrant A10_TASK43_DRAFT.md at f4a5d2782. Results freeze is approximately 10 January 2027. One SISAP23 LAION 1M corpus and seed 20261201 support conclusions only for the tested conditions.

## Filtering

Use the same deterministic integer payload hash(id) mod 10,000 and thresholds for selectivities 1, 0.3, 0.1, 0.03, 0.01 and 0.003. The precise hash algorithm and seed must be pinned jointly before freeze. Run W1 and W2, 21 snapshots, using the same ordered updates and queries. Filtered G1 gold is exact top-30 on each engine's stored representation with cutoff ties and k_eff=min(30, matches). Record actual selectivity and empty or underfilled cases. Use a scalar payload index for all arms.

Compare E1 and DLI-best against pgvector IVFFlat and HNSW, with iterative scans and exact planner-selected paths recorded. PostgreSQL has no direct S-LMI/4 equivalent in this plan: IVFFlat is a distinct fixed-centroid baseline. Native DLI's fixed candidate budget and post-filter underfill require an explicitly implemented and tested iterative expansion policy, or it must be reported as a fixed-budget arm; do not imply it already exists. Count all scored vectors, recall, underfill, plan choice, expansions, fallbacks and within-node latency. Establish exhaustive filtered recall and plan gates before interpreting results. Compare W@0.90 with paired bootstrap and report unbracketed and upper-bound cases; predeclare family sizes after arm parity is agreed.

The correlated exploratory family uses the shared spherical k-means k=100, seed 20261211 fitted at batch 0, fixed random cluster order and cumulative cluster-size rule for 0.1 and 0.01 on W1. Pin training, order, update assignment and actual selectivity before freeze. Descriptive only.

## Memory

Use the final W1 snapshot; build each arm under 96 GiB and measure its physical index and heap, backend base and shared_buffers. Set shared_buffers, work_mem and maintenance_work_mem identically and pin values before evaluation; shared_buffers is charged inside the job cap. Measure process and page-cache cgroup usage, faults and summed PostgreSQL process read_bytes, with cold eviction and warm passes defined and validated. Keep the arm's full-memory matched-recall search point fixed. Use B + {1, 0.5, 0.25} F only if the resulting cap exceeds fixed anonymous memory plus safe operating headroom; otherwise revise the grid before data and state the effective floor. On cgroup-v1 hosts memory plus swap may be the enforced limit: verify enforcement and record swap. Report p50/p95, recall, eviction method and cache effects descriptively. A failed enforcement gate stops the study.

## Distribution

PostgreSQL partitioning alone is local and is not distributed scale. A research coordinator across independent PostgreSQL instances could fan out, merge local top-30 with a deterministic ID tie-break, and sum per-shard scores, but requires validated accounting, identity, snapshots and network timing; it is not PostgreSQL native distributed execution. Citus support for this custom access method and its counters is unverified. Recommend leaving multi-node PostgreSQL results out of the freeze unless an independently approved two-node feasibility gate proves the design by 14 December; never label local partitioning as multi-node. If used, define common shard hash, global exact gold, one-node baseline with the same coordinator, placement, consistency and failure handling before freeze.

## Engineering and indicative schedule

These are planning estimates, not measured runtimes or authorization to submit. All non-memory-evaluation jobs request at most 8 CPUs, 96 GiB and 24 hours; split full-prefix windows if projections exceed 24 hours. Filtering needs payload and gold generation, DLI expansion or declared fixed-budget behavior, pgvector plan instrumentation, correctness fixtures and a 100K rehearsal: approximately 5–10 engineering days. A starting envelope is eight arm/workload jobs, each up to 24 h, with additional windows after measured projections; correlated passes add cost. Memory needs three or four build jobs plus three evaluation caps per arm, each up to 24 h; cap feasibility and required memory must first be measured. No defensible narrower walltimes are yet available. Multi-node requires a 2-node feasibility job up to 24 h and, only if accepted, separately projected scale jobs; node-level requests remain within the stated limits.

By 14 December target the filter and memory feasibility gates; by 22 December finish approved runs if queue and engineering permit; reserve time through early January for archive checks, independent analysis and revisions. Prioritize filters and existing accepted studies. Defer distributed PostgreSQL if the gate or reliable per-shard counters are not ready. This schedule cannot guarantee completion.
