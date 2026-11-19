# PostgreSQL learned-index research

Research foundations for an MSc thesis on integrating and evaluating learned indexes in vector database systems. The present implementation compares PostgreSQL exact vector search with pgvector IVFFlat and HNSW; Native integration has begun with a [deterministic access-method scaffold](native/lmi/README.md).

## Current status

- **Baseline 01:** a teaching example of exact search using PostgreSQL arrays and squared Euclidean distance.
- **Baseline 02:** a reproducible synthetic cosine-search framework using pgvector, including exact ground truth, IVFFlat and HNSW. One 10,000-vector run has been completed and independently checked; see [the experiment manifest](experiments/baseline_02_manifest.json) and [detailed guide](baseline/Baseline_02_pgvector.md).
- The completed experiment is a single-client, fixed-order synthetic run. Its results are not matched-recall comparisons or evidence of performance on real CLIP embeddings. Full per-query outputs and datasets are intentionally excluded from Git.

## Requirements and setup

PostgreSQL with pgvector installed in a dedicated research database, Python 3, and the dependencies in `requirements.txt` are required. The documented run used PostgreSQL 18.6 and pgvector 0.8.7. From PowerShell in this folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Configure authentication privately through libpq's password file or service configuration; never put credentials in the repository. The runner targets the local `learned_indexes_lab` database and creates a uniquely named, persistent research schema. Read the [full guide](baseline/Baseline_02_pgvector.md) before running it, including its permissions, cleanup and measurement limitations.

```powershell
.\.venv\Scripts\python.exe baseline\run_baseline_02.py
```

## Layout

- `baseline/`: benchmark runner, earlier SQL example, documentation and research roadmap.
- `experiments/`: benchmark configuration and compact verified results manifest.
- `sql/`: notes on the benchmark's SQL and index choices.
- `tests/`: offline checks; these are distinct from database integration validation.
- `results/`: a description of locally retained output, which is ignored by Git.

The broader Qdrant work informed the research questions but is not included here. See [the roadmap](baseline/Research_Roadmap.md) for the evidence and future design questions.
