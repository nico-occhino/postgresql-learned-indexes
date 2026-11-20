-- These two stored halfvecs have a strict SQL cosine ordering that is
-- reversed by the legacy normalized-halfvec inner product. Build with the
-- farther row and insert the nearer row so the result depends on scoring
-- both storage paths against the same unmodified query datum.
CREATE TABLE dli_half_fixture(id int PRIMARY KEY, v halfvec(2) NOT NULL);
INSERT INTO dli_half_fixture VALUES
  (2,'[2.025390625,3.302734375]'),
  (1,'[2.353515625,3.833984375]');

-- Freeze the exact order before the DLI index exists.
CREATE TEMP TABLE dli_half_oracle AS
  SELECT array_agg(id ORDER BY v <=> '[1.25,0.75]'::halfvec) AS ids,
         array_agg(id ORDER BY l2_normalize(v) <#> l2_normalize('[1.25,0.75]'::halfvec)) AS legacy
  FROM dli_half_fixture;

DELETE FROM dli_half_fixture WHERE id=1;
CREATE INDEX dli_half_fixture_idx ON dli_half_fixture
  USING dli(v dli_research.dli_halfvec_cosine_ops)
  WITH(lists=2,model_name='fixture');
INSERT INTO dli_half_fixture VALUES (1,'[2.353515625,3.833984375]');

SET enable_seqscan=off;
SET dli.probes=2;
SET dli.trace=on;
DO $$
DECLARE
  plan json;
  expected int[];
  legacy int[];
  actual int[];
  ordered_query constant text :=
    'SELECT id FROM dli_half_fixture ORDER BY v <=> ''[1.25,0.75]''::halfvec LIMIT 2';
BEGIN
  SELECT o.ids,o.legacy INTO expected,legacy FROM dli_half_oracle o;
  IF expected IS DISTINCT FROM ARRAY[1,2] OR legacy IS DISTINCT FROM ARRAY[2,1] THEN
    RAISE EXCEPTION 'halfvec fixture lost its strict scoring contrast: SQL %, legacy %',
      expected,legacy;
  END IF;
  EXECUTE 'EXPLAIN (FORMAT JSON) ' || ordered_query INTO plan;
  IF plan #>> '{0,Plan,Plans,0,Index Name}' IS DISTINCT FROM 'dli_half_fixture_idx' THEN
    RAISE EXCEPTION 'DLI halfvec index path was not selected: %', plan;
  END IF;
  EXECUTE 'SELECT ARRAY(' || ordered_query || ')' INTO actual;
  IF actual IS DISTINCT FROM expected THEN
    RAISE EXCEPTION 'DLI halfvec scoring disagreed with pre-index SQL: actual %, exact %',
      actual,expected;
  END IF;
END
$$;
