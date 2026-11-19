\if :{?build_mem}
\else
\set build_mem 1536MB
\endif
SET maintenance_work_mem=:'build_mem';
SET max_parallel_maintenance_workers=0;
SELECT clock_timestamp() AS t \gset
:ddl
INSERT INTO build_results
SELECT :'method',extract(epoch FROM clock_timestamp()-:'t'::timestamptz)*1000,
       pg_relation_size(:'index_name'),pg_relation_size(c.oid),
       CASE WHEN c.reltoastrelid=0 THEN 0 ELSE pg_total_relation_size(c.reltoastrelid) END,
       (regexp_match(pg_read_file('/proc/self/status'), 'VmHWM:\s+(\d+)'))[1]::int
FROM pg_class c WHERE c.oid=:'table_name'::regclass;
TABLE build_results;
