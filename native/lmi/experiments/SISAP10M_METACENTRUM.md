# MetaCentrum SISAP23 10.12M readiness

## Authoritative inputs

The accepted Qdrant SISAP23 generation is the one referenced by the final matched evaluation's LMI marker for `sisap23-matched-final-20261028-01`. The marker attests a single 10,120,191-point LMI segment and the producing commit. The generation and manifest SHA-256 values, Float16 source corpus and Float32 query hashes, and frozen model pins are in [sisap10m_router_pin.json](sisap10m_router_pin.json).

I read the router and state from that segment's `vector_index`, verified the remote and imported file digests, and converted the Qdrant v3/router_format=1 parameter tensors with `qdrant_router.py`. The pinned source preprocessing is cosine-normalized. The network is 768 → 512 → 3,162, trained on 250,000 samples with seed 42 for 30 epochs. The converted file is 8,063,352 bytes and carries a distinct native SHA-256. No model weight bytes are tracked in Git. PostgreSQL rebuilds assignments and retains the independent stored-halfvec scoring contract described in [SISAP300K.md](SISAP300K.md).

## Compute-node preflight

PBS received job `25749156.pbs-m1.metacentrum.cz` (4 CPUs, 8 GB RAM, 16 GB SSD scratch, 30-minute walltime). The active Tier 3B job remained untouched. The scheduler showed candidate nodes with multiple terabytes of registered SSD scratch capacity and sufficient CPU/RAM. Actual allocated space and filesystem type are recorded by the job. Persistent NFS holds inputs and final evidence, and the PostgreSQL cluster and query work are on the node-local allocation.

The frontend's native PostgreSQL tooling reported 17.11. The deployment supplies a checksum-pinned Ubuntu 26.04 SIF and the same PostgreSQL 18.6/pgvector 0.8.7 binaries tested in the 300K run. The SIF has SHA-256 `98676ee2f06dc4ff7a1ad67f1ce23e9520e4c324db5d4610a64dea1d16aaee85`. The contained `postgres --version` and `psql --version` both executed successfully before submission. The first `qsub` invocation rejected a carriage return in the script. The corrected deployment has LF-only PBS files, checksummed in a separate staging directory.

The bounded job uses a 30,000-row sequential corpus prefix and original query rows 20–39 for warm-up and 1000–1011 for checks. It verifies the full accepted query file digest, records the copied prefix digest and tests both cache modes with 64 and 3,162 probes. Exact, IVFFlat and HNSW have separate plan checks. The independent exhaustive Float64 oracle uses the 30,000 staged stored-halfvec values. The validator preserves strict result IDs, compares exact SQL and the oracle, requires the cache modes to return identical ordered IDs and checks differing all-bucket positions for identical SQL distance bits. The preflight's latencies are diagnostic. This prefix cannot establish 10M retrieval performance or index build feasibility.

For reproduction, stage the pinned SIF, the PostgreSQL runtime archive, the imported native model, the JSON pin, the PBS script, its Python and SQL files and their shared helpers, with `DEPLOYMENT.SHA256` in a new staging directory. From a dedicated run root containing `runs/`, submit:

```bash
qsub -v "SISAP10M_ACCEPTED_ROOT=$ACCEPTED_ROOT,SISAP10M_STAGE=$STAGE" \
  "$STAGE/run_sisap10m_preflight.pbs"
```

A run is accepted after the batch job exits successfully and the results directory contains `COMPLETE`, `validation.json` and matching `ARTIFACTS.SHA256` entries. An unsuccessful run leaves diagnostic files and a `FAILED` marker when the shell can archive them.

## Full-scale gate

The 300K correctness and reproducibility checks passed for both precisions. HNSW led both matched-recall targets and LMI's halfvec build and index were smaller. The 10M study can test how that trade-off changes with scale. Linear scaling of observed data files suggests roughly 121 GB of halfvec database files or 295 GB of Float32 files for the same four-relation layout, before input, WAL or build working space. Those are planning estimates. The full run needs separate resource budgets per precision, a verified scratch/resumption strategy, and an independent exact oracle over all 10,120,191 rows. The local parallel IVFFlat failure keeps the first verified build path serial. Historical Qdrant outputs remain separate from the new PostgreSQL run.

## Observed preflight result

PBS reported finished state, exit status 0, 61 s wall time, 58 s CPU and 1,666,424 KiB of peak job memory on an AMD EPYC 9474F node. The job used XFS on `/scratch/local.ssd`. The physical filesystem showed 59.16 TB available during the check. That figure describes the shared device's free space, and the job allocation was 16 GB.

All seven plan checks and the independent 12-query oracle passed. Both model cache modes produced identical ordered IDs. Both 3,162-probe traces scored every one of the 30,000 postings with zero fallbacks and with zero changed score-order positions. Every archived file passed SHA-256 verification after job completion and again after transfer. The compact evidence is in [verified_sisap10m_preflight.json](verified_sisap10m_preflight.json). The raw archive is under `results/sisap10m-preflight/25749156.pbs-m1.metacentrum.cz`.

## Full halfvec run protocol

The full job has a separate driver in [run_sisap10m_full.pbs](run_sisap10m_full.pbs). It requires all 10,120,191 rows and the accepted corpus SHA-256. PostgreSQL setup, queries, and NumPy oracle run entirely on node-local SSD. Each job stores one precision. It independently rebuilds IVFFlat with 3,162 lists, HNSW with m=16 and ef_construction=128, and the frozen native LMI with 3,162 buckets. Each index build is serial. The same warm-up, validation and test rows from the 300K protocol are used with new exact scores for this corpus. Each track preserves its independent top 30 for the later precision comparison.

Halfvec requests 8 CPUs, 128 GB RAM, 300 GB SSD scratch and 24 hours. The workload uses eight threads for the independent oracle, 12 GB PostgreSQL shared buffers and 56 GB maintenance work memory. The estimates leave headroom for the 15.54 GB source corpus, binary COPY, heaps and indexes, WAL, and transient sort files. Actual time and memory remain to be measured. The Float32 driver is implemented and checked, with a larger SSD gate. Its full allocation decision follows the halfvec resource evidence.

The full driver was exercised in both precision modes on a 4,000-row prefix from the accepted corpus, using all 26 configurations and 120 measured queries per precision. Each run passed the independent oracle, named-plan, cache and all-bucket score checks. Both fixtures are marked as smoke runs in their input metadata. Offline revalidation of the saved 300K artifacts produced a byte-identical manifest after sharing the validator with the full driver. Neither test estimated 10M latency.

## Full halfvec submission

PBS accepted the full job as `25751324.pbs-m1.metacentrum.cz` in `q_1d`. The staged code is `ec8f517`, and all deployed files passed their SHA-256 checks. Submission evidence and source revision are pinned in [sisap10m_full_submission.json](sisap10m_full_submission.json). PBS showed the job queued in the submission snapshot. Results and application-level artifact checks become available under the dedicated run root at `runs/25751324.pbs-m1.metacentrum.cz`. The archived submission files are under `results/sisap10m-full/25751324.pbs-m1.metacentrum.cz`.

The full-size go decision applies to the halfvec allocation. The 300K benchmark passed independent validation, the compute-node preflight exercised the accepted 3,162-bucket model, and the full driver passed its real-prefix rehearsals. Duration, peak storage and near-boundary score behavior at full scale remain open until the full run publishes its validated artifacts. The Float32 full-allocation decision remains gated on that evidence.
