# Native LMI experiments

The current real-data result is the [complete SISAP23 300K halfvec and Float32 comparison](SISAP300K.md). The structured 10K result below is the earlier mechanism check.

## Structured 10K comparison

The first bounded local comparison uses 10,000 deterministic 128-dimensional Float32 vectors, eight Gaussian components, a disjoint 1,600-vector labelled training sample, 20 warmups and 100 held-out queries. The fitted prototype router is encoded in a signed-ReLU network. It is a statistical control and uses neither the Qdrant MLP weights nor real CLIP embeddings.

Run `bash native/lmi/tests/run_wsl.sh --learned --benchmark` in Ubuntu 26.04 WSL. The harness first gates on the native tests, then saves input hashes, query-level nearest IDs and latencies, build and relation sizes, default/forced plans, candidate-work samples and validation output in scratch. No server is left running. [Compact manifest](verified_10k.json) records the accepted measurements and input hashes. Generated data, compiled binaries and raw results stay outside Git.

Timed measurements use client-independent PL/pgSQL statement timing including aggregation and statement planning. All use the same cosine operator, query order and corpus with distinct physical relations. ANN measurements encourage the relevant access method via transaction-local settings. There is also a separately observed default plan and diagnostic ANALYZE/BUFFERS plan for query 21 at each configuration. This is a fixed-order warmed run with one build per method. No claim is made about system-wide throughput, cold reads, build RSS, or significance across repeated hosts.

| Method / effort | Recall@10 | Recall@30 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|
| Exact | 1.0000 | 1.0000 | 1.5500 | 1.6734 |
| IVFFlat / 1 | 1.0000 | 0.9997 | 0.2460 | 0.3064 |
| LMI / 1 | 1.0000 | 0.9997 | 0.3165 | 0.8918 |
| HNSW / 100 | 0.9870 | 0.9817 | 0.3970 | 0.9799 |
| IVFFlat / 4 | 1.0000 | 1.0000 | 1.0385 | 1.9482 |
| LMI / 4 | 1.0000 | 1.0000 | 0.9560 | 1.6080 |
| LMI / 8 | 1.0000 | 1.0000 | 1.9085 | 4.7208 |

At the equal one-probe recall point IVF was faster, and its index used 5,505,024 bytes versus 5,652,480 for LMI. At 100% Recall@30 LMI four probes had a lower median than IVF four probes in this run. A previous completed trial on the same input showed the opposite ordering at four probes. The preliminary data support no winner. HNSW did not reach the same selected recall point on its tested grid. HNSW, IVF and LMI all store scoring values in their indexes here. No compact-posting memory claim follows. Exact and all-bucket LMI ordered top 30 matched on 100/100 queries.

The independent validator recomputes returned ID recall, validates recorded plans and reconstructs query/prototype bucket choices in float64. It verified membership of every returned item for the 400 LMI query/configuration pairs. Reconstructed candidate coverage is logged separately and agrees with returned recall to the reported precision for this input. The measured LMI scan evaluated 1,227, 2,444, 4,953 and 10,000 index entries at 1, 2, 4 and 8 probes for diagnostic query 21. Scores and heap visibility are separate stages. There are no measured IVF/HNSW candidate counters in this run.

The historical Qdrant SISAP campaign measured a different workload, precision and timer boundary. Its compact LMI index was much smaller and slower than HNSW at overlapping recall. The later 10M Tier 3A ablation also showed IVF ahead of the neural LMI on the reported validation points. Both inform controls for future local CLIP experiments. Neither supplies an equivalent PostgreSQL latency baseline.

## Failures and remaining checks

An initial large model exceeded the reloptions row limit. An index-local model resolved this. A subsequent psql model import script misquoted a meta-command and was replaced with COPY. The independent offline validator initially hit Python's CSV field limit for the model column. This was repaired and it validated the saved run with no timing rerun. Preserve narrow scope: no native 768-dimensional/halfvec experiment, model stage profiling, repeated fault injection, or HPC run has been completed. The next performance experiment should measure model reads, digest/decode and inference separately before retaining an optimization. For a larger benchmark use local CLIP preflights and a valid half-precision contract before requesting MetaCentrum resources.
