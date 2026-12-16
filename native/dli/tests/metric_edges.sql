-- L2 and inner-product temporal indexes: opclass identity, zero and duplicate rows, NULL, exact parity.
\set ON_ERROR_STOP on
CREATE TABLE metric_edges(id int PRIMARY KEY, v halfvec(3));
INSERT INTO metric_edges
SELECT i, ARRAY[(i % 17) - 8, (i % 5) * 3 - 6, i % 11]::real[]::halfvec FROM generate_series(1, 400) i;
INSERT INTO metric_edges VALUES (401, '[0,0,0]'), (402, NULL), (403, '[500,-500,500]'), (404, '[1,2,3]'), (405, '[1,2,3]');
CREATE INDEX edges_l2 ON metric_edges USING dli (v dli_research.dli_halfvec_l2_ops) WITH (temporal=true, recycle_postings=true);
CREATE INDEX edges_ip ON metric_edges USING dli (v dli_research.dli_halfvec_ip_ops) WITH (temporal=true, recycle_postings=true);
CREATE FUNCTION edges_check(op text, idx text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE q halfvec; got float8[]; want float8[]; plan text; line text;
BEGIN
  FOREACH q IN ARRAY ARRAY['[1,2,3]','[-4,0,2]','[0,0,0]','[300,-1,7]']::halfvec[] LOOP
    PERFORM set_config('enable_indexscan','off',true), set_config('enable_bitmapscan','off',true), set_config('enable_seqscan','on',true);
    EXECUTE format('SELECT array_agg(d) FROM (SELECT v %s $1 d FROM metric_edges WHERE v IS NOT NULL ORDER BY 1 LIMIT 30) s', op) INTO want USING q;
    PERFORM set_config('enable_indexscan','on',true), set_config('enable_seqscan','off',true), set_config('dli.temporal_budget','100000',true);
    plan := '';
    FOR line IN EXECUTE format('EXPLAIN SELECT id FROM metric_edges ORDER BY v %s %L::halfvec LIMIT 30', op, q) LOOP plan := plan || line; END LOOP;
    IF position(idx IN plan) = 0 THEN RAISE EXCEPTION 'index % not used: %', idx, plan; END IF;
    EXECUTE format('SELECT array_agg(d) FROM (SELECT v %s $1 d FROM metric_edges ORDER BY v %s $1 LIMIT 30) s', op, op) INTO got USING q;
    IF got IS DISTINCT FROM want THEN RAISE EXCEPTION '% differs for %: % / %', idx, q, got, want; END IF;
  END LOOP;
END $$;
SELECT edges_check('<->', 'edges_l2'), edges_check('<#>', 'edges_ip');
INSERT INTO metric_edges VALUES (406, '[0,0,0]'), (407, '[900,900,-900]');
DELETE FROM metric_edges WHERE id % 7 = 0;
VACUUM (INDEX_CLEANUP ON) metric_edges;
SELECT edges_check('<->', 'edges_l2'), edges_check('<#>', 'edges_ip');
DROP TABLE metric_edges; DROP FUNCTION edges_check;
SELECT 'PASS: L2 and inner-product temporal scans match exact SQL' AS result;
