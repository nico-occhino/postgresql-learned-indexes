# Sourced by the disposable WSL runner after publication.sql.
# The twin substitutes ordinary cancellation for crashes before commit.
cli_recovery_mode=${cli_recovery_mode:-crash}
cli_interrupt() {
    if [[ $cli_recovery_mode == crash ]]; then
        "$bin/pg_ctl" -D "$base/data" -m immediate -w stop >/dev/null
    else
        "${cli_native[@]}" -Atc "SELECT pg_cancel_backend(pid) FROM pg_stat_activity WHERE application_name='$1'" | grep -qx t
    fi
}
cli_restart() {
    if [[ $cli_recovery_mode == crash ]]; then
        start
    fi
}
cli_crash_committed() {
    if [[ $cli_recovery_mode == crash ]]; then
        cli_interrupt
        cli_restart
    fi
}
cli_small_model=$(python3 -c 'import struct; print(struct.pack("<4s3I12f",b"LMI1",2,2,2,1,0,0,1,0,0, 0,1,2,0, 0,0).hex())')
if [[ ${CLI_CENTROID_NATIVE:-0} == 1 ]]; then
    cli_small_model=$(python3 -c 'import struct; print(struct.pack("<4s3I4f",b"CLC1",2,0,2,0,1,1,0).hex())')
fi
"${cli_native[@]}" -v shrink_model="$cli_small_model" >cli-recovery.log 2>&1 <<'SQL'
ALTER TABLE cli_test_model ADD COLUMN shrink bytea;
UPDATE cli_test_model SET shrink=decode(:'shrink_model','hex');
CREATE FUNCTION cli_shrink(token text) RETURNS text LANGUAGE sql AS $$
    SELECT cli_research.maintenance_publish('cli_items_idx', token,
             (SELECT shrink FROM cli_test_model), ARRAY[1,2]::bigint[], ARRAY[]::bigint[], true)
$$;
CREATE TABLE cli_g3_baseline AS
    SELECT root, cli_research.maintenance_prepare('cli_items_idx') AS digest
    FROM cli_research.generations WHERE owner='cli_items_idx'::regclass;
CREATE FUNCTION cli_recovery_assert_old() RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    PERFORM cli_generation_assert(2);
    IF cli_research.maintenance_prepare('cli_items_idx') IS DISTINCT FROM
        (SELECT digest FROM cli_g3_baseline) THEN
        RAISE EXCEPTION 'pre-publication model or membership was changed by recovery';
    END IF;
    PERFORM set_config('cli.search_budget','1',true);
    PERFORM cli_assert(ARRAY[8]);
END
$$;
CHECKPOINT;
SQL

# Hold a row lock on the selector. The publisher appends immutable pages
# before attempting the row update. A transaction-ID wait and heap size
# growth together locate the process before the selector switch.
"${cli_native[@]}" >cli-lock-selector.log 2>&1 <<'SQL' &
SET application_name='cli-selector-locker';
BEGIN;
SELECT root FROM cli_research.generations WHERE owner='cli_items_idx'::regclass FOR UPDATE;
\! touch cli-selector-held
SELECT pg_sleep(90);
COMMIT;
SQL
cli_locker=$!
timeout 25 bash -c 'until [[ -f cli-selector-held ]]; do sleep .03; done'
cli_file=$("${cli_native[@]}" -Atc "SELECT pg_relation_filepath('cli_items_idx')")
cli_bytes_before=$(stat -c %s "$base/data/$cli_file")
"${cli_native[@]}" >cli-before-selector.log 2>&1 <<'SQL' &
SET application_name='cli-before-selector';
SELECT cli_research.maintenance_prepare('cli_items_idx') AS token \gset
SELECT cli_shrink(:'token');
SQL
cli_writer=$!
cli_wait_for() {
    local condition=$1
    local deadline=$((SECONDS + 25))
    until [[ $("${cli_native[@]}" -Atc "SELECT $condition") == t ]]; do
        if ((SECONDS >= deadline)); then
            echo "CLI wait expired for fixture condition: $condition" >&2
            return 1
        fi
        sleep .05
    done
}
cli_wait_for "EXISTS (SELECT 1 FROM pg_stat_activity WHERE application_name='cli-before-selector' AND wait_event_type='Lock' AND wait_event='transactionid')"
if (( $(stat -c %s "$base/data/$cli_file") <= cli_bytes_before )); then
    echo 'CLI did not write the replacement metadata before reaching the selector' >&2
    exit 1
fi
"${cli_native[@]}" -c 'SELECT pg_switch_wal()' >>cli-recovery.log
cli_interrupt cli-before-selector
if [[ $cli_recovery_mode == twin ]]; then
    cli_interrupt cli-selector-locker
fi
if wait "$cli_locker" || wait "$cli_writer"; then
    echo 'CLI fixture expected both interrupted sessions to fail' >&2
    exit 1
fi
cli_restart
"${cli_native[@]}" -c 'SELECT cli_recovery_assert_old()' >>cli-recovery.log
if [[ $cli_recovery_mode == crash ]]; then
    echo 'PASS: CLI recovery before selector update retains the old model and membership'
fi

# Now the function has returned, so its selector UPDATE ran. The
# enclosing transaction is still open when the server is killed.
"${cli_native[@]}" >cli-selector-uncommitted.log 2>&1 <<'SQL' &
SET application_name='cli-selector-uncommitted';
SELECT cli_research.maintenance_prepare('cli_items_idx') AS token \gset
BEGIN;
SELECT cli_shrink(:'token');
\! touch cli-selector-updated
SELECT pg_sleep(90);
COMMIT;
SQL
cli_writer=$!
timeout 25 bash -c 'until [[ -f cli-selector-updated ]]; do sleep .03; done'
grep -F published cli-selector-uncommitted.log
"${cli_native[@]}" -c 'SELECT pg_switch_wal()' >>cli-recovery.log
cli_interrupt cli-selector-uncommitted
if wait "$cli_writer"; then
    echo 'CLI fixture expected an interrupted publication transaction' >&2
    exit 1
fi
cli_restart
"${cli_native[@]}" >>cli-recovery.log 2>&1 <<'SQL'
SELECT cli_recovery_assert_old();
SELECT cli_research.maintenance_prepare('cli_items_idx') AS token \gset
BEGIN;
SELECT cli_shrink(:'token');
ROLLBACK;
SELECT cli_recovery_assert_old();
SQL
if [[ $cli_recovery_mode == crash ]]; then
    echo 'PASS: CLI recovery and explicit rollback discard uncommitted selector updates'
fi

"${cli_native[@]}" >>cli-recovery.log 2>&1 <<'SQL'
SELECT cli_research.maintenance_prepare('cli_items_idx') AS token \gset
BEGIN;
SET LOCAL synchronous_commit=off;
SELECT cli_shrink(:'token') AS outcome \gset
SELECT :'outcome' = 'published' AS did_publish \gset
\if :did_publish
\else
  SELECT 1/0;
\endif
COMMIT;
SQL
cli_committed_digest=$("${cli_native[@]}" -Atc "SELECT cli_research.maintenance_prepare('cli_items_idx')")
cli_crash_committed
"${cli_native[@]}" -v committed_digest="$cli_committed_digest" >>cli-recovery.log 2>&1 <<'SQL'
SELECT cli_generation_assert(3);
SELECT cli_research.maintenance_prepare('cli_items_idx') = :'committed_digest' AS matches \gset
\if :matches
\else
  SELECT 1/0;
\endif
SET cli.search_budget=1;
SET cli.trace_search=on;
SELECT cli_assert(ARRAY[8]);
CHECKPOINT;
INSERT INTO cli_items VALUES (9, '[1,0.125]', 0);
SQL
cli_crash_committed
"${cli_native[@]}" >>cli-recovery.log 2>&1 <<'SQL'
SELECT cli_generation_assert(3);
SET cli.search_budget=1;
SELECT cli_assert(ARRAY[9,8]);
SET cli.search_budget=100;
SELECT cli_assert(ARRAY[9,8,6,2,5,4,3]);
SQL
"${cli_native[@]}" -At <<'SQL' >cli-generation-evidence.txt
CREATE FUNCTION cli_fixture_generation(regclass) RETURNS text
AS '$libdir/vector' LANGUAGE C STRICT;
SELECT cli_fixture_generation('cli_items_idx');
SQL
if [[ $cli_recovery_mode == crash ]]; then
    "${cli_native[@]}" >>cli-recovery.log 2>&1 <<'SQL'
BEGIN;
-- The old root contains a valid but earlier generation. A selected
-- generation mismatch must error instead of opening that graph.
UPDATE cli_research.generations SET root=(SELECT root FROM cli_g3_baseline)
    WHERE owner='cli_items_idx'::regclass;
DO $$
BEGIN
    BEGIN
        PERFORM cli_ids('[1,0]', true);
        RAISE EXCEPTION 'CLI scan opened a mismatched generation root';
    EXCEPTION WHEN index_corrupted THEN
        NULL;
    END;
END
$$;
ROLLBACK;
SELECT cli_assert(ARRAY[9,8,6,2,5,4,3]);

CREATE FUNCTION cli_posting_fixture(regclass, text, bigint, bigint, int, int)
RETURNS text AS '$libdir/vector' LANGUAGE C STRICT;
DO $$
DECLARE
    root_block integer := (SELECT root FROM cli_research.generations WHERE owner='cli_items_idx'::regclass);
    block integer;
BEGIN
    -- This shrink fixture writes a one-page directory, a one-page LMI1
    -- model and the manifest in that physical order. Flip and restore
    -- one payload byte independently on each selected page.
    FOR block IN root_block-2..root_block LOOP
        PERFORM cli_posting_fixture('cli_items_idx', 'damage', 0, 0, 0, block);
        BEGIN
            PERFORM cli_ids('[1,0]', true);
            RAISE EXCEPTION 'CLI accepted damaged metadata at block %', block;
        EXCEPTION WHEN index_corrupted THEN
            NULL;
        END;
        PERFORM cli_posting_fixture('cli_items_idx', 'damage', 0, 0, 0, block);
    END LOOP;
END
$$;
SELECT cli_assert(ARRAY[9,8,6,2,5,4,3]);
SQL
grep -F 'generation=3 logits=2 buckets=1 slots=1 tombstones=0 visibility_probes=1 scored=1' cli-recovery.log
echo 'PASS: CLI recovery preserves the committed selector and later append, rejecting a torn selector'
fi
