# MetaCentrum real-vector preflight

The preflight measures the first 10,000 vectors of the canonical SISAP23 300K source, with 5,000 at bootstrap and 5,000 inserted after index build. It then drains DLI using a regular whole-index REINDEX and repeats the measurements over the same 10,000 live rows. The protocol measures the single-level implementation with a frozen 548-bucket router. The router was trained with a sample from the 300K corpus, so training may include later streamed rows.

The five independent heaps receive the same ordered insert batch. The exact heap has no ANN index. IVFFlat uses 50 lists with 4 or 16 probes. HNSW uses m=16 and ef_construction=128 with ef_search 40 or 100. LMI and DLI use 8 or 32 learned probes. The DLI exhaustive control uses 548 probes and verifies the total postings and buffer entries. Model caching is off. Each point warms four distinct queries, then measures twelve. The validator checks the executable SQL statement plan for each point, compares exact SQL and all-route DLI with exhaustive Float64 distances over the stored halfvec values, and retains strict returned-ID recall relative to exact SQL.

Run prepare with the unmodified canonical extracted Float16 corpus, Float32 queries and frozen native model. The command verifies their SHA-256 before preparing the subset:

    python native/dli/experiments/preflight.py prepare STAGE vectors.f16 queries.f32 model.bin

Copy this directory's Python, SQL and PBS files into STAGE, together with a revision.txt containing the deployed Git revision, vector.so built with the pinned pgvector overlay, and the two DLI extension files. References named ubuntu-26.04.sif and postgres18-pgvector087.tar.gz must identify the same pinned runtime as the prior MetaCentrum LMI experiments. Hash all staged files and both pinned references into DEPLOYMENT.SHA256. With a dedicated working directory that contains runs/, submit with DLI_STAGE, DLI_SIF and DLI_RUNTIME set to the absolute paths:

    qsub -v "DLI_STAGE=$STAGE,DLI_SIF=$SIF,DLI_RUNTIME=$RUNTIME" "$STAGE/run_preflight.pbs"

The job copies PostgreSQL to node-local SSD and uses a private socket. A successful run requires PBS exit 0, COMPLETE, a passed validation.json, and ARTIFACTS.SHA256 verification. The job preserves plan evidence, raw observations, input and deployment hashes and events. Mutation and rebuild timers measure the SQL execution boundary in the isolated job. WAL bytes are insert-LSN deltas, and index sizes are the main relation. The cohort and one build per method limit performance conclusions. This experiment tests deployment, correctness and the buffer cost on one small stream. Selective compaction, matched workload execution and scaling remain separate work.

## Full SISAP23 halfvec run

The full job uses the 10,120,191-row source and the accepted 768-to-512-to-3162 router. It builds DLI on IDs 1 through 10,070,191, appends the final 50,000 rows, then drains with regular REINDEX. The timed checkpoints are bootstrap, buffered and drained. The last two share the same contents. Each uses 20 warm-ups, 40 validation queries and 80 test queries from the earlier full-scale query splits. It times exact SQL and DLI at 16, 64 and 256 probes with cache off and on. The measured insert phase uses model caching. Model provenance and the stored-halfvec conversion are pinned. The training sample may include suffix rows.

The exact path is a sequential scan of the same heap with index paths disabled. Validate the actual timed SQL plan for every configuration and independently compute stored-halfvec Float64 truth over all live rows. Check a full 3,162-bucket DLI search at each checkpoint outside timing. Its trace must show the entire live corpus and the expected buffer occupancy. The historical full 10M LMI, HNSW and IVFFlat runs provide archived reference measurements. This job does not rebuild those baselines. Cross-run timing is qualified by workload, cache and node.

The job requests 8 CPUs, 128 GiB RAM, 200 GiB node-local SSD and 24 hours. The persistent source is copied and hashed on the node. The 200 GiB includes headroom for the raw and COPY input, heap and primary key, replacement index, WAL and sort files. This resource budget relies on observed static halfvec sizes and build times. Actual peak scratch and job memory remain empirical. The single-level drain writes the entire index and can block readers and writers.

Stage the full driver files, reusing preflight.py for plan and digest helpers. Include sisap10m_full.py, sisap10m_router_pin.json, sisap300k_prepare.py, sisap300k_validate.py, and qdrant_router.py from the LMI experiments directory. Pin the frozen lmi_router.bin and lmi_state.json, the existing SIF and PostgreSQL runtime, the patched vector.so, DLI extension files and revision.txt in DEPLOYMENT.SHA256. Submit from a run root containing runs/:

    qsub -v "DLI_STAGE=$STAGE,DLI_ACCEPTED_ROOT=$ACCEPTED_ROOT" "$STAGE/run_full10m.pbs"

Verify PBS exit status, COMPLETE, validation.json and the archive checksums before using the results. The full job never passes the local smoke option.

## Run records

MetaCentrum job 25793113 completed with exit 0 on elmo3-2 in 2 minutes 25 seconds. Its archive contained 360 observations and 30 checked plans. The independent validation repeated locally and reproduced the archived summary byte for byte. Full-route scans reported buffer occupancies of 0, 5,000 and 0 with zero fallbacks. [Verified 10K record](verified_metacentrum_preflight.json)

At 32 probes the 10K buffered DLI checkpoint returned 0.942 Recall@10 and 0.931 Recall@30 with a 14.44 ms p50. The drained checkpoint returned 0.858 and 0.850 with a 10.12 ms p50. The effect is conditional on the fixed query cohort and probe count. The drain took 9.25 seconds and generated about 19.5 MB of WAL in the isolated job. The full 10M job is a separate experiment.

MetaCentrum accepted full job 25794264 in q_1d. The 4K local integration check used the full driver, pinned 3162-bucket model, query splits and identical stages. It verified 2,520 observations and 24 plans. The full-size job finished with exit 0 after 10:19:53. The full archive and oracle passed, with 2,520 observations, 24 sampled plans and zero fallbacks in all three exhaustive audits. [Full submission manifest](metacentrum_full10m_submission.json) and [analyzed results](../../../docs/research/dli_10m/DLI_10M_RESULTS.md).
