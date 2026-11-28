# Invoked by the disposable run_wsl.sh runner after native_am.sql and restart.
"${cli_native[@]}" >cli-mvcc.log 2>&1 <<'SQL'
CREATE TABLE cli_deleted_tid AS SELECT ctid AS tid FROM cli_items WHERE id=1;
CREATE TABLE cli_hot_tid AS SELECT ctid AS tid FROM cli_items WHERE id=4;
UPDATE cli_items SET payload=9 WHERE id=4;
DO $$
BEGIN
    IF (SELECT ctid FROM cli_items WHERE id=4) = (SELECT tid FROM cli_hot_tid) THEN
        RAISE EXCEPTION 'expected a new heap version for the non-key update';
    END IF;
END
$$;
SELECT pg_stat_force_next_flush();
BEGIN;
INSERT INTO cli_items VALUES (7, '[1,0.125]', 0);
SET LOCAL cli.search_budget=1;
SELECT cli_assert(ARRAY[1,7,2]);
ROLLBACK;
SQL
if [[ $("${cli_native[@]}" -At -c "SELECT n_tup_hot_upd FROM pg_stat_user_tables WHERE relname='cli_items'") != 1 ]]; then
    echo 'CLI fixture did not exercise a HOT update' >&2
    exit 1
fi

"${cli_native[@]}" >cli-mvcc-old.log 2>&1 <<'SQL' &
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM cli_items;
\! touch cli-old-ready
\! timeout 30 bash -c 'until [[ -f cli-old-read ]]; do sleep .03; done'
SET LOCAL cli.search_budget=1;
SET LOCAL cli.trace_search=on;
SELECT cli_assert(ARRAY[1,2]);
SET LOCAL cli.search_budget=100;
SELECT cli_assert(ARRAY[1,2,6,5,4,3]);
COMMIT;
SQL
cli_reader=$!
timeout 25 bash -c 'until [[ -f cli-old-ready ]]; do sleep .03; done'

"${cli_native[@]}" >>cli-mvcc.log 2>&1 <<'SQL'
DELETE FROM cli_items WHERE id=1;
UPDATE cli_items SET embedding='[0.625,1]' WHERE id=2;
VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) cli_items;
SET cli.search_budget=1;
SET cli.trace_search=on;
SELECT cli_assert(ARRAY[6,2,5,4,3]);
SQL
# The first bucket now has no visible candidates. Five live candidates in
# the next bucket must all be scored despite a soft budget of one.
grep -E 'buckets=2 slots=[0-9]+ tombstones=[0-9]+ visibility_probes=[0-9]+ scored=5$' cli-mvcc.log
touch cli-old-read
wait "$cli_reader"
grep -E 'buckets=1 slots=[0-9]+ tombstones=[0-9]+ visibility_probes=[0-9]+ scored=2$' cli-mvcc-old.log

"${cli_native[@]}" >>cli-mvcc.log 2>&1 <<'SQL'
VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) cli_items;
INSERT INTO cli_items VALUES (8, '[1,0.375]', 0);
DO $$
BEGIN
    IF (SELECT ctid FROM cli_items WHERE id=8) IS DISTINCT FROM (SELECT tid FROM cli_deleted_tid) THEN
        RAISE EXCEPTION 'CLI fixture did not reuse the deleted TID';
    END IF;
END
$$;
SET cli.search_budget=100;
SET cli.trace_search=on;
SELECT cli_assert(ARRAY[8,6,2,5,4,3]);
DO $$
BEGIN
    IF cli_ids('[1,0]', true) IS DISTINCT FROM cli_ids('[1,0]', false) THEN
        RAISE EXCEPTION 'CLI MVCC membership differs from independent exact order after TID reuse';
    END IF;
END
$$;
SQL
grep -E 'buckets=2 slots=[0-9]+ tombstones=[1-9][0-9]* visibility_probes=6 scored=6$' cli-mvcc.log
