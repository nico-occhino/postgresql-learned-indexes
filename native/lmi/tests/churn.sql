-- Exercise physical slot reuse. Preserve some live tuples on each heap page
-- so VACUUM does not truncate all deleted slots from the end of the relation.
SET lmi.cache_model=on;
SET lmi.probes=2;
SET enable_seqscan=off;
CREATE TABLE churn(id int PRIMARY KEY, v vector(2)) WITH (autovacuum_enabled=false);
INSERT INTO churn SELECT i, CASE WHEN i % 2=0 THEN '[1,0]'::vector ELSE '[0,1]'::vector END
FROM generate_series(1,2000) i;
CREATE INDEX churn_lmi ON churn USING lmi(v lmi_research.lmi_cosine_ops)
WITH (lists=2,model_name='fixture');
CREATE TEMP TABLE retired_tids AS SELECT ctid AS old_tid FROM churn WHERE id%2=0;
UPDATE churn SET v='[1,2]' WHERE id%7=1;
DELETE FROM churn WHERE id%2=0;
VACUUM churn;
INSERT INTO churn SELECT i, '[2,1]' FROM generate_series(2001,3000) i;
ANALYZE churn;
DO $$
DECLARE
    total int;
    plan json;
    reused int;
BEGIN
    SELECT count(*) INTO reused FROM churn JOIN retired_tids ON churn.ctid=old_tid WHERE id>2000;
    IF reused=0 THEN RAISE EXCEPTION 'fixture failed to exercise heap TID reuse'; END IF;
    EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM churn ORDER BY v <=> ''[1,0]'' LIMIT 5000' INTO plan;
    IF plan #>> '{0,Plan,Plans,0,Index Name}' IS DISTINCT FROM 'churn_lmi' THEN
        RAISE EXCEPTION 'churn failed to exercise native scan: %',plan;
    END IF;
    SELECT count(DISTINCT id) INTO total FROM
      (SELECT id FROM churn ORDER BY v <=> '[1,0]' LIMIT 5000) ordered
      WHERE id>2000 OR id%2=1;
    IF total<>2000 THEN RAISE EXCEPTION 'wrong live candidates after reuse: %',total; END IF;
    IF (SELECT count(*) FROM (SELECT id FROM churn ORDER BY v <=> '[1,0]' LIMIT 5000) q)<>total THEN
        RAISE EXCEPTION 'duplicate or obsolete rows after reuse';
    END IF;
    RAISE NOTICE 'Validated % reused heap TIDs', reused;
END
$$;
