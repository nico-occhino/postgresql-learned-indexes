CREATE FUNCTION pg_temp.dli_temporal_preview(
    integer,bigint,bigint,integer[],double precision[],bigint[],boolean,boolean)
RETURNS integer[] AS '$libdir/vector', 'dli_temporal_preview'
LANGUAGE C STRICT IMMUTABLE;

DO $$
DECLARE
  levels int[] := ARRAY[1,1,2,2,5];
  logits float8[] := ARRAY[0,0,0,0,1000.0];
  sizes bigint[] := ARRAY[2,3,6,4,0];
BEGIN
  -- At arity 2 the level 2 priorities both equal the buffer's 1.
  -- Level 1 priorities are 0.5. The first two buckets cover 11 rows.
  IF pg_temp.dli_temporal_preview(2,7,5,levels,logits,sizes,false,false)
      IS DISTINCT FROM ARRAY[0,3] THEN
    RAISE EXCEPTION 'zero-based level scaling or whole-bucket overshoot changed';
  END IF;
  IF pg_temp.dli_temporal_preview(2,7,5,levels,logits,sizes,false,true)
      IS DISTINCT FROM ARRAY[0,3,4,1,2] THEN
    RAISE EXCEPTION 'exhaustive route did not visit every nonempty component';
  END IF;
  -- Density maxima tie at 2 across these two levels. The buffer's
  -- priority stays 1, and the tie chooses the first learned level.
  IF pg_temp.dli_temporal_preview(2,2,5,ARRAY[1,1,2,2],ARRAY[0.,0.,0.,0.],
       ARRAY[2,6,4,12],true,false)
      IS DISTINCT FROM ARRAY[1] THEN
    RAISE EXCEPTION 'population density or deterministic tie order changed';
  END IF;
  -- Empty buckets still influence the normalization of valid logits.
  IF pg_temp.dli_temporal_preview(2,2,1,ARRAY[2,2],ARRAY[0.,100.],
       ARRAY[3,0],false,false) IS DISTINCT FROM ARRAY[0,1] THEN
    RAISE EXCEPTION 'empty class was removed from softmax';
  END IF;
  IF pg_temp.dli_temporal_preview(2,9,4,'{}','{}','{}',false,false)
      IS DISTINCT FROM ARRAY[0] THEN
    RAISE EXCEPTION 'buffer-only underfill was not reported as a bounded route';
  END IF;
  IF pg_temp.dli_temporal_preview(2,9,0,'{}','{}','{}',false,true)
      IS DISTINCT FROM '{}'::int[] THEN
    RAISE EXCEPTION 'empty generation produced a bucket';
  END IF;
  BEGIN
    PERFORM pg_temp.dli_temporal_preview(2,1,0,ARRAY[2,1],ARRAY[0.,0.],
      ARRAY[1,1],false,false);
    RAISE EXCEPTION 'unordered level input accepted';
  EXCEPTION WHEN invalid_parameter_value THEN
    NULL;
  END;
  BEGIN
    PERFORM pg_temp.dli_temporal_preview(2,1,0,ARRAY[1],ARRAY['NaN'::float8],
      ARRAY[1],false,false);
    RAISE EXCEPTION 'nonfinite score accepted';
  EXCEPTION WHEN invalid_parameter_value THEN
    NULL;
  END;
END $$;
