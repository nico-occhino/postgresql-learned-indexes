# PostgreSQL learned-index research

An MSc thesis research project evaluating learned routing and vector indexes across PostgreSQL/pgvector and Qdrant. The repository keeps reproducible PostgreSQL baselines and native extension work separate from archived query-level data and from Qdrant's own source repository.

## Research status

- **Baseline 01:** introductory exact-search SQL example.
- **Baseline 02:** deterministic 10K synthetic cosine benchmark for exact pgvector, IVFFlat and HNSW.
- **Static LMI:** implemented as a PostgreSQL access method over the pinned pgvector 0.8.7 IVF page/callback infrastructure. SISAP23 300K and 10.12M halfvec campaigns are documented with independent exact references, plans and raw artifacts retained outside Git.
- **Dynamic LMI (DLI):** `native/dli` registers a separate `dli` access method. Version 0.1 is a single frozen level plus a WAL-backed insertion buffer (10.12M build/append/drain run, job 25794264). The temporal hierarchy (extension 0.7) implements Sommerová's E1 schedule: 5K buffer, arity 10, Bentley–Saxe cascade, router reuse on occupied levels, transactional publication and an opt-in WAL-backed posting recycler. It is validated at 300K (E1 and E1R against IVFFlat, HNSW and frozen LMI) and ingested all 10,120,191 rows at 10M (job 25840511: 2,024 publications, three exhaustive audits). The 10M run measured ingestion and resources, not query quality; the preregistered quality run is [PREREGISTRATION_TEMPORAL_QUALITY.md](docs/research/PREREGISTRATION_TEMPORAL_QUALITY.md). Known limits: drained buffers are not yet recycled (about 40% of the file, see the [audit](docs/research/architecture/AUDIT_2026-11-22.md)); the default planner does not choose the index; maintenance and training are invoked from outside the server; no filtered-search fallback.
- **Cross-engine audit:** existing Qdrant and PostgreSQL outputs were paired offline for 120 shared SISAP23 query rows. Recall references are retained separately; router-file identity and performance timing remain qualified. See [static comparability](docs/research/static/STATIC_CROSS_ENGINE_COMPARABILITY.md), [rerun decision](docs/research/static/STATIC_EXPERIMENT_GAP_DECISION.md), and the [DLI prototype guide](native/dli/README.md). Router function identity with the accepted Qdrant generation is proven bit for bit; the paired Qdrant query archive comes from a different (5 October) training ([audit §5](docs/research/architecture/AUDIT_2026-11-22.md)).

## Reproduce local checks

Requirements: Python 3, PostgreSQL 18, pgvector 0.8.7, a C compiler matching PostgreSQL server headers, and Ubuntu 26.04 WSL for the currently verified native extension harness. Native extension commands use disposable local clusters; benchmark scripts use a dedicated research database or explicit HPC work directories.

From PowerShell at the repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Run the bounded native regression in WSL from the project root (work from a WSL clone, not the `C:` checkout):

```bash
bash native/lmi/tests/run_wsl.sh --learned
```

The harness downloads/extracts a pinned PostgreSQL 18.6 runtime and builds a clean pgvector 0.8.7 source tree in temporary WSL scratch. It does not use the Windows PostgreSQL service or the research database. Read `native/lmi/STATIC_LMI.md` before modifying the overlay.

Configure database authentication with a local libpq password file or service entry. Never put credentials in tracked configuration or command logs. Do not run experiment/HPC scripts without checking their documented inputs, output root and resource requirements.

## Repository map

- `baseline/` — Baseline 01/02 runners and documentation.
- `experiments/` — compact verified Baseline 02 manifest/configuration.
- `sql/` — SQL notes and setup.
- `tests/` — offline tests for the Python baseline.
- `native/lmi/` — PostgreSQL static LMI access method, pgvector overlay, native fixtures and SISAP23 experiment drivers/manifests.
- `docs/research/` — cross-engine audit, DLI architecture, ADRs and development log.
- `tools/` — offline research-artifact analysis tools.
- `results/` — ignored local raw outputs, cluster files and query-level evidence; see `results/README.md`.

## Experimental limits

The accepted PostgreSQL full-scale campaign has 80 held-out queries per setting, one index build per configuration and a single-machine workload. It is not a throughput or multi-host study. Qdrant HTTP latency and PostgreSQL server SQL timing have different boundaries, so current cross-engine per-query alignment supports recall auditing, not a speed ratio. Float16/`halfvec` type labels do not prove identical stored bits or normalization order. See the manifests and reports for the exact run inputs and limitations.

## Contribution workflow

Use `feature/native-dli` for DLI work; retain `feature/native-static-lmi` and its draft pull request unchanged. Commit verified milestones separately. Do not check in credentials, PostgreSQL data directories, virtual environments, full SISAP data, raw result archives or generated large query files. Do not merge the DLI branch automatically.
