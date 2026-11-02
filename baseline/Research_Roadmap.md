# PostgreSQL learned vector index â€” audit and implementation roadmap

Date: 29 October 2026. Scope: planning and audit of accessible records; no PostgreSQL code or new benchmark runs.

## What the Qdrant evidence actually establishes

- Phase G report: accepted SISAP 2023 experiment, 10,120,191 vectors, 768 dimensions, cosine, Float16, 3,162 buckets, 512 hidden units, sample 250,000, 30 epochs and 4 probes. On 9,980 queries: returned mean Recall@10 0.81525, mean candidates 17,667, HTTP latency p50/p95/p99 13.298/170.992/1888.683 ms. This is one operating point, not proof of superiority over HNSW or a PostgreSQL estimate.
- At 4 probes, oracle partition coverage 94.94%, learned candidate coverage 81.89%, returned recall 81.53%. Gaps of 5.06, 13.05 and 0.36 percentage points separate ideal recall, oracle, learned candidates and results respectively, under that analysis. Router selection is the largest measured gap in this configuration. Candidate coverage is an upper bound, not returned recall; the full native recall/latency sweep was incomplete in this report.
- Qdrant path: query â†’ learned bucket ranking â†’ offset postings â†’ Qdrant validity checks and native scoring â†’ top-k. Filtered and non-default parameter cases used Plain fallback; updates to trained LMI were rejected and rebuilds constructed new segment indexes. This is a research prototype, not evidence of full production lifecycle support.
- Phase S describes compact offset postings, three persisted state files, streamed sampling and count/fill construction; arrays were decoded into memory, not true mmap serving. The S.3A report documents a SIFT1M build experiment; S.3B1 describes bounded build routing, with batch size 1 as default. These are separate experiments and must not be presented as the SISAP query benchmark.
- Local CLI archive identifies a continual-learning reference, but this does not establish that CLI is implemented in Qdrant or works in PostgreSQL. Use static LMI as the first target, not continual learning.
- Historical artifacts and prior chat were reviewed, not a live complete repository or current cluster results. WSL access was denied during this audit; an October 27 recovery job was previously reported running, with no final outcome established here. GitHub shipping and latest branch state are unverified. Reconcile later runs and commits before making claims about current status.

Sources: Phase_G_report.md, Phase_S_Completion_Report.md, Phase_S3A_Completion_Report.md, Phase_S3B1_Native_Batch_Routing_Report.md, Learned/cli/readme.md, and prior Qdrant job chat. The historical reports are local research artifacts and are not included in this repository.

## Design choice and research question

Start with PostgreSQL + pgvector and a separate experimental PostgreSQL extension implementing a vector index access method. Target approximate k-nearest-neighbor SQL, not the unrelated scalar learned B-tree replacement. Question: at matched recall, can learned routing plus native PostgreSQL candidate handling improve latency or resource use versus pgvector HNSW and IVFFlat? A Qdrant advantage does not automatically transfer: PostgreSQL page storage, TIDs, MVCC, planner and data access costs differ.

PostgreSQL is primarily C; SQL is the query language. pgvector and a conventional native access method are C. Python is optional for training, data preparation and measurements, connected via psycopg; it is not the PostgreSQL server. Rust via a compatible extension framework is a later alternative, but evaluate ABI, deployment and PostgreSQL version compatibility before selecting it. Avoid embedding Python in the query hot path initially.

A PostgreSQL index maps entries to physical row-version identifiers (TIDs), not Qdrant segment offsets. PostgreSQL applies snapshot visibility when fetching heap rows; the access method must implement its API and cooperate with updates, vacuum, locking and recovery. Recheck flags address supported conditions and ordering contracts; they do not magically make an approximate candidate set exact. Filtering after ANN can produce fewer qualifying results; iterative scanning or an explicit exact plan must be evaluated. Exact fallback belongs in a distinct SQL/query plan or explicitly designed integration, not silently assumed inside the index AM.

## Environment and dependencies

Windows can run the PostgreSQL server natively. For extension development, recommend WSL2 Linux if available because PostgreSQL PGXS and Unix build/test practices are straightforward, and the Qdrant work already uses Linux; it is a convenience, not a PostgreSQL requirement. Native Windows is possible with Visual Studio C++ tools, the matching PostgreSQL developer headers/libraries and pgvector's Makefile.win/nmake; packaging and permissions require extra work. Docker Desktop is another option and commonly uses a Linux VM/WSL backend. Pick one environment and pin its PostgreSQL major version and pgvector release; PostgreSQL 18 is a reasonable starting target, subject to matching headers and tools. Don't mix a Windows pg_config with WSL libraries.

Needs: PostgreSQL server, psql, matching development headers and pg_config; C compiler, make/PGXS on Linux or Visual Studio C++ and nmake on Windows; Git; pgvector; Python 3 + virtual environment, psycopg, numpy, and benchmark tooling as required. PyTorch is optional for offline MLP training, not a mandatory native inference dependency; a simple frozen model and native inference are an initial design option. Avoid FAISS, CUDA and LibTorch unless a specific experiment demonstrates the need. Disk and memory requirements depend on dataset and index settings; start with a small synthetic corpus.

Observed on Windows PATH: Python 3.13, Git, CMake, WSL and a Strawberry-supplied pg_config; psql was not found on PATH. pg_config alone does not establish a usable PostgreSQL server or matching development installation. WSL access was denied in this session. No installations or environment changes were performed.

## Step-by-step milestones

0. Inventory and pin: identify authoritative Qdrant revision, data, later runs and model export format; record local hardware and choose Windows or WSL. Verify server, pg_config --version, headers, compiler and pgvector against a single PostgreSQL major. Keep datasets separate from source and never overwrite Qdrant state.
1. Baseline: create a disposable database, install pgvector, load deterministic small vectors and execute exact L2 nearest neighbors. Build pgvector HNSW and IVFFlat separately; capture EXPLAIN (ANALYZE, BUFFERS), result IDs, build time, size and settings. Verify exact plan via EXPLAIN. Pin distance metric, dtype, dataset, seeds, version and cache protocol.
2. Learn the seam: read PostgreSQL CREATE ACCESS METHOD / index AM callbacks, pgvector's HNSW and IVFFlat build, scan, insert and vacuum paths. Trace SQL ORDER BY distance LIMIT â†’ planner/operator class â†’ index scan â†’ TIDs â†’ heap visibility â†’ SQL filtering. Document how it changes under prepared statements and different selectivity.
3. Prove a deterministic integration: create extension with control/SQL and native code. Implement a toy static candidate source and correct ordered scan behavior; compare against exact reference on tiny cases, including empty data, duplicates, ties and NULLs. Do not label it learned or fast. Establish operator class, planner costing and EXPLAIN visibility.
4. Research-only static LMI: offline train, freeze and version a small model; build bucket postings using TIDs for a fixed dataset, persist and validate metadata/model/postings, reload after restart. Rank selected candidates using the same distance semantics and emit them through the access method. Define ties, metric normalization, supported dimensions and error handling. Explicitly prevent unsupported writes on a disposable immutable dataset until mutation safety is implemented; a normal PostgreSQL index must not silently omit inserted or updated rows.
5. Correctness and lifecycle: design inserts/updates, delete cleanup, VACUUM, concurrency and transactional crash/recovery/WAL with PostgreSQL mechanisms before claiming general use. TID reuse and row versions make stale postings hazardous; validate rollback, concurrent operations, crash/restart and reindex. Unsupported operations must fail safely; an external sidecar cannot be assumed transactionally consistent.
6. Evaluation: compare exact, HNSW, IVFFlat and LMI at matched recall and multiple tuning points; full query set, latency distributions, throughput, index build time/size, RAM and cold/warm I/O. Include filters, selectivity, changed data, restarts and multiple seeds. Track candidate coverage separately from returned recall, audit query plans, use identical distances/precision, and document failed/unfinished runs. Use a small dataset first, then SIFT1M and only then larger data if resources permit.
7. Decide from measurements whether routing, I/O locality, planner cost or update handling is limiting; only then evaluate dynamic/continual methods. No speedup or production readiness is presumed.

## Key reading

- PostgreSQL index access methods: https://www.postgresql.org/docs/18/indexam.html
- Index callback contracts: https://www.postgresql.org/docs/18/index-functions.html
- PostgreSQL extension build infrastructure: https://www.postgresql.org/docs/18/extend-pgxs.html
- pgvector installation, SQL and index behavior: https://github.com/pgvector/pgvector
- PostgreSQL Windows installer: https://www.postgresql.org/download/windows/
- PostgreSQL extension builds on Windows: https://wiki.postgresql.org/wiki/Building_and_Installing_PostgreSQL_Extension_Modules
