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
DLI_10M_RESOURCE_PLAN.md before requesting allocation.

The 300K local E1 and E1R runs have passed. The 10M engine must use a
bounded transport for deep training events and a validated physical
space strategy. Submit only after the resource pilot and a distinct
HPC preflight, with measured peak scratch and heap/index memory.
Physical publication counters from the local runs are included in the
[comparison](DLI_FINAL_COMPARISON.md) and
[resource plan](DLI_10M_RESOURCE_PLAN.md).

The locally verified offline wheelhouse pins CPU Torch 2.7.1, Faiss
1.11.0, NumPy 2.2.6 and Psycopg 3.2.13 plus their dependencies. The existing
MetaCentrum Torch environment does not contain Faiss or Psycopg at its
inspected location. Stage the checked wheelhouse with the production binary
and verify imports on the compute node. The
[wheel manifest](../../native/dli/experiments/temporal_preflight_wheels.json)
records the local archive identities.
