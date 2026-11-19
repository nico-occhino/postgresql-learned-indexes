CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.2';
CREATE TABLE exact_corpus (id int PRIMARY KEY, embedding vector(128) NOT NULL);
CREATE TABLE queries (id int PRIMARY KEY, embedding vector(128) NOT NULL);
\copy exact_corpus FROM corpus.csv WITH csv
\copy queries FROM queries.csv WITH csv
CREATE TABLE ivf_corpus AS TABLE exact_corpus;
CREATE TABLE hnsw_corpus AS TABLE exact_corpus;
CREATE TABLE lmi_corpus AS TABLE exact_corpus;
CREATE TABLE build_results(method text, ms double precision, index_bytes bigint, heap_bytes bigint, toast_bytes bigint);
SELECT clock_timestamp() AS t \gset
CREATE INDEX bench_ivf ON ivf_corpus USING ivfflat (embedding vector_cosine_ops) WITH (lists=8);
INSERT INTO build_results SELECT 'ivfflat',extract(epoch FROM clock_timestamp()-:'t'::timestamptz)*1000,pg_relation_size('bench_ivf'),pg_relation_size('ivf_corpus'),NULL;
SELECT clock_timestamp() AS t \gset
CREATE INDEX bench_hnsw ON hnsw_corpus USING hnsw (embedding vector_cosine_ops) WITH (m=16,ef_construction=64);
INSERT INTO build_results SELECT 'hnsw',extract(epoch FROM clock_timestamp()-:'t'::timestamptz)*1000,pg_relation_size('bench_hnsw'),pg_relation_size('hnsw_corpus'),NULL;
\copy lmi_research.models FROM model-registry.csv WITH csv
SELECT clock_timestamp() AS t \gset
CREATE INDEX bench_lmi ON lmi_corpus USING lmi (embedding lmi_research.lmi_cosine_ops) WITH (lists=8,model_name='benchmark');
INSERT INTO build_results SELECT 'lmi',extract(epoch FROM clock_timestamp()-:'t'::timestamptz)*1000,pg_relation_size('bench_lmi'),pg_relation_size('lmi_corpus'),NULL;
-- TOAST relation size includes its index and forks. Keep zero distinct from NULL.
UPDATE build_results b SET toast_bytes = CASE WHEN c.reltoastrelid=0 THEN 0 ELSE pg_total_relation_size(c.reltoastrelid) END
FROM pg_class c WHERE c.relname = CASE b.method WHEN 'ivfflat' THEN 'ivf_corpus' ELSE b.method || '_corpus' END;
ANALYZE;
\ir measure.sql

CALL run_point('exact',0,'exact_corpus',NULL);
CALL run_point('ivfflat',1,'ivf_corpus','bench_ivf');
CALL run_point('ivfflat',2,'ivf_corpus','bench_ivf');
CALL run_point('ivfflat',4,'ivf_corpus','bench_ivf');
CALL run_point('hnsw',40,'hnsw_corpus','bench_hnsw');
CALL run_point('hnsw',100,'hnsw_corpus','bench_hnsw');
CALL run_point('lmi',1,'lmi_corpus','bench_lmi');
CALL run_point('lmi',2,'lmi_corpus','bench_lmi');
CALL run_point('lmi',4,'lmi_corpus','bench_lmi');
CALL run_point('lmi',8,'lmi_corpus','bench_lmi');

DO $$
BEGIN
    IF (SELECT count(*) FROM observations) <> 1000 THEN
        RAISE EXCEPTION 'incomplete results';
    END IF;
    IF EXISTS (SELECT 1 FROM observations e JOIN observations l USING(qid)
               WHERE e.method='exact' AND l.method='lmi' AND l.effort=8 AND e.ids IS DISTINCT FROM l.ids) THEN
        RAISE EXCEPTION 'all-bucket LMI parity failed';
    END IF;
END
$$;

CREATE VIEW metrics AS
SELECT a.method, a.effort, a.qid, a.ms, a.ids,
       (SELECT count(*)/10.0 FROM unnest(a.ids[1:10]) i WHERE i=ANY(e.ids[1:10])) AS recall10,
       (SELECT count(*)/30.0 FROM unnest(a.ids[1:30]) i WHERE i=ANY(e.ids[1:30])) AS recall30
FROM observations a JOIN observations e USING (qid) WHERE e.method='exact';

\copy (SELECT * FROM metrics ORDER BY method,effort,qid) TO 'benchmark-queries.csv' CSV HEADER
\copy (SELECT * FROM plans ORDER BY method,effort,mode) TO 'benchmark-plans.csv' CSV HEADER
\copy build_results TO 'benchmark-builds.csv' CSV HEADER
\copy (SELECT method,effort,round(avg(recall10),4) AS recall10,round(avg(recall30),4) AS recall30,percentile_cont(.5) WITHIN GROUP (ORDER BY ms) AS p50_ms,percentile_cont(.95) WITHIN GROUP (ORDER BY ms) AS p95_ms,percentile_cont(.99) WITHIN GROUP (ORDER BY ms) AS p99_ms FROM metrics GROUP BY method,effort ORDER BY method,effort) TO 'benchmark-summary.csv' CSV HEADER
TABLE build_results;
