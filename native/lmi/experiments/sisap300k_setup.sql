CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.4';
CREATE TABLE exact_corpus(id int PRIMARY KEY, embedding :type(768) NOT NULL);
CREATE TABLE queries(id int PRIMARY KEY, embedding :type(768) NOT NULL);
\copy exact_corpus FROM 'corpus.copy' BINARY
\copy queries FROM 'queries.copy' BINARY
\copy lmi_research.models FROM '../model.csv' CSV
CREATE TABLE ivf_corpus AS TABLE exact_corpus;
CREATE TABLE hnsw_corpus AS TABLE exact_corpus;
CREATE TABLE lmi_corpus AS TABLE exact_corpus;
DO $$
BEGIN
    IF (SELECT count(*) FROM exact_corpus) <> 300000 OR (SELECT count(*) FROM queries) <> 140 THEN
        RAISE EXCEPTION 'unexpected input cardinality';
    END IF;
END
$$;
ANALYZE;
CREATE TABLE build_results(method text, ms float8, index_bytes bigint, heap_bytes bigint, toast_bytes bigint, backend_peak_rss_kib int);
