#!/usr/bin/env bash
# Ubuntu 26.04 WSL. Extract dependencies privately rather than installing
# system packages. Use a private Unix socket and disable TCP entirely.
set -euo pipefail
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
base=$(mktemp -d /tmp/lmi-stage1.XXXXXXXX)
echo "Scratch: $base"
cd "$base"
apt-get download postgresql-18=18.6-0ubuntu0.26.04.1 postgresql-client-18=18.6-0ubuntu0.26.04.1 postgresql-server-dev-18=18.6-0ubuntu0.26.04.1 libpq5 libicu78 liburing2 libxml2-16 libnuma1 libldap2 libpam0g libxslt1.1
for pkg in ./*.deb; do dpkg-deb -x "$pkg" root; done
root="$base/root"
export LD_LIBRARY_PATH="$root/usr/lib/x86_64-linux-gnu"
bin="$root/usr/lib/postgresql/18/bin"
lib="$root/usr/lib/postgresql/18/lib"
share="$root/usr/share/postgresql/18"
headers="$root/usr/include/postgresql/18/server"
"$bin/postgres" --version
revision=f37c13f68b57d2c3472b2214fbcff699d6d34876
curl -fsSL --max-time 60 "https://codeload.github.com/pgvector/pgvector/tar.gz/$revision" | tar xz
vector="$base/pgvector-$revision"
if [[ ${1:-} == --learned ]]; then
    python3 "$src/fork/apply_overlay.py" "$vector"
fi
gcc -O2 -ffp-contract=off -fPIC -shared -I"$headers" -I"$root/usr/include/postgresql/internal" "$vector"/src/*.c -o "$lib/vector.so"
gcc -O2 -fPIC -shared -I"$headers" -I"$root/usr/include/postgresql/internal" "$src/lmi.c" -o "$lib/lmi.so"
cp "$vector/vector.control" "$share/extension/"
cp "$vector/sql/vector.sql" "$share/extension/vector--0.8.7.sql"
cp "$src"/extension/* "$share/extension/"
mkdir -m 700 socket
"$bin/initdb" -D "$base/data" -L "$share" --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null

stop() { "$bin/pg_ctl" -D "$base/data" -m fast -w stop; }
start() { "$bin/pg_ctl" -D "$base/data" -l "$base/server.log" -o "-h '' -k $base/socket" -w start; }
trap 'if test -f "$base/data/postmaster.pid"; then stop; fi' EXIT

start
"$bin/psql" -X -h "$base/socket" -d postgres -v ON_ERROR_STOP=1 -f "$src/tests/smoke.sql"
stop
start
"$bin/psql" -X -h "$base/socket" -d postgres -v ON_ERROR_STOP=1 -c 'SET enable_seqscan=off; SELECT lmi_check(ARRAY[1,8,3,4,5]);'
echo "PASS: native SQL and clean restart"
if [[ ${1:-} == --learned ]]; then
    "$bin/createdb" -h "$base/socket" lmi_learned
    model=$(python3 -c 'import struct; print(struct.pack("<4s3I12f",b"LMI1",2,2,2,1,0,0,1,0,0,1,0,0,1,0,0).hex())')
    "$bin/psql" -X -h "$base/socket" -d lmi_learned -v ON_ERROR_STOP=1 -v model="$model" -f "$src/tests/learned.sql" 2>&1 | tee "$base/learned.log"
    grep -F 'LMI route: probes=1 scored=2 fallbacks=0' "$base/learned.log"
    grep -F 'LMI route: probes=2 scored=4 fallbacks=0' "$base/learned.log"
    grep -Fq 'LMI model cache hit' "$base/learned.log"
    grep -Fq 'LMI model cache miss' "$base/learned.log"
    stop
    start
    "$bin/psql" -X -h "$base/socket" -d lmi_learned -v ON_ERROR_STOP=1 -c 'SET enable_seqscan=off; SET lmi.probes=2; SELECT learned_check(ARRAY[1,5,2,3]);'
    echo "PASS: learned routing, lifecycle and clean restart"
    # Coordinate two sessions with scratch-only markers. The writer commits
    # between the reader's two checks, so a repeatable-read snapshot must
    # retain the old result before observing the insert in a new transaction.
    learned_psql=("$bin/psql" -X -h "$base/socket" -d lmi_learned -v ON_ERROR_STOP=1)
    "${learned_psql[@]}" >snapshot.log 2>&1 <<'SQL' &
SET enable_seqscan=off;
SET lmi.probes=2;
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT learned_check(ARRAY[1,5,2,3]);
\! touch snapshot-ready
\! timeout 15 bash -c 'until [[ -f snapshot-committed ]]; do sleep .05; done'
SELECT learned_check(ARRAY[1,5,2,3]);
COMMIT;
SELECT learned_check(ARRAY[1,6,5,2,3]);
SQL
    reader=$!
    timeout 15 bash -c 'until [[ -f snapshot-ready ]]; do sleep .05; done'
    "${learned_psql[@]}" -c "INSERT INTO learned VALUES (6,'[9,1]');"
    touch snapshot-committed
    wait "$reader"
    echo 'PASS: repeatable-read scan across a committed concurrent insert'

    "${learned_psql[@]}" -c 'CHECKPOINT'
    "${learned_psql[@]}" -c 'REINDEX INDEX learned_idx'

    "${learned_psql[@]}" >interrupted.log 2>&1 <<'SQL' &
BEGIN;
INSERT INTO learned VALUES (7,'[10,1]');
\! touch inserted-uncommitted
SELECT pg_sleep(30);
ROLLBACK;
SQL
    interrupted=$!
    timeout 15 bash -c 'until [[ -f inserted-uncommitted ]]; do sleep .05; done'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    if wait "$interrupted"; then
        echo 'expected broken connection after immediate shutdown' >&2
        exit 1
    fi
    start
    "${learned_psql[@]}" -c 'SET enable_seqscan=off; SET lmi.probes=2; SELECT learned_check(ARRAY[1,6,5,2,3]);'
    echo 'PASS: WAL replay retains committed entries and hides interrupted insert'
    "${learned_psql[@]}" -f "$src/tests/churn.sql"

    "$bin/createdb" -h "$base/socket" lmi_half
    "$bin/psql" -X -h "$base/socket" -d lmi_half -v ON_ERROR_STOP=1 -v lmi_version=0.3 -v exact_scores=false -v model="$model" -f "$src/tests/halfvec.sql"
    "$bin/createdb" -h "$base/socket" lmi_exact_half
    "$bin/psql" -X -h "$base/socket" -d lmi_exact_half -v ON_ERROR_STOP=1 -v lmi_version=0.4 -v exact_scores=true -v model="$model" -f "$src/tests/halfvec.sql"

    # Keep the pre-delete snapshot active across VACUUM. Its second scan
    # must still find the old TID, whereas a fresh snapshot sees the insert.
    score_psql=("$bin/psql" -X -h "$base/socket" -d lmi_exact_half -v ON_ERROR_STOP=1 -c 'SET enable_seqscan=off; SET lmi.probes=2')
    "$bin/psql" -X -h "$base/socket" -d lmi_exact_half -v ON_ERROR_STOP=1 >score-snapshot.log 2>&1 <<'SQL' &
SET enable_seqscan=off;
SET lmi.probes=2;
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT score_check(ARRAY[1,2]);
\! touch score-ready
\! timeout 20 bash -c 'until [[ -f score-vacuumed ]]; do sleep .05; done'
SELECT score_check(ARRAY[1,2]);
COMMIT;
SELECT score_check(ARRAY[3,2]);
SQL
    score_reader=$!
    timeout 20 bash -c 'until [[ -f score-ready ]]; do sleep .05; done'
    "${score_psql[@]}" -c "BEGIN; DELETE FROM score_fixture WHERE id=1; INSERT INTO score_fixture VALUES (3,'[1.25,0.75]'); COMMIT;"
    "${score_psql[@]}" -c 'VACUUM score_fixture'
    touch score-vacuumed
    wait "$score_reader" || { cat score-snapshot.log; exit 1; }
    "${score_psql[@]}" -c 'VACUUM score_fixture'
    "${score_psql[@]}" -c "UPDATE lmi_research.models SET payload=set_byte(payload,63,0) WHERE name='fixture';"
    "${score_psql[@]}" -c 'CHECKPOINT' -c 'REINDEX INDEX score_fixture_lmi'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    start
    "${score_psql[@]}" -c 'SELECT score_check(ARRAY[3,2])'
    echo 'PASS: v0.4 concurrent VACUUM, scoring and replay of committed model generation'

    # Kill PostgreSQL after a replacement generation has been built inside an
    # uncommitted REINDEX. Recovery must keep the prior relation and model.
    old_relation=$("${score_psql[@]}" -qAtc "SELECT pg_relation_filepath('score_fixture_lmi')")
    "${score_psql[@]}" -f - >score-unpublished.log 2>&1 <<'SQL' &
BEGIN;
REINDEX INDEX score_fixture_lmi;
\! touch score-built-uncommitted
SELECT pg_sleep(30);
ROLLBACK;
SQL
    score_rebuild=$!
    timeout 20 bash -c 'until [[ -f score-built-uncommitted ]]; do sleep .05; done'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    if wait "$score_rebuild"; then
        echo 'expected broken connection before publication' >&2
        exit 1
    fi
    start
    test "$("${score_psql[@]}" -qAtc "SELECT pg_relation_filepath('score_fixture_lmi')")" = "$old_relation"
    "${score_psql[@]}" -c 'SELECT score_check(ARRAY[3,2])'
    echo 'PASS: unpublished v0.4 REINDEX leaves the prior generation queryable after WAL recovery'

    if [[ ${2:-} == --corruption ]]; then
        half_psql=("$bin/psql" -X -h "$base/socket" -d lmi_half -v ON_ERROR_STOP=1)
        relation=$("${half_psql[@]}" -Atc "SELECT pg_relation_filepath('half_fixture_lmi')")
        exact_relation=$("${score_psql[@]}" -qAtc "SELECT pg_relation_filepath('score_fixture_lmi')")
        stop
        # Disable cluster page checksums to test the model-specific digest.
        # This is a disposable cluster exclusively owned by this script.
        "$bin/pg_checksums" --disable -D "$base/data"
        python3 "$src/tests/corrupt_model.py" "$base" "$relation" 3
        python3 "$src/tests/corrupt_model.py" "$base" "$exact_relation" 4
        start
        if "${half_psql[@]}" -c "SET enable_seqscan=off; SELECT id FROM half_fixture ORDER BY v <=> '[3,0]' LIMIT 5" >"$base/model-corruption.log" 2>&1; then
            echo 'corrupted model unexpectedly scanned' >&2
            exit 1
        fi
        grep -F 'LMI model checksum mismatch' "$base/model-corruption.log"
        if "${score_psql[@]}" -c "SELECT score_check(ARRAY[3,2])" >"$base/v4-corruption.log" 2>&1; then
            echo 'corrupted v0.4 model unexpectedly scanned' >&2
            exit 1
        fi
        grep -F 'LMI model checksum mismatch' "$base/v4-corruption.log"
        echo 'PASS: v0.3 and v0.4 reject physically corrupted model pages'
    fi

    if [[ ${2:-} == --benchmark ]]; then
        "$bin/createdb" -h "$base/socket" lmi_benchmark
        python3 "$src/experiments/generate.py"
        "$bin/psql" -X -h "$base/socket" -d lmi_benchmark -v ON_ERROR_STOP=1 -f "$src/experiments/benchmark.sql" >benchmark.log 2>&1 || { tail -50 benchmark.log; exit 1; }
        python3 "$src/experiments/validate.py"
        cat benchmark-summary.csv benchmark-builds.csv
        echo "Benchmark artifacts: $base/benchmark-*.{csv,json,log}"
    fi
fi
