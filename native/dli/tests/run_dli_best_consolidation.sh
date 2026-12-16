#!/usr/bin/env bash
# Requires a disposable PostgreSQL runtime built with DLI_RECLAIM_TEST_FAULTS.
set -euo pipefail
runtime=$(realpath "$1")
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d /var/tmp/dli-best-consolidation.XXXXXXXX)
export LD_LIBRARY_PATH="$runtime/extra-libs:$runtime/usr/lib/x86_64-linux-gnu"
export PGHOST="$work/socket" PGDATABASE=postgres
bin="$runtime/usr/lib/postgresql/18/bin"
mkdir -m 700 "$PGHOST"
"$bin/initdb" -D "$work/db" -L "$runtime/usr/share/postgresql/18" --no-locale -E UTF8 \
    --auth-local=trust --auth-host=reject > "$work/initdb.log"
start() { "$bin/pg_ctl" -D "$work/db" -l "$work/server.log" -o "-h '' -k $PGHOST -c autovacuum=off" -w start; }
stop() { "$bin/pg_ctl" -D "$work/db" -m "$1" -w stop; }
trap 'if [[ -e "$work/db/postmaster.pid" ]]; then stop fast; fi' EXIT
start
echo "Consolidation evidence: $work"
psql=("$bin/psql" -X -v ON_ERROR_STOP=1)
"${psql[@]}" -f "$here/dli_best_consolidation.sql" > "$work/regression.log" 2>&1
stop immediate
start
"${psql[@]}" -c 'SELECT consolidation_check()' >> "$work/regression.log"
"${psql[@]}" >> "$work/regression.log" <<'SQL'
CREATE TABLE consolidation_flush(id int);
DO $$
DECLARE first_id int;
BEGIN
    FOR batch IN 15..18 LOOP
        first_id := (batch-1)*5000+1;
        INSERT INTO consolidation_heap
            SELECT i, ARRAY[1.0,i/100000.0,(i%311)/1000.0]::float8[]::halfvec
            FROM generate_series(first_id,first_id+4999) i;
        IF batch < 18 THEN
            PERFORM dli_research.compact_temporal('consolidation_idx',
                    CASE WHEN batch=15 THEN consolidation_model(10) END);
        END IF;
    END LOOP;
END $$;
CHECKPOINT;
SQL

before=$("${psql[@]}" -Atc "SELECT dli_research.temporal_status('consolidation_idx')->>'generation'")
PGAPPNAME=dli_best_consolidation_fault PGOPTIONS='-c dli_reclaim_test.pause=before_selector' \
    "${psql[@]}" -c 'SET dli.temporal_consolidate=on' \
    -c "SELECT dli_research.compact_temporal('consolidation_idx')" > "$work/fault.log" 2>&1 &
publisher=$!
ready=false
for _ in $(seq 1 300); do
    if [[ $("${psql[@]}" -Atc "SELECT count(*) FROM pg_stat_activity
                      WHERE application_name='dli_best_consolidation_fault' AND wait_event_type='Extension'") == 1 ]]; then
        ready=true
        break
    fi
    if ! kill -0 "$publisher" 2>/dev/null; then break; fi
    sleep .05
done
if [[ "$ready" != true ]]; then cat "$work/fault.log"; exit 1; fi
"${psql[@]}" -c 'INSERT INTO consolidation_flush VALUES (1)' >> "$work/regression.log"
stop immediate
if wait "$publisher"; then echo 'expected interrupted publisher'; exit 1; fi
start
after=$("${psql[@]}" -Atc "SELECT dli_research.temporal_status('consolidation_idx')->>'generation'")
test "$before" = "$after"
"${psql[@]}" -c 'SELECT consolidation_check(90000)' >> "$work/regression.log"
"${psql[@]}" -c 'SET dli.temporal_consolidate=on' -c \
    "SELECT 1/((dli_research.compact_temporal('consolidation_idx')->>'entries')::int=90000)::int" \
    >> "$work/regression.log"
stop immediate
start
"${psql[@]}" -c 'SELECT consolidation_check(90000)' >> "$work/regression.log"
echo 'PASS: E1-off and consolidation known answers, interrupted publication, retry and committed WAL recovery'
