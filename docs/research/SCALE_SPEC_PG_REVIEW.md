# PostgreSQL feasibility review for Q10 and Q11

28 November 2026. This is an engineering recommendation for a shared
draft. It neither freezes the design nor releases a benchmark job.

Reviewed Qdrant `research/dli/uniform/SCALE_SHARED_SPEC.md` at
`5850fdbd44a1eb19ba61728e04b0cd19a07e7b84`, SHA-256
`b7505f4b3ed41969cdc16176b7f0b9d0a88c590e05671b55043e3200fc7824b2`.
The [line-by-line review](SCALE_SPEC_REVIEW.md) carries the measured P0
evidence, proposed memory settings, telemetry amendments and membership
hashes. Qdrant's draft now proposes a single-node four-shard minimum
under §2.6.

## Q10. Keep the memory control outside PostgreSQL

`shared_buffers` is a fixed server cache allocation in each run.
It changes PostgreSQL buffer retention and is only one part of
resident memory. The PBS/cgroup limit controls charged memory across
the job, including shared memory, process-private memory and page
cache. Keep `shared_buffers=512MB`, `work_mem=16MB`,
`maintenance_work_mem=512MB` and `effective_cache_size=2GB` fixed
in the main experiment. A shared-buffer sweep is a separate study.

The 8 GiB PostgreSQL diagnostic demonstrated an independent hard
budget on the selected v1 host. The 12 GiB scan recorded 2,570
combined memory-plus-swap limit hits, no observed swap growth or OOM
kill, and charged cache falling from 6.97 GiB to 4 KiB with targeted
eviction. It did not provide per-job v2 PSI or device I/O. Accept
the proposed v1 route with the [reviewed amendments](SCALE_SPEC_REVIEW.md#review-of-qdrants-four-v1-amendments)
if the author and peer agree. Verify equal effective memory and
combined caps on each job, collect separate limit-hit counters, and
validate process-tree phase I/O on a short-lived child. Host PSI
stays descriptive.

For cold serving, a clean restart resets PostgreSQL's shared-buffer
state. Targeted file eviction addresses the operating-system cache
after shutdown. Verify both start conditions and measure each cold
panel as a pass that warms during execution. Use identical, verified
serving artifacts across limits. Keep the build OOM and serving
outcomes separate. The unconditional 4 GiB analytical floor could
erase pressure at 1M; use the measured disk-backed cache and fixed
memory floor instead. The absolute 32/64/96 GiB grid remains a shared
reference.

## Q11. Start with four independent instances on one node

Use the already verified I1 shard membership. Build independent
per-shard indexes by replaying each shard's inserts in plan order.
Use an explicit client coordinator with persistent connections and
deterministic distance/ID merge. Before running ANN, verify that
merging four exact shard top-30 lists produces the whole-corpus
exact top-30. Check plans, shortlist scoring semantics, and the sum
of observed per-shard scoring work. Keep the aggregate nominal
budget distinct from realized work.

PostgreSQL declarative partitioning stays inside a server. It can
help isolate local partition overhead, while it does not exercise
worker-node placement. Foreign tables and Citus introduce remote
planning, extension placement, scan pushdown and merge semantics
that need separate correctness and measurement work. Leave those
out of the thesis minimum. The independent-instance minimum
answers partitioning overhead directly. Multi-node placement
requires a separate PostgreSQL port/handshake preflight. The
Qdrant network evidence covers its own endpoints.
[PostgreSQL 18 foreign-data wrapper](https://www.postgresql.org/docs/18/postgres-fdw.html)
· [Citus query processing](https://docs.citusdata.com/en/v12.0/develop/reference_processing.html)

The E1 work path is available. Stock pgvector HNSW in our archived
baselines has no equivalent validated scored-vector counter.
Qdrant's proposed Q11 contrast P(E1)/P(HNSW) needs that counter.
Validate a query-scoped HNSW counter and its agreement with timed
queries, or mark the HNSW work estimand unavailable and retain a
separately labelled engineering result. Neither HNSW graph visits
nor ef_search substitute for distance evaluations.

## Cost and recommendation

These are planning ranges, not measured run costs.

| Deliverable | Approximate engineering and cluster cost |
|---|---|
| Q10 v1 phase telemetry and cache-state gate | 2–4 engineering days. Validate at 96 GiB before admitting lower limits. |
| Q10 E1/IVFFlat/default HNSW | 3 arms × (3 absolute + up to 2 distinct relative) = up to 15 serving allocations. Phase B may need separate allocations. Initial planning budget ≤12 h per job at 1M, contingent on the 96 GiB calibration. |
| Q10 HNSW build companion | Four cells at 1M/2M and 256 MiB/2 GiB. Start with the 1M checks and measure the observed spill transition before projecting the 2M cells. |
| Q11 one-node D1 | About one week of harness, merge and work verification. One 8-CPU job per arm provisionally ≤12 h, pending a known-answer rehearsal. D0 reuses the approved 1M artifact. |
| Q11 two/four-node placement, FDW or Citus | Separate calibration and verification. No resource bound or admission claim. |

Freeze only Q10 v1 and the minimum one-node Q11 after the two engines
agree on the same counters, gate wording and baseline build order.
Keep Q11 multi-node, Citus and native partition integration as
follow-up engineering. Do not release a scale benchmark on the
basis of this review alone.
