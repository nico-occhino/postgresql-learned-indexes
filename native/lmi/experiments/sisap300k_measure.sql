SET max_parallel_workers_per_gather=0;
SET jit=off;
SET track_io_timing=on;
SET work_mem='96MB';
SET benchmark.verify_timed_shape=on;
\ir measure.sql
CALL run_point('exact',0,'exact_corpus',NULL);
CALL run_point('ivfflat',4,'ivf_corpus','bench_ivf');
CALL run_point('ivfflat',16,'ivf_corpus','bench_ivf');
CALL run_point('ivfflat',32,'ivf_corpus','bench_ivf');
CALL run_point('ivfflat',64,'ivf_corpus','bench_ivf');
CALL run_point('ivfflat',128,'ivf_corpus','bench_ivf');
CALL run_point('hnsw',40,'hnsw_corpus','bench_hnsw');
CALL run_point('hnsw',80,'hnsw_corpus','bench_hnsw');
CALL run_point('hnsw',160,'hnsw_corpus','bench_hnsw');
CALL run_point('hnsw',320,'hnsw_corpus','bench_hnsw');
SET lmi.cache_model=off;
CALL run_point('lmi',8,'lmi_corpus','bench_lmi');
CALL run_point('lmi',16,'lmi_corpus','bench_lmi');
CALL run_point('lmi',32,'lmi_corpus','bench_lmi');
CALL run_point('lmi',64,'lmi_corpus','bench_lmi');
CALL run_point('lmi',128,'lmi_corpus','bench_lmi');
CALL run_point('lmi',548,'lmi_corpus','bench_lmi');
SET lmi.cache_model=on;
CALL run_point('lmi_cached',8,'lmi_corpus','bench_lmi');
CALL run_point('lmi_cached',16,'lmi_corpus','bench_lmi');
CALL run_point('lmi_cached',32,'lmi_corpus','bench_lmi');
CALL run_point('lmi_cached',64,'lmi_corpus','bench_lmi');
CALL run_point('lmi_cached',128,'lmi_corpus','bench_lmi');
CALL run_point('lmi_cached',548,'lmi_corpus','bench_lmi');
\copy (SELECT * FROM observations ORDER BY method,effort,qid) TO 'results.csv' CSV HEADER
\copy (SELECT * FROM plans ORDER BY method,effort,mode) TO 'plans.csv' CSV HEADER
\copy build_results TO 'builds.csv' CSV HEADER
\copy (SELECT pg_database_size(current_database()) AS database_bytes, current_setting('shared_buffers') AS shared_buffers, current_setting('work_mem') AS work_mem, current_setting('track_io_timing') AS track_io_timing, version() AS postgres, (SELECT extversion FROM pg_extension WHERE extname='vector') AS pgvector, (SELECT extversion FROM pg_extension WHERE extname='lmi') AS lmi, (SELECT json_object_agg(indexname,indexdef) FROM pg_indexes WHERE indexname IN ('bench_ivf','bench_hnsw','bench_lmi')) AS index_definitions) TO 'environment.csv' CSV HEADER

\ir sisap300k_routes.sql
\ir sisap300k_score_audit.sql
