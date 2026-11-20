# MetaCentrum real-vector preflight

The preflight measures the first 10,000 vectors of the canonical SISAP23 300K source, with 5,000 at bootstrap and 5,000 inserted after index build. It then drains DLI using a regular whole-index REINDEX and repeats the measurements over the same 10,000 live rows. The protocol measures the single-level implementation with a frozen 548-bucket router. The router was trained with a sample from the 300K corpus, so training may include later streamed rows.

The five independent heaps receive the same ordered insert batch. The exact heap has no ANN index. IVFFlat uses 50 lists with 4 or 16 probes. HNSW uses m=16 and ef_construction=128 with ef_search 40 or 100. LMI and DLI use 8 or 32 learned probes. The DLI exhaustive control uses 548 probes and verifies the total postings and buffer entries. Model caching is off. Each point warms four distinct queries, then measures twelve. The validator checks the executable SQL statement plan for each point, compares exact SQL and all-route DLI with exhaustive Float64 distances over the stored halfvec values, and retains strict returned-ID recall relative to exact SQL.

Run prepare with the unmodified canonical extracted Float16 corpus, Float32 queries and frozen native model. The command verifies their SHA-256 before preparing the subset:

    python native/dli/experiments/preflight.py prepare STAGE vectors.f16 queries.f32 model.bin

Copy this directory's Python, SQL and PBS files into STAGE, together with a revision.txt containing the deployed Git revision, vector.so built with the pinned pgvector overlay, and the two DLI extension files. References named ubuntu-26.04.sif and postgres18-pgvector087.tar.gz must identify the same pinned runtime as the prior MetaCentrum LMI experiments. Hash all staged files and both pinned references into DEPLOYMENT.SHA256. With a dedicated working directory that contains runs/, submit with DLI_STAGE, DLI_SIF and DLI_RUNTIME set to the absolute paths:

    qsub -v "DLI_STAGE=$STAGE,DLI_SIF=$SIF,DLI_RUNTIME=$RUNTIME" "$STAGE/run_preflight.pbs"

The job copies PostgreSQL to node-local SSD and uses a private socket. A successful run requires PBS exit 0, COMPLETE, a passed validation.json, and ARTIFACTS.SHA256 verification. The job preserves plan evidence, raw observations, input and deployment hashes and events. Mutation and rebuild timers measure the SQL execution boundary in the isolated job. WAL bytes are insert-LSN deltas, and index sizes are the main relation. The cohort and one build per method limit performance conclusions. This experiment tests deployment, correctness and the buffer cost on one small stream. Selective compaction, matched workload execution and scaling remain separate work.
