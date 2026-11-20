# Comparison evidence status

The verified PostgreSQL 10K preflight is a v5 single-level control. At 32
probes its buffered Recall@10 was 0.942 and its drained result was 0.858 on
12 timed queries. The whole-index drain took 9.25 seconds on that run.
The independent oracle, named plans and archive checks passed. Full-scale
single-level results remain pending in the 10M results record.

The original Qdrant 300K run and its revised post-update run stay distinct.
Qdrant's original pre-update Recall@10/30 was 0.7625/0.7253. The first
post-update panel used exact fallback across all 100 queries. The later
rerun used learned search in all 100. See DYNAMIC_EXPERIMENT_PROTOCOL.md
and qdrant_dynamic_300k_reference.json for benchmark revisions and hashes.

There are no native PostgreSQL temporal results or matched incremental
IVFFlat/HNSW results from Gates A–E. The one-level control and archived
Qdrant measurements cannot establish a temporal operational advantage.
