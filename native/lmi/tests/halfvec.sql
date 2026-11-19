CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.3';
INSERT INTO lmi_research.models VALUES ('fixture',decode(:'model','hex'));
CREATE TABLE half_fixture(id int PRIMARY KEY, v halfvec(2));
INSERT INTO half_fixture VALUES (1,'[10,0]'),(2,'[2,1]'),(3,'[1,2]'),
 (4,'[0,9]'),(5,'[0,0]'),(6,NULL),(7,'[1,0.001]');
SELECT encode(sha256(decode(:'model','hex')),'hex') AS pin \gset
CREATE INDEX half_fixture_lmi ON half_fixture
  USING lmi(v lmi_research.lmi_halfvec_cosine_ops) WITH(lists=2,model_name='fixture',model_sha256=:'pin');
SET enable_seqscan=off;
SET lmi.probes=1;
DO $$
DECLARE
  result int[];
  plan json;
BEGIN
  EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM half_fixture ORDER BY v <=> ''[3,0]'' LIMIT 20' INTO plan;
  IF plan #>> '{0,Plan,Plans,0,Index Name}' IS DISTINCT FROM 'half_fixture_lmi' THEN
    RAISE EXCEPTION 'expected halfvec LMI path: %',plan;
  END IF;
  SELECT array_agg(id ORDER BY id) INTO result FROM
    (SELECT id FROM half_fixture ORDER BY v <=> '[3,0]' LIMIT 20) s;
  IF result IS DISTINCT FROM ARRAY[1,2,7] THEN RAISE EXCEPTION 'wrong half candidates: %',result; END IF;
  IF lmi_research.router_logits((SELECT payload FROM lmi_research.models WHERE name='fixture'),'[1,1]')
       IS DISTINCT FROM ARRAY[1,1]::real[] THEN RAISE EXCEPTION 'wrong raw logits'; END IF;
END
$$;

-- A changed registry payload must fail a pinned rebuild while the old
-- relation remains queryable. The valid but different binary changes bias.
UPDATE lmi_research.models SET payload=set_byte(payload,63,63) WHERE name='fixture';
DO $$
BEGIN
  BEGIN
    REINDEX INDEX half_fixture_lmi;
    RAISE EXCEPTION 'expected model digest mismatch';
  EXCEPTION WHEN invalid_parameter_value THEN
    IF SQLERRM <> 'LMI registry model does not match expected SHA-256' THEN RAISE; END IF;
  END;
END
$$;
INSERT INTO half_fixture VALUES (8,'[3,1]');
SET lmi.probes=2;
DO $$
BEGIN
  IF (SELECT count(*) FROM (SELECT id FROM half_fixture ORDER BY v <=> '[3,0]' LIMIT 20) s) <> 6 THEN
      RAISE EXCEPTION 'halfvec all-list visibility failed';
  END IF;
END
$$;
