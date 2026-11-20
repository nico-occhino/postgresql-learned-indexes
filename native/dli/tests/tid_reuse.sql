-- DLI-specific physical heap TID reuse regression. The posting left by a
-- deleted learned-base tuple must be removed before a later tuple reuses that
-- heap slot and is written into the mutable buffer list.
SET dli.probes=2;
SET enable_seqscan=off;
CREATE TABLE dli_churn(id int PRIMARY KEY, v vector(2)) WITH (autovacuum_enabled=false);
INSERT INTO dli_churn
SELECT i, CASE WHEN i % 2=0 THEN '[1,0]'::vector ELSE '[0,1]'::vector END
FROM generate_series(1,2000) i;
CREATE INDEX dli_churn_idx ON dli_churn USING dli(v dli_research.dli_cosine_ops)
WITH (lists=2,model_name='fixture');
CREATE TEMP TABLE dli_retired_tids AS SELECT ctid AS old_tid FROM dli_churn WHERE id%2=0;
UPDATE dli_churn SET v='[1,2]' WHERE id%7=1;
DELETE FROM dli_churn WHERE id%2=0;
VACUUM dli_churn;
INSERT INTO dli_churn SELECT i, '[2,1]' FROM generate_series(2001,3000) i;
ANALYZE dli_churn;
DO $$
DECLARE reused int; live_count int; distinct_count int; plan json;
BEGIN
  SELECT count(*) INTO reused FROM dli_churn JOIN dli_retired_tids ON dli_churn.ctid=old_tid WHERE id>2000;
  IF reused=0 THEN RAISE EXCEPTION 'DLI fixture did not reuse a heap TID'; END IF;
  EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM dli_churn ORDER BY v <=> ''[1,0]'' LIMIT 5000' INTO plan;
  IF plan #>> '{0,Plan,Plans,0,Index Name}' IS DISTINCT FROM 'dli_churn_idx' THEN
    RAISE EXCEPTION 'DLI TID-reuse query did not use its index: %', plan;
  END IF;
  SELECT count(*), count(DISTINCT id) INTO live_count, distinct_count
  FROM (SELECT id FROM dli_churn ORDER BY v <=> '[1,0]' LIMIT 5000) q;
  IF live_count<>2000 OR distinct_count<>2000 THEN
    RAISE EXCEPTION 'DLI returned stale/duplicate TIDs after reuse: count %, distinct %', live_count, distinct_count;
  END IF;
  RAISE NOTICE 'DLI validated % reused heap TIDs and % distinct live IDs', reused, distinct_count;
END
$$;
