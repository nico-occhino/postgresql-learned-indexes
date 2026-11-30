-- Optional CPU training integration test. The trainer emits a real model
-- file and digest before this script runs in a disposable PostgreSQL server.
CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.4';
CREATE EXTENSION dli;
INSERT INTO lmi_research.models
VALUES ('trained-fixture', pg_read_binary_file(:'model_path'));

CREATE TABLE trained_rows(id int PRIMARY KEY, v halfvec(2) NOT NULL);
INSERT INTO trained_rows VALUES (1,'[1,0.1]'),(2,'[1,0.2]'),(3,'[0,1]'),(4,'[-1,0]');
CREATE INDEX trained_dli_idx ON trained_rows
  USING dli(v dli_research.dli_halfvec_cosine_ops)
  WITH (lists=4,model_name='trained-fixture',model_sha256=:'model_sha');
INSERT INTO trained_rows VALUES (5,'[1,0]');
SET enable_indexscan=off;
SET enable_indexonlyscan=off;
SET enable_bitmapscan=off;
CREATE TEMP TABLE oracle AS SELECT ARRAY(
  SELECT id FROM trained_rows ORDER BY v <=> '[1,0]'::halfvec LIMIT 5
) AS ids;
-- Assert the independent exact path before testing the forced ANN path.
DO $block$
DECLARE p json;
BEGIN
  EXECUTE $$EXPLAIN (FORMAT JSON) SELECT id FROM trained_rows ORDER BY v <=> '[1,0]'::halfvec LIMIT 5$$ INTO p;
  IF NOT jsonb_path_exists(p::jsonb,'$.**."Node Type" ? (@ == "Seq Scan")') THEN
    RAISE EXCEPTION 'fixture exact path was not a seq scan: %',p;
  END IF;
END $block$;

SET enable_seqscan=off;
SET enable_indexscan=on;
SET dli.probes=4;
DO $block$
DECLARE p json; got int[];
BEGIN
  EXECUTE $$EXPLAIN (FORMAT JSON) SELECT id FROM trained_rows ORDER BY v <=> '[1,0]'::halfvec LIMIT 5$$ INTO p;
  IF p #>> '{0,Plan,Plans,0,Index Name}' IS DISTINCT FROM 'trained_dli_idx' THEN
    RAISE EXCEPTION 'expected trained DLI path: %',p;
  END IF;
  SELECT ARRAY(SELECT id FROM trained_rows ORDER BY v <=> '[1,0]'::halfvec LIMIT 5) INTO got;
  IF got IS DISTINCT FROM (SELECT ids FROM oracle) THEN
    RAISE EXCEPTION 'trained model fixture mismatched exact order: %',got;
  END IF;
END $block$;

\pset format unaligned
\pset tuples_only on
\o native_logits.json
SELECT array_to_json(lmi_research.router_logits(payload,'[1,0]'::vector))
FROM lmi_research.models WHERE name='trained-fixture';
\o
