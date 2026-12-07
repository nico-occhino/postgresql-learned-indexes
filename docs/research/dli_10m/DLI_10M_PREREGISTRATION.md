# Temporal DLI full-scale preregistration draft

The new campaign is conditional on Gates A–E. It streams the canonical
10,120,191 SISAP23 halfvec vectors in source-ID order. The primary arms are E1
router reuse, E1R occupied-level retraining, incremental IVFFlat, incremental
HNSW and exact SQL. Track G0 and frozen LMI independently if supported.
Job 25794264 is a contextual single-level offline rebuild reference.

Freeze a disjoint validation/query test panel and quiescent milestone schedule
before timed execution. Compute exact sequential results over all live rows at
each measured checkpoint. Use paired query-level analyses, candidate coverage,
joint recall targets, and complete validation and test frontiers. The
source-equivalent 300K checkpoint keeps its original Qdrant query rows and
uses different validation queries. Record every publication's level identity,
sample/training scope, merges, physical writes and locks. Check out
dli_10m/DLI_10M_RESOURCE_PLAN.md before requesting allocation.

The 300K local E1 and E1R runs have passed. The 10M engine must use a
bounded transport for deep training events and a validated physical
space strategy. Submit only after the resource pilot and a distinct
HPC preflight, with measured peak scratch and heap/index memory.
Physical publication counters from the local runs are included in the
[comparison](../DLI_FINAL_COMPARISON.md) and
[resource plan](DLI_10M_RESOURCE_PLAN.md).

The locally verified offline wheelhouse pins CPU Torch 2.7.1, Faiss
1.11.0, NumPy 2.2.6 and Psycopg 3.2.13 plus their dependencies. The existing
MetaCentrum Torch environment does not contain Faiss or Psycopg at its
inspected location. Stage the checked wheelhouse with the production binary
and verify imports on the compute node. The
[wheel manifest](../../../native/dli/experiments/temporal_preflight_wheels.json)
records the local archive identities.

## Temporal compute-node preflight

The new PBS preflight uses the pinned base PostgreSQL and pgvector runtime,
the native temporal binary, and a portable CPython 3.12 interpreter with the
15 checked wheels installed offline. It checks the staged file hashes
before running on node-local SSD. Use the same private disposable-cluster
launcher locally to diagnose deployment failures.

    bash native/dli/experiments/run_temporal_compute_preflight.sh "$runtime" "$python" "$new_scratch"
    python native/dli/experiments/validate_temporal_compute_preflight.py "$new_scratch"

The fixture uses 15,000 deterministic 768-dimensional postings. Its
validator checks exported model identity and reuse, an interrupted
publication whose WAL was flushed, restoration of the committed selector,
a successful retry, and three ordered comparisons against sequential SQL.
PBS emits a separate immutable archive per job. The small fixture is
deployment and recovery evidence. The level-four resource rehearsal is
a separate gate.

PBS job 25820753 passed on elmo3-4 in 65 seconds. PBS reported exit status
zero. The archive passed checksums on the cluster and independently after
transfer. The [preflight manifest](../../../native/dli/experiments/verified_temporal_compute_preflight.json)
records the deployed commit, runtime versions, and artifact identities.
The next submission is a bounded 5.5M resource rehearsal of publication
1,100. It is distinct from the 10.12M research job.
