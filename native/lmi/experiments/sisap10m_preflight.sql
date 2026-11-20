CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.4';
CREATE TABLE exact_corpus(id int PRIMARY KEY, embedding halfvec(768) NOT NULL);
CREATE TABLE queries(id int PRIMARY KEY, embedding halfvec(768) NOT NULL);
\copy exact_corpus FROM 'corpus.copy' BINARY
\copy queries FROM 'queries.copy' BINARY
\copy lmi_research.models FROM 'model.csv' CSV
CREATE TABLE ivf_corpus AS TABLE exact_corpus;
CREATE TABLE hnsw_corpus AS TABLE exact_corpus;
CREATE TABLE lmi_corpus AS TABLE exact_corpus;
SET maintenance_work_mem='512MB';
SET max_parallel_maintenance_workers=0;
SET max_parallel_workers_per_gather=0;
SET jit=off;
SET track_io_timing=on;
SET benchmark.verify_timed_shape=on;
CREATE INDEX bench_ivf ON ivf_corpus USING ivfflat(embedding halfvec_cosine_ops) WITH (lists=128);
CREATE INDEX bench_hnsw ON hnsw_corpus USING hnsw(embedding halfvec_cosine_ops) WITH (m=16,ef_construction=64);
CREATE INDEX bench_lmi ON lmi_corpus USING lmi(embedding lmi_research.lmi_halfvec_cosine_ops)
    WITH (lists=3162,model_name='qdrant-accepted-10m',model_sha256=:'pin');
ANALYZE;
\ir measure.sql
CALL run_point('exact',0,'exact_corpus',NULL);
CALL run_point('ivfflat',16,'ivf_corpus','bench_ivf');
CALL run_point('hnsw',80,'hnsw_corpus','bench_hnsw');
SET lmi.cache_model=off;
CALL run_point('lmi',64,'lmi_corpus','bench_lmi');
CALL run_point('lmi',3162,'lmi_corpus','bench_lmi');
SET lmi.cache_model=on;
CALL run_point('lmi_cached',64,'lmi_corpus','bench_lmi');
CALL run_point('lmi_cached',3162,'lmi_corpus','bench_lmi');
\copy (SELECT * FROM observations ORDER BY method,effort,qid) TO 'results.csv' CSV HEADER
\copy (SELECT * FROM plans ORDER BY method,effort,mode) TO 'plans.csv' CSV HEADER
\set all_buckets 3162
\ir sisap300k_score_audit.sql
