CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.3';
CREATE TABLE exact_corpus (id int PRIMARY KEY, embedding :type(768) NOT NULL);
CREATE TABLE queries (id int PRIMARY KEY, embedding :type(768) NOT NULL);
\copy exact_corpus FROM '../clip-corpus.csv' CSV
\copy queries FROM '../clip-queries.csv' CSV
\copy lmi_research.models FROM '../clip-model.csv' CSV
CREATE TABLE ivf_corpus AS TABLE exact_corpus;
CREATE TABLE hnsw_corpus AS TABLE exact_corpus;
CREATE TABLE lmi_corpus AS TABLE exact_corpus;
CREATE TABLE build_results(method text, ms double precision, index_bytes bigint, heap_bytes bigint, toast_bytes bigint);
SET maintenance_work_mem='128MB';
SET max_parallel_maintenance_workers=0;
SELECT clock_timestamp() AS t \gset
CREATE INDEX bench_ivf ON ivf_corpus USING ivfflat (embedding :pg_ops) WITH (lists=100);
INSERT INTO build_results SELECT 'ivfflat',extract(epoch FROM clock_timestamp()-:'t'::timestamptz)*1000,pg_relation_size('bench_ivf'),pg_relation_size('ivf_corpus'),0;
SELECT clock_timestamp() AS t \gset
CREATE INDEX bench_hnsw ON hnsw_corpus USING hnsw (embedding :pg_ops) WITH (m=16,ef_construction=64);
INSERT INTO build_results SELECT 'hnsw',extract(epoch FROM clock_timestamp()-:'t'::timestamptz)*1000,pg_relation_size('bench_hnsw'),pg_relation_size('hnsw_corpus'),0;
SELECT clock_timestamp() AS t \gset
CREATE INDEX bench_lmi ON lmi_corpus USING lmi (embedding :lmi_ops)
  WITH (lists=548,model_name='qdrant-v3-300k',model_sha256=:'pin');
INSERT INTO build_results SELECT 'lmi',extract(epoch FROM clock_timestamp()-:'t'::timestamptz)*1000,pg_relation_size('bench_lmi'),pg_relation_size('lmi_corpus'),0;
UPDATE build_results b SET toast_bytes = CASE WHEN c.reltoastrelid=0 THEN 0 ELSE pg_total_relation_size(c.reltoastrelid) END
FROM pg_class c WHERE c.relname = CASE b.method WHEN 'ivfflat' THEN 'ivf_corpus' ELSE b.method || '_corpus' END;
ANALYZE;
\ir measure.sql

CALL run_point('exact',0,'exact_corpus',NULL);
CALL run_point('ivfflat',4,'ivf_corpus','bench_ivf');
CALL run_point('ivfflat',16,'ivf_corpus','bench_ivf');
CALL run_point('ivfflat',64,'ivf_corpus','bench_ivf');
CALL run_point('hnsw',40,'hnsw_corpus','bench_hnsw');
CALL run_point('hnsw',100,'hnsw_corpus','bench_hnsw');
CALL run_point('lmi',8,'lmi_corpus','bench_lmi');
CALL run_point('lmi',32,'lmi_corpus','bench_lmi');
CALL run_point('lmi',128,'lmi_corpus','bench_lmi');
CALL run_point('lmi',548,'lmi_corpus','bench_lmi');

CREATE VIEW metrics AS
SELECT a.method, a.effort, a.qid, a.ms, a.ids,
       (SELECT count(*)/10.0 FROM unnest(a.ids[1:10]) i WHERE i=ANY(e.ids[1:10])) AS recall10,
       (SELECT count(*)/30.0 FROM unnest(a.ids[1:30]) i WHERE i=ANY(e.ids[1:30])) AS recall30
FROM observations a JOIN observations e USING (qid) WHERE e.method='exact';

\copy (SELECT * FROM metrics ORDER BY method,effort,qid) TO 'benchmark-queries.csv' CSV HEADER
\copy (SELECT * FROM plans ORDER BY method,effort,mode) TO 'benchmark-plans.csv' CSV HEADER
\copy build_results TO 'benchmark-builds.csv' CSV HEADER
\copy (SELECT method,effort,round(avg(recall10),4) AS recall10,round(avg(recall30),4) AS recall30,percentile_cont(.5) WITHIN GROUP (ORDER BY ms) AS p50_ms,percentile_cont(.95) WITHIN GROUP (ORDER BY ms) AS p95_ms,percentile_cont(.99) WITHIN GROUP (ORDER BY ms) AS p99_ms FROM metrics GROUP BY method,effort ORDER BY method,effort) TO 'benchmark-summary.csv' CSV HEADER
