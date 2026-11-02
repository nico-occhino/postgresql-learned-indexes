# PostgreSQL baseline: setup, explanation, and interpretation

## Status as inspected

PostgreSQL 18.6 is installed at C:\Program Files\PostgreSQL\18. Its Windows service is running and 127.0.0.1:5432 accepts connections. Server development header postgres.h is present. The vector.control extension file was not found, so pgvector is not installed in this server installation. Visual Studio C++ compiler and nmake were not found on the current PATH; that alone does not prove they are absent from the machine. Login requires a password; the baseline has not been run until authentication is configured.

## First baseline: what it does

baseline_exact.sql constructs 10,000 deterministic synthetic vectors of dimension 8 in a temporary table and one query vector. It computes squared Euclidean distances against every row and sorts by distance and then ID. This gives an exact top 10 for this data, with deterministic tie breaking. EXPLAIN (ANALYZE, BUFFERS, SETTINGS) executes the query and reports the actual plan, times and buffer activity. Then the query runs again and prints IDs and distances. Temporary data is removed when the connection closes; it does not create permanent database objects. The modulo construction can create duplicate vectors; ties are intentional and reproducibly ordered.

This is a plain PostgreSQL array and SQL baseline, useful for learning and checking connectivity. It is NOT a performance baseline against pgvector's exact distance kernels, and no conclusions about learned indexing, HNSW, IVFFlat, real embeddings, p95 latency or throughput can be drawn from one query. Results depend on hardware and cache. The second execution can benefit from warmed cache. The two reported timing contexts are not identical.

## Run on Windows

Open PowerShell. When prompted, enter the PostgreSQL password locally (never paste it into chat):

```powershell
& 'C:\Program Files\PostgreSQL\18\bin\psql.exe' -X -h 127.0.0.1 -p 5432 -U postgres -d postgres -v ON_ERROR_STOP=1 -f '.\baseline_exact.sql'
```

First change directory to the folder containing this guide. If a different database user or port was chosen during installation, substitute those values. The script requires TEMP permission on the database. A login failure is an authentication issue, not a failed benchmark.

The optional Windows password file is %APPDATA%\postgresql\pgpass.conf, with a line `127.0.0.1:5432:postgres:postgres:YOUR_PASSWORD`; escape literal colon and backslash in fields with a backslash. Protect this file as a credential and never add it to version control. Use password input in the terminal if preferred.

## How to read the SQL

1. `CREATE TEMP TABLE` establishes an isolated session-local corpus. `INSERT ... generate_series` makes the corpus reproducible without downloads.
2. `ANALYZE` gives the planner statistics about that corpus. The query vector is generated separately.
3. `CROSS JOIN` pairs each corpus row with the query. The lateral aggregate sums eight coordinate differences squared. This is squared L2 distance; squaring preserves rank for non-negative distances.
4. `ORDER BY` performs the ranking and `LIMIT 10` selects neighbors. The ID tie breaker makes repeated answers stable.
5. The execution plan should include reading the corpus and sorting or top-N selection. Compare actual row counts, loops and buffers. The plan is observational; do not claim an index was used without checking it.

## Next: the pgvector baseline

Install a pgvector build compatible with this PostgreSQL 18 installation. pgvector's Windows instructions require Visual Studio C++ support and nmake, and use a Makefile.win; installation writes into PostgreSQL's installation and may require administrator privileges. See https://github.com/pgvector/pgvector#installation and https://www.postgresql.org/docs/18/extend-pgxs.html. Alternatively use a vetted Windows package or a separate WSL environment. Do not mix Windows binaries with Linux binaries.

Then in a disposable research database: `CREATE EXTENSION vector`; load a fixed dataset into vector columns; compute exact top-k with an audited sequential plan; create HNSW and IVFFlat indices separately with the same distance operator; vary parameters, capture EXPLAIN ANALYZE BUFFERS and full result IDs, and calculate Recall@10 against exact results. Repeat queries and compare latency distributions at matched recall; record index sizes, versions, parameters, data hashes and cache conditions. ANN filtering and result ties must be explicitly accounted for. This phase is pending: no pgvector performance has been measured.
