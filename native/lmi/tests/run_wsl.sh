#!/usr/bin/env bash
# Ubuntu 26.04 WSL. Extract dependencies privately rather than installing
# system packages. Use a private Unix socket and disable TCP entirely.
set -euo pipefail
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
dli_src="$(dirname -- "$src")/dli"
cli_src="$(dirname -- "$src")/cli"
base=$(mktemp -d /tmp/lmi-stage1.XXXXXXXX)
echo "Scratch: $base"
cd "$base"
# PostgreSQL 18.6. By default the pinned Ubuntu packages; they left the Ubuntu archive on 9 December 2026 (18.7
# replaced them), so PG_RUNTIME may instead name a directory holding the sealed Task 4.3 PostgreSQL 18.6 runtime
# (the unpacked runtime.tar.gz of build 26336463: bin/, lib/, include/, share/). Either way the version is checked.
root="$base/root"
if [[ -n ${PG_RUNTIME:-} ]]; then
    cp -a "$PG_RUNTIME" "$root"
    export LD_LIBRARY_PATH="$root/lib"
    bin="$root/bin"
    lib="$root/lib/postgresql"
    share="$root/share/postgresql"
    headers="$root/include/postgresql/server"
    internal="$root/include/postgresql/internal"
else
    apt-get download postgresql-18=18.6-0ubuntu0.26.04.1 postgresql-client-18=18.6-0ubuntu0.26.04.1 postgresql-server-dev-18=18.6-0ubuntu0.26.04.1 libpq5 libicu78 liburing2 libxml2-16 libnuma1 libldap2 libpam0g libxslt1.1
    for pkg in ./*.deb; do dpkg-deb -x "$pkg" root; done
    export LD_LIBRARY_PATH="$root/usr/lib/x86_64-linux-gnu"
    bin="$root/usr/lib/postgresql/18/bin"
    lib="$root/usr/lib/postgresql/18/lib"
    share="$root/usr/share/postgresql/18"
    headers="$root/usr/include/postgresql/18/server"
    internal="$root/usr/include/postgresql/internal"
fi
"$bin/postgres" --version | grep -q ' 18\.6' || { echo "PostgreSQL 18.6 required: $("$bin/postgres" --version)" >&2; exit 1; }
"$bin/postgres" --version
revision=f37c13f68b57d2c3472b2214fbcff699d6d34876
curl -fsSL --max-time 60 "https://codeload.github.com/pgvector/pgvector/tar.gz/$revision" | tar xz
vector="$base/pgvector-$revision"
cli_fixture_sources=()
if [[ ${1:-} == --learned || ${1:-} == --cli-storage ]]; then
    python3 "$src/fork/apply_overlay.py" "$vector"
    cli_fixture_sources+=("$cli_src/tests/posting_fixture.c")
fi
reclaim_test_flags=()
if [[ ${DLI_RECLAIM_TEST_BUILD:-0} == 1 ]]; then
    reclaim_test_flags+=(-DDLI_RECLAIM_TEST_FAULTS)
fi
gcc "${reclaim_test_flags[@]}" -O2 -ffp-contract=off -fPIC -shared -I"$headers" -I"$internal" -I"$vector/src" "$vector"/src/*.c "${cli_fixture_sources[@]}" -o "$lib/vector.so"
gcc -O2 -fPIC -shared -I"$headers" -I"$internal" "$src/lmi.c" -o "$lib/lmi.so"
cp "$vector/vector.control" "$share/extension/"
cp "$vector/sql/vector.sql" "$share/extension/vector--0.8.7.sql"
cp "$src"/extension/* "$share/extension/"
cp "$dli_src"/extension/* "$share/extension/"
cp "$cli_src"/extension/* "$share/extension/"
mkdir -m 700 socket
"$bin/initdb" -D "$base/data" -L "$share" --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null

stop() { "$bin/pg_ctl" -D "$base/data" -m fast -w stop; }
start() { "$bin/pg_ctl" -D "$base/data" -l "$base/server.log" -o "-h '' -k $base/socket" -w start; }
trap 'if test -f "$base/data/postmaster.pid"; then stop; fi' EXIT

# WAL_CHECK=1: a streaming standby replays the whole run with wal_consistency_checking (every generic-WAL record
# carries a full-page image that the standby compares with its replayed page and stops on any difference); at the end
# the index files of both clusters are compared page by page (tests/wal_check_compare.py).
if [[ ${WAL_CHECK:-0} == 1 ]]; then
    cat >> "$base/data/postgresql.conf" <<'CONF'
wal_level = replica
max_wal_senders = 4
wal_keep_size = 256
wal_consistency_checking = 'all'
CONF
fi
start
if [[ ${WAL_CHECK:-0} == 1 ]]; then
    mkdir -m 700 "$base/standby-socket"
    "$bin/pg_basebackup" -h "$base/socket" -D "$base/standby" -R -X stream -c fast
    "$bin/pg_ctl" -D "$base/standby" -l "$base/standby.log" -o "-h '' -k $base/standby-socket" -w start
    trap 'if test -f "$base/data/postmaster.pid"; then stop; fi; if test -f "$base/standby/postmaster.pid"; then "$bin/pg_ctl" -D "$base/standby" -m fast -w stop; fi' EXIT
    echo "WAL_CHECK: standby streaming from the primary"
fi
"$bin/psql" -X -h "$base/socket" -d postgres -v ON_ERROR_STOP=1 -f "$src/tests/smoke.sql"
stop
start
"$bin/psql" -X -h "$base/socket" -d postgres -v ON_ERROR_STOP=1 -c 'SET enable_seqscan=off; SELECT lmi_check(ARRAY[1,8,3,4,5]);'
echo "PASS: native SQL and clean restart"

if [[ ${1:-} == --learned || ${1:-} == --cli-storage ]]; then
    "$bin/createdb" -h "$base/socket" cli_storage
    cli_psql=("$bin/psql" -X -h "$base/socket" -d cli_storage -v ON_ERROR_STOP=1)
    "${cli_psql[@]}" -f "$cli_src/tests/posting_fixture.sql" >cli-storage.log 2>&1 || {
        cat cli-storage.log >&2
        exit 1
    }
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    start
    "${cli_psql[@]}" <<'SQL'
DO $$
BEGIN
  IF (SELECT array_agg(label) FROM cli_posting_commits) IS DISTINCT FROM ARRAY['after-checkpoint'] THEN
    RAISE EXCEPTION 'CLI fixture heap commit did not survive recovery';
  END IF;
END
$$;
SELECT cli_posting_assert('cli_posting_mock', 17, first, '6000:3000:9000000') FROM cli_posting_anchors;
SELECT cli_posting_assert('cli_posting_mock', 21, other, '1:0:9') FROM cli_posting_anchors;
SQL
    if [[ ${2:-} == --corruption || ${1:-} == --cli-storage ]]; then
        "${cli_psql[@]}" <<'SQL'
SELECT cli_posting_fixture('cli_posting_mock', 'damage', 17, first, 0,
    (pg_relation_size('cli_posting_mock') / current_setting('block_size')::int - 1)::int)
FROM cli_posting_anchors;
DO $$
BEGIN
  BEGIN
    PERFORM cli_posting_fixture('cli_posting_mock', 'check', 17, first, 0, 0) FROM cli_posting_anchors;
    RAISE EXCEPTION 'CLI accepted a damaged data page';
  EXCEPTION WHEN index_corrupted THEN
    NULL;
  END;
END
$$;
SQL
    fi
    echo 'PASS: CLI posting append, ownership, tombstones, and WAL replay'

    "$bin/createdb" -h "$base/socket" cli_native
    cli_native=("$bin/psql" -X -h "$base/socket" -d cli_native -v ON_ERROR_STOP=1)
    cli_model=$(python3 - <<'PYMODEL'
import struct
h = 1024
w1 = [1, 0, 0, 1] + [0] * (h * 2 - 4)
w2 = [1] + [0] * h + [1] + [0] * (h - 2)
weights = w1 + [0] * h + w2 + [0, 0]
print(struct.pack(f"<4s3I{len(weights)}f", b"LMI1", 2, h, 2, *weights).hex())
PYMODEL
)
    if [[ ${CLI_CENTROID_NATIVE:-0} == 1 ]]; then
        cli_model=$(python3 -c 'import struct; print(struct.pack("<4s3I4f",b"CLC1",2,0,2,1,0,0,1).hex())')
    fi
    "${cli_native[@]}" -v model="$cli_model" -v centroid="${CLI_CENTROID_NATIVE:-0}" -f "$cli_src/tests/native_am.sql" >cli-native.log 2>&1 || {
        tail -80 cli-native.log >&2
        exit 1
    }
    grep -F 'generation=1 logits=2 buckets=1 slots=2 tombstones=0 visibility_probes=2 scored=2' cli-native.log
    stop
    start
    "${cli_native[@]}" -c "SET cli.search_budget=100; SELECT cli_assert(ARRAY[1,2,6,5,4,3]);"
    if [[ ${CLI_CENTROID_NATIVE:-0} == 1 ]]; then
        echo 'PASS: named C-CLI SQL scan, CLC1 reopen, and stored-halfvec exact parity'
    else
        echo 'PASS: named CLI SQL scan, multi-page LMI1 reopen, and stored-halfvec exact parity'
    fi
    # This fixture uses the runner's disposable connection and scratch directory.
    source "$cli_src/tests/mvcc.sh"
    echo 'PASS: CLI snapshot-visible membership, HOT, rollback, VACUUM and reused TID'

    cli_next_model=$(python3 -c 'import struct; print(struct.pack("<4s3I15f", b"LMI1", 2, 2, 3, 1,0,0,1,0,0, 1,0,0,1,2,0, 0,0,0).hex())')
    if [[ ${CLI_CENTROID_NATIVE:-0} == 1 ]]; then
        cli_next_model=$(python3 -c 'import struct; print(struct.pack("<4s3I6f",b"CLC1",2,0,3,-1,0,0,1,1,0).hex())')
    fi
    "${cli_native[@]}" -v next_model="$cli_next_model" -f "$cli_src/tests/publication.sql" >cli-publication.log 2>&1 || {
        cat cli-publication.log >&2
        exit 1
    }
    grep -F 'generation=2 logits=3 buckets=1 slots=1 tombstones=0 visibility_probes=1 scored=1' cli-publication.log
    echo 'PASS: CLI selector publication, stale preparation, MVCC deferral, and affected-only routing'
    twin="$base/cli-twin"
    mkdir -p -m 700 "$twin/socket"
    # Clone the closed cluster so both instances start with exactly the same
    # relation OIDs, physical locators and pre-publication layout.
    stop
    cp -a "$base/data" "$twin/data"
    start
    source "$cli_src/tests/recovery.sh"
    (
        base="$twin"
        cd "$base"
        cli_native=("$bin/psql" -X -h "$base/socket" -d cli_native -v ON_ERROR_STOP=1)
        cli_recovery_mode=twin
        trap 'if test -f "$base/data/postmaster.pid"; then stop; fi' EXIT
        start
        source "$cli_src/tests/recovery.sh"
    )
    cmp cli-generation-evidence.txt "$twin/cli-generation-evidence.txt"
    echo 'PASS: CLI recovered generation equals its never-crashed twin'
    if [[ ${CLI_CENTROID_NATIVE:-0} != 1 ]]; then
        source "$cli_src/tests/concurrency.sh"
    fi
    if [[ -n ${CLI_REPLICATION_TEST_PYTHON:-} ]]; then
        (
            cd "$src/../.."
            OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$CLI_REPLICATION_TEST_PYTHON" \
                -m native.cli.tests.replication_fixture --socket "$base/socket" \
                --scratch "$base/cli-replication-fixture"
        )
        echo 'PASS: CLI replication driver and independent validator on synthetic inputs'
    fi
    if [[ -n ${CLI_CENTROID_TEST_PYTHON:-} ]]; then
        "$bin/createdb" -h "$base/socket" centroid_publication
        (
            cd "$src/../.."
            OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$CLI_CENTROID_TEST_PYTHON" \
                -m native.cli.tests.centroid_publication --socket "$base/socket"
        )
        echo 'PASS: C-CLI growth-driven native DEDRIFT and unit-centroid validation'
    fi
    if [[ -n ${CLI_DEDRIFT_PYTHON:-} ]]; then
        "$bin/createdb" -h "$base/socket" cli_dedrift
        (
            cd "$src/../.."
            OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$CLI_DEDRIFT_PYTHON" \
                -m native.cli.tests.dedrift_publication --socket "$base/socket" \
                --out "${CLI_DEDRIFT_OUT:?}"
        )
        echo 'PASS: CLI entropy and CLI-I imbalance each drive native DEDRIFT publication'
    fi
    if [[ -n ${CLI_SMOKE_PREFIXES:-} ]]; then
        "$bin/createdb" -h "$base/socket" cli_smoke
        cli_smoke=("${CLI_SMOKE_PYTHON:?}" -m native.cli.tests.smoke --socket "$base/socket"
            --prefixes "$CLI_SMOKE_PREFIXES" --corpus "${CLI_SMOKE_CORPUS:?}" --out "${CLI_SMOKE_OUT:?}")
        if [[ ${CLI_CENTROID_NATIVE:-0} == 1 ]]; then
            cli_smoke+=(--centroid)
        fi
        (
            cd "$src/../.."
            OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "${cli_smoke[@]}"
        )
        stop
        start
        (
            cd "$src/../.."
            OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "${cli_smoke[@]}" --verify
        )
        echo 'PASS: CLI G6 W1, W3 and delete fixtures preserve correctness after restart'
    fi
    "${cli_native[@]}" -f "$cli_src/tests/selector_drop.sql"
    "$bin/createdb" -h "$base/socket" cli_upgrade
    "$bin/psql" -X -h "$base/socket" -d cli_upgrade -v ON_ERROR_STOP=1 \
        -f "$cli_src/tests/selector_drop_upgrade.sql"
    echo 'PASS: CLI transactional selector cleanup and 0.1 upgrade'
fi
if [[ ${1:-} == --learned ]]; then
    "$bin/createdb" -h "$base/socket" lmi_learned
    "$bin/psql" -X -h "$base/socket" -d lmi_learned -v ON_ERROR_STOP=1 -f "$dli_src/tests/temporal_route.sql"
    echo 'PASS: native temporal bucket selection and exhaustive control'
    model=$(python3 -c 'import struct; print(struct.pack("<4s3I12f",b"LMI1",2,2,2,1,0,0,1,0,0,1,0,0,1,0,0).hex())')
    alt_model=$(python3 -c 'import struct; print(struct.pack("<4s3I12f",b"LMI1",2,2,2,*([0.0]*10+[1.0,0.0])).hex())')
    "$bin/psql" -X -h "$base/socket" -d lmi_learned -v ON_ERROR_STOP=1 -v model="$model" -f "$src/tests/learned.sql" 2>&1 | tee "$base/learned.log"
    grep -F 'LMI route: probes=1 scored=2 fallbacks=0' "$base/learned.log"
    grep -F 'LMI route: probes=2 scored=4 fallbacks=0' "$base/learned.log"
    grep -Fq 'LMI model cache hit' "$base/learned.log"
    grep -Fq 'LMI model cache miss' "$base/learned.log"
    "$bin/psql" -X -h "$base/socket" -d lmi_learned -v ON_ERROR_STOP=1 -v model="$model" -v alt_model="$alt_model" -f "$dli_src/tests/buffer.sql" 2>&1 | tee "$base/dli-buffer.log"
    grep -F 'DLI route: learned_buckets=1 buffer_candidates=1' "$base/dli-buffer.log"
    grep -F 'DLI route: learned_buckets=2 buffer_candidates=2' "$base/dli-buffer.log"
    grep -F 'DLI route: learned_buckets=2 buffer_candidates=1' "$base/dli-buffer.log"
    stop
    start
    "$bin/psql" -X -h "$base/socket" -d lmi_learned -v ON_ERROR_STOP=1 -c 'SET enable_seqscan=off; SET dli.probes=2; SELECT dli_check(ARRAY[1,2,3,5]);'
    echo 'PASS: DLI buffer routing, MVCC mutations, VACUUM, REINDEX and clean restart'

    "$bin/psql" -X -h "$base/socket" -d lmi_learned -v ON_ERROR_STOP=1 -f "$dli_src/tests/halfvec.sql" 2>&1 | tee "$base/dli-halfvec.log"
    grep -Fq 'DLI route: learned_buckets=2 buffer_candidates=1 scored=2 fallbacks=0' "$base/dli-halfvec.log"
    echo 'PASS: DLI halfvec base and buffer use stored-value cosine scoring'

    # Verify the DLI buffer's committed page mutation is durable under WAL
    # replay, and an in-flight insertion interrupted before commit stays
    # invisible. This is intentionally a disposable cluster.
    dli_psql=("$bin/psql" -X -h "$base/socket" -d lmi_learned -v ON_ERROR_STOP=1)
    "${dli_psql[@]}" -f "$src/tests/parallel_ivfflat.sql" > "$base/parallel-ivfflat.log" 2>&1 || {
        tail -45 "$base/parallel-ivfflat.log"
        exit 1
    }
    grep -Eq 'using [1-9][0-9]* parallel workers' "$base/parallel-ivfflat.log"
    echo 'PASS: ordinary halfvec IVFFlat parallel build and named scan'

    "${dli_psql[@]}" -v alt_model="$alt_model" -f "$dli_src/tests/rebuild.sql" 2>&1 | tee "$base/dli-rebuild.log"
    grep -Fq 'DLI route: learned_buckets=1 buffer_candidates=1 scored=4 fallbacks=0' "$base/dli-rebuild.log"
    grep -Fq 'DLI route: learned_buckets=2 buffer_candidates=0 scored=4 fallbacks=0' "$base/dli-rebuild.log"
    echo 'PASS: DLI controlled rebuild, explicit rollback and repeated buffer drain'
    # Place one committed tuple in the fresh post-REINDEX buffer so recovery
    # must replay that DLI posting. The rebuild fixture checkpoints before its
    # last committed REINDEX, so recovery also covers that model generation.
    "${dli_psql[@]}" -c "INSERT INTO dli_fixture VALUES (8, '[0.3,0.9]')"
    "${dli_psql[@]}" >dli-interrupted.log 2>&1 <<'SQL' &
BEGIN;
INSERT INTO dli_fixture VALUES (7, '[0.8,0.6]');
\! touch dli-insert-uncommitted
SELECT pg_sleep(30);
ROLLBACK;
SQL
    dli_interrupted=$!
    timeout 15 bash -c 'until [[ -f dli-insert-uncommitted ]]; do sleep .05; done'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    if wait "$dli_interrupted"; then
        echo 'expected broken DLI connection after immediate shutdown' >&2
        exit 1
    fi
    start
    "${dli_psql[@]}" -f - <<'SQL'
SET enable_seqscan=off;
SET dli.probes=2;
DO $$
DECLARE expected_ids int[];
BEGIN
  expected_ids := dli_exact_ids('[1,0]'::vector);
  IF array_position(expected_ids,8) IS NULL OR array_position(expected_ids,7) IS NOT NULL THEN
    RAISE EXCEPTION 'DLI recovery heap membership is incorrect: %', expected_ids;
  END IF;
  PERFORM dli_check(expected_ids);
END
$$;
SQL
    echo 'PASS: DLI committed buffer WAL replay and interrupted insert invisibility'

    "${dli_psql[@]}" -c 'SET enable_seqscan=off; SET dli.probes=1; SELECT dli_rebuild_check(ARRAY[2,3]); SET dli.probes=2; SELECT dli_rebuild_check(ARRAY[2,3,4,1]);'
    echo 'PASS: DLI reopened the committed replacement model and rebuilt postings after crash'

    # A separate publication fixture stages real WAL-backed descriptor pages.
    # Its ordinary SQL row is the commit boundary; v5 index paths ignore them.

    "${dli_psql[@]}" -f "$dli_src/tests/publication.sql"
    "${dli_psql[@]}" -c 'CHECKPOINT'
    "${dli_psql[@]}" >publication-snapshot.log 2>&1 <<'SQL' &
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT publication_check(1);
\! touch publication-read-ready
\! timeout 20 bash -c 'until [[ -f publication-committed ]]; do sleep .05; done'
DO $$
BEGIN
  IF (SELECT generation FROM publication_selector) <> 1 THEN
    RAISE EXCEPTION 'fixture lost its old heap snapshot';
  END IF;
END $$;
SELECT publication_check(2);
COMMIT;
SQL
    publication_reader=$!
    timeout 20 bash -c 'until [[ -f publication-read-ready ]]; do sleep .05; done'
    "${dli_psql[@]}" -c "UPDATE publication_selector SET generation=2,root=dli_fixture_stage('publication_idx',2)"
    touch publication-committed
    wait "$publication_reader" || { cat publication-snapshot.log; exit 1; }
    echo 'PASS: transactional DLI root selection with an older query snapshot'

    "${dli_psql[@]}" -qAt >publication-interrupted.log 2>&1 <<'SQL' &
BEGIN;
UPDATE publication_selector SET generation=3,root=dli_fixture_stage('publication_idx',3);
SELECT publication_check(3);
\o publication-private-root
SELECT root FROM publication_selector;
\o
\! touch publication-open
SELECT pg_sleep(30);
ROLLBACK;
SQL
    publication_writer=$!
    timeout 20 bash -c 'until [[ -f publication-open ]]; do sleep .05; done'
    private_root=$(cat publication-private-root)
    [[ "$private_root" =~ ^[0-9]+$ ]]
    # Commit a later WAL record with synchronous_commit on. The interrupted
    # publisher's physical page is therefore replayable, even though its SQL
    # selector update is never committed.
    "${dli_psql[@]}" -c 'SET synchronous_commit=on' -c 'INSERT INTO publication_flush VALUES (1)'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    if wait "$publication_writer"; then
        echo 'expected broken connection during staged generation publication' >&2
        exit 1
    fi
    start
    "${dli_psql[@]}" -v private_root="$private_root" -f - <<'SQL'
SELECT publication_check(2);
SELECT dli_fixture_validate('publication_idx',root,generation) FROM publication_previous;
SELECT dli_fixture_validate('publication_idx',:private_root,3);
SQL
    echo 'PASS: WAL replay preserves old and staged pages and selects only the committed descriptor'
    "${dli_psql[@]}" -f "$dli_src/tests/postings.sql"
    echo 'PASS: sealed halfvec postings preserve all untouched component pages'
    "${dli_psql[@]}" -f "$dli_src/tests/hierarchy.sql"
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    start
    "${dli_psql[@]}" -c 'SELECT hierarchy_check(2); SELECT hierarchy_check(3); SELECT hierarchy_check_reuse(); SELECT hierarchy_check_route(2); SELECT hierarchy_check_route(3); SELECT hierarchy_check(6); SELECT hierarchy_check_model_reuse();'
    echo 'PASS: both generations reopen with persisted model and bucket roots after WAL recovery'

    # The descriptor test above proved selector mechanics. Here the selected
    # page graph contains real model bytes and vectors at both learned levels.
    "${dli_psql[@]}" -qAt >hierarchy-interrupted.log 2>&1 <<'SQL' &
BEGIN;
\o hierarchy-private-root
SELECT hierarchy_prepare_next();
\o
SELECT hierarchy_check_selected(4);
\! touch hierarchy-publisher-open
SELECT pg_sleep(30);
ROLLBACK;
SQL
    hierarchy_writer=$!
    timeout 20 bash -c 'until [[ -f hierarchy-publisher-open ]]; do sleep .05; done'
    private_hierarchy=$(cat hierarchy-private-root)
    [[ "$private_hierarchy" =~ ^[0-9]+$ ]]
    "${dli_psql[@]}" -c 'SET synchronous_commit=on' -c 'INSERT INTO publication_flush VALUES (2)'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    if wait "$hierarchy_writer"; then
        echo 'expected broken hierarchy publisher after immediate shutdown' >&2
        exit 1
    fi
    start
    "${dli_psql[@]}" -v private_root="$private_hierarchy" -f - <<'SQL'
SELECT hierarchy_check_selected(3);
DO $$
BEGIN
  IF EXISTS (SELECT FROM hierarchy_roots WHERE generation=4) THEN
    RAISE EXCEPTION 'uncommitted hierarchy became visible';
  END IF;
END $$;
WITH query AS (SELECT (ARRAY[1.]::float8[] || array_fill(0::float8,ARRAY[767]))::halfvec AS v)
SELECT 1 / (count(*)=24 AND bool_and(s.score=(h.v <=> q.v)))::int AS staged_postings_replayed
FROM query q CROSS JOIN LATERAL dli_fixture_hierarchy_scores('posting_idx',:private_root,4,q.v) s
JOIN posting_heap h ON h.ctid=s.heap_tid;
SQL
    echo 'PASS: WAL replays staged temporal hierarchy pages without publishing the interrupted generation'

    "${dli_psql[@]}" -f "$dli_src/tests/mutable_buffer.sql"
    echo 'PASS: bounded and exhaustive routing compose the active buffer with real learned levels'
    "${dli_psql[@]}" -c 'SELECT mutable_append(21,40)' >dli-mutable-writer-one.log 2>&1 &
    mutable_one=$!
    "${dli_psql[@]}" -c 'SELECT mutable_append(41,60)' >dli-mutable-writer-two.log 2>&1 &
    mutable_two=$!
    wait "$mutable_one" || { cat dli-mutable-writer-one.log; exit 1; }
    wait "$mutable_two" || { cat dli-mutable-writer-two.log; exit 1; }
    "${dli_psql[@]}" -c 'SELECT mutable_check(60,61)' -c 'CHECKPOINT' -c 'SELECT mutable_append(61,61)'
    "${dli_psql[@]}" >dli-mutable-interrupted.log 2>&1 <<'SQL' &
BEGIN;
SELECT mutable_append(1001,1001);
\! touch dli-mutable-open
SELECT pg_sleep(30);
ROLLBACK;
SQL
    mutable_interrupted=$!
    timeout 20 bash -c 'until [[ -f dli-mutable-open ]]; do sleep .05; done'
    "${dli_psql[@]}" -c 'SET synchronous_commit=on' -c 'INSERT INTO publication_flush VALUES (3)'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    if wait "$mutable_interrupted"; then
        echo 'expected broken mutable-buffer writer after immediate shutdown' >&2
        exit 1
    fi
    start
    "${dli_psql[@]}" -c 'SELECT mutable_check(61,63)'
    echo 'PASS: mutable posting pages preserve concurrent appends and WAL replay without exposing aborted heap rows'

    "${dli_psql[@]}" -f "$dli_src/tests/prune_postings.sql"
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    start
    "${dli_psql[@]}" -c 'SELECT prune_check_reused_tids()'
    echo 'PASS: temporal pruning preserves live scores and rejects stale postings at reused TIDs after recovery'

    "${dli_psql[@]}" -f "$dli_src/tests/temporal_am.sql" > temporal-am.log 2>&1 || { cat temporal-am.log; exit 1; }
    grep -Fq 'Temporal DLI route: posting_slots=262 scored=240 fallbacks=0' temporal-am.log
    "${dli_psql[@]}" > temporal-am-open.log 2>&1 <<'SQL' &
BEGIN;
INSERT INTO temporal_heap VALUES (302,'[1,0,0]',0);
\! touch temporal-am-open
SELECT pg_sleep(30);
ROLLBACK;
SQL
    temporal_writer=$!
    timeout 20 bash -c 'until [[ -f temporal-am-open ]]; do sleep .05; done'
    "${dli_psql[@]}" -c 'SET synchronous_commit=on' -c 'INSERT INTO publication_flush VALUES (4)'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    if wait "$temporal_writer"; then
        echo 'expected broken temporal AM writer after immediate shutdown' >&2
        exit 1
    fi
    start
    "${dli_psql[@]}" -c 'SELECT temporal_check(241)'
    echo 'PASS: named temporal AM scans preserve MVCC, VACUUM, reused TIDs, REINDEX, and crash visibility'

    "${dli_psql[@]}" > temporal-am-snapshot.log 2>&1 <<'SQL' &
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT temporal_check(241);
\! touch temporal-snapshot-open
\! timeout 20 bash -c 'until [[ -f temporal-snapshot-mutated ]]; do sleep .05; done'
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM temporal_heap WHERE id=201) OR
     EXISTS (SELECT FROM temporal_heap WHERE id=401) THEN
    RAISE EXCEPTION 'temporal repeatable-read fixture lost its snapshot';
  END IF;
END $$;
SELECT temporal_check(241);
COMMIT;
DO $$
BEGIN
  IF EXISTS (SELECT FROM temporal_heap WHERE id=201) OR
     NOT EXISTS (SELECT FROM temporal_heap WHERE id=401) THEN
    RAISE EXCEPTION 'fresh temporal snapshot did not see the committed change';
  END IF;
END $$;
SELECT temporal_check(241);
SQL
    temporal_reader=$!
    timeout 20 bash -c 'until [[ -f temporal-snapshot-open ]]; do sleep .05; done'
    "${dli_psql[@]}" -c "BEGIN; DELETE FROM temporal_heap WHERE id=201; INSERT INTO temporal_heap VALUES (401,'[1,0.13,0.01]',0); COMMIT"
    "${dli_psql[@]}" -c 'VACUUM temporal_heap'
    touch temporal-snapshot-mutated
    wait "$temporal_reader" || { cat temporal-am-snapshot.log; exit 1; }
    "${dli_psql[@]}" -c "INSERT INTO temporal_heap SELECT i,'[1,0.11,0.13]',0 FROM generate_series(402,421)i" > temporal-am-writer-one.log 2>&1 &
    temporal_one=$!
    "${dli_psql[@]}" -c "INSERT INTO temporal_heap SELECT i,'[1,0.15,0.14]',0 FROM generate_series(422,441)i" > temporal-am-writer-two.log 2>&1 &
    temporal_two=$!
    wait "$temporal_one" || { cat temporal-am-writer-one.log; exit 1; }
    wait "$temporal_two" || { cat temporal-am-writer-two.log; exit 1; }
    "${dli_psql[@]}" -c 'SELECT temporal_check(281)'
    echo 'PASS: native temporal index preserves older snapshots across concurrent VACUUM and preserves both writers'

    "${dli_psql[@]}" -f "$dli_src/tests/compact_temporal.sql" > temporal-compaction.log 2>&1 || { tail -70 temporal-compaction.log; exit 1; }
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    start
    "${dli_psql[@]}" -c 'SELECT compact_check(59990)'
    "${dli_psql[@]}" -c 'SELECT 1 / (compact_census_check(13,true) = census)::int FROM compact_census_before_restart'
    "${dli_psql[@]}" -c 'SELECT 1 / (compact_planner_cost(2000) = low AND compact_planner_cost(2147483647) = high)::int FROM compact_planner_before_restart'
    echo 'PASS: page census reconciles current and fallback roots, protects rollback orphans, and agrees after crash recovery'
    echo 'PASS: named multilevel SQL scans preserve selective publication, router reuse, VACUUM and WAL replay'

    "${dli_psql[@]}" -c "INSERT INTO compact_heap SELECT i, '[1,0.2,0.3]' FROM generate_series(60001,65000)i"
    "${dli_psql[@]}" -c 'CHECKPOINT'
    "${dli_psql[@]}" > temporal-compactor-open.log 2>&1 <<'SQL' &
BEGIN;
SELECT dli_research.compact_temporal('compact_index');
SELECT compact_check(64990);
\! touch temporal-compactor-open
SELECT pg_sleep(30);
ROLLBACK;
SQL
    compactor=$!
    timeout 30 bash -c 'until [[ -f temporal-compactor-open ]]; do sleep .05; done'
    "${dli_psql[@]}" -c 'SET synchronous_commit=on' -c 'INSERT INTO publication_flush VALUES (5)'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    if wait "$compactor"; then
        echo 'expected interrupted native temporal compaction' >&2
        exit 1
    fi
    start
    "${dli_psql[@]}" -f - <<'SQL'
DO $$
BEGIN
  IF (SELECT generation FROM dli_research.temporal_generations WHERE index_oid='compact_index'::regclass) <> 13 THEN
    RAISE EXCEPTION 'interrupted compactor changed the live selector';
  END IF;
END $$;
SELECT compact_check(64990);
SELECT dli_research.compact_temporal('compact_index');
SELECT compact_check(64990);
SQL
    echo 'PASS: interrupted real temporal publication keeps the prior buffer selected and can be retried'

    "${dli_psql[@]}" > temporal-compaction-snapshot.log 2>&1 <<'SQL' &
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM publication_flush;
\! touch temporal-compaction-snapshot-ready
\! timeout 30 bash -c 'until [[ -f temporal-compaction-snapshot-published ]]; do sleep .05; done'
SELECT compact_check(64990);
COMMIT;
SELECT compact_check(69989);
SQL
    old_snapshot=$!
    timeout 30 bash -c 'until [[ -f temporal-compaction-snapshot-ready ]]; do sleep .05; done'
    "${dli_psql[@]}" -c "DELETE FROM compact_heap WHERE id=500" \
       -c "INSERT INTO compact_heap SELECT i, '[1,0.2,0.3]' FROM generate_series(65001,70000)i" \
       -c "SELECT dli_research.compact_temporal('compact_index')"
    touch temporal-compaction-snapshot-published
    wait "$old_snapshot" || { cat temporal-compaction-snapshot.log; exit 1; }
    echo 'PASS: the latest published graph preserves an older heap snapshot across selective compaction'

    # A repeatable-read scan must retain the deleted tuple's index TID while a
    # writer inserts a replacement and VACUUM runs on a different backend.
    "${dli_psql[@]}" >dli-snapshot.log 2>&1 <<'SQL' &
SET enable_seqscan=off;
SET dli.probes=2;
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT dli_check(ARRAY[1,2,3,8,5]);
\! touch dli-snapshot-ready
\! timeout 20 bash -c 'until [[ -f dli-snapshot-mutated ]]; do sleep .05; done'
SELECT dli_check(ARRAY[1,2,3,8,5]);
COMMIT;
SELECT dli_check(ARRAY[1,2,9,3,8]);
SQL
    dli_reader=$!
    timeout 20 bash -c 'until [[ -f dli-snapshot-ready ]]; do sleep .05; done'
    "${dli_psql[@]}" -c "BEGIN; DELETE FROM dli_fixture WHERE id=5; INSERT INTO dli_fixture VALUES (9, '[0.8,0.6]'); COMMIT"
    "${dli_psql[@]}" -c 'VACUUM dli_fixture'
    touch dli-snapshot-mutated
    wait "$dli_reader" || { cat dli-snapshot.log; exit 1; }
    echo 'PASS: DLI repeatable-read snapshot across concurrent delete/insert and VACUUM'

    # Two independent backends append to the same DLI buffer concurrently.
    # The full-route scan should expose every committed row exactly once.
    "${dli_psql[@]}" >dli-writer-1.log 2>&1 <<'SQL' &
INSERT INTO dli_fixture SELECT i, '[0.99,0.1]' FROM generate_series(10,109) i;
SQL
    dli_writer1=$!
    "${dli_psql[@]}" >dli-writer-2.log 2>&1 <<'SQL' &
INSERT INTO dli_fixture SELECT i, '[0.95,0.2]' FROM generate_series(110,209) i;
SQL
    dli_writer2=$!
    wait "$dli_writer1" || { cat dli-writer-1.log; exit 1; }
    wait "$dli_writer2" || { cat dli-writer-2.log; exit 1; }
    "${dli_psql[@]}" -f - <<'SQL'
SET enable_seqscan=off;
SET dli.probes=2;
DO $$
DECLARE scanned int; unique_ids int; live_rows int;
BEGIN
  SELECT count(*), count(DISTINCT id) INTO scanned, unique_ids
  FROM (SELECT id FROM dli_fixture ORDER BY embedding <=> '[1,0]' LIMIT 1000) q;
  SELECT count(*) INTO live_rows FROM dli_fixture;
  IF scanned <> live_rows OR unique_ids <> live_rows THEN
    RAISE EXCEPTION 'concurrent DLI inserts lost or duplicated rows: scanned %, distinct %, live %', scanned, unique_ids, live_rows;
  END IF;
END
$$;
SQL
    echo 'PASS: two concurrent DLI writers and complete unique full-route scan'

    # Crash while a replacement DLI index exists only inside an open REINDEX
    # transaction. Recovery must retain the previously published relfilenode.
    dli_old_relation=$("${dli_psql[@]}" -qAtc "SELECT pg_relation_filepath('dli_fixture_idx')")
    "${dli_psql[@]}" >dli-unpublished-reindex.log 2>&1 <<'SQL' &
BEGIN;
REINDEX INDEX dli_fixture_idx;
\! touch dli-reindex-built-uncommitted
SELECT pg_sleep(30);
ROLLBACK;
SQL
    dli_rebuild=$!
    timeout 20 bash -c 'until [[ -f dli-reindex-built-uncommitted ]]; do sleep .05; done'
    "$bin/pg_ctl" -D "$base/data" -m immediate -w stop
    if wait "$dli_rebuild"; then
        echo 'expected broken DLI REINDEX connection before publication' >&2
        exit 1
    fi
    start
    test "$("${dli_psql[@]}" -qAtc "SELECT pg_relation_filepath('dli_fixture_idx')")" = "$dli_old_relation"
    "${dli_psql[@]}" -f - <<'SQL'
SET enable_seqscan=off;
SET dli.probes=2;
DO $$
DECLARE scanned int; unique_ids int; live_rows int; plan json;
BEGIN
  EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM dli_fixture ORDER BY embedding <=> ''[1,0]'' LIMIT 1000' INTO plan;
  IF plan #>> '{0,Plan,Plans,0,Index Name}' IS DISTINCT FROM 'dli_fixture_idx' THEN
    RAISE EXCEPTION 'recovered DLI index path was not selected: %', plan;
  END IF;
  SELECT count(*), count(DISTINCT id) INTO scanned, unique_ids
  FROM (SELECT id FROM dli_fixture ORDER BY embedding <=> '[1,0]' LIMIT 1000) q;
  SELECT count(*) INTO live_rows FROM dli_fixture;
  IF scanned <> live_rows OR unique_ids <> live_rows THEN
    RAISE EXCEPTION 'recovered DLI index lost or duplicated rows: scanned %, distinct %, live %', scanned, unique_ids, live_rows;
  END IF;
END
$$;
SQL
    echo 'PASS: interrupted DLI REINDEX retained the published generation and every live ID'
    "${dli_psql[@]}" -c 'SELECT posting_check(); SELECT posting_check_preserved();'
    echo 'PASS: two learned posting components reopen with unchanged physical page digest'

    # Exercise heap TID reuse specifically through the DLI AM. The old tuples
    # begin in learned lists; post-VACUUM replacements land in the buffer.
    "${dli_psql[@]}" -f "$dli_src/tests/tid_reuse.sql"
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
        dli_relation=$("${dli_psql[@]}" -qAtc "SELECT pg_relation_filepath('dli_fixture_idx')")
        posting_relation=$("${dli_psql[@]}" -qAtc "SELECT pg_relation_filepath('posting_idx')")
        posting_root=$("${dli_psql[@]}" -qAtc 'SELECT root FROM posting_roots WHERE level=2')
        hierarchy_root=$("${dli_psql[@]}" -qAtc 'SELECT root FROM hierarchy_roots WHERE generation=2')
        directory_root=$("${dli_psql[@]}" -qAtc "SELECT (dli_fixture_hierarchy_roots('posting_idx',root,1,768))[3] FROM hierarchy_roots WHERE generation=1")
        level_model_root=$("${dli_psql[@]}" -qAtc "SELECT (dli_fixture_hierarchy_roots('posting_idx',root,3,768))[4] FROM hierarchy_roots WHERE generation=3")
        mutable_relation=$("${dli_psql[@]}" -qAtc "SELECT pg_relation_filepath('mutable_idx')")
        mutable_anchor=$("${dli_psql[@]}" -qAtc 'SELECT root FROM mutable_root')
        stop
        # Disable cluster page checksums to test the model-specific digest.
        # This is a disposable cluster exclusively owned by this script.
        "$bin/pg_checksums" --disable -D "$base/data"
        python3 "$src/tests/corrupt_model.py" "$base" "$relation" 3
        python3 "$src/tests/corrupt_model.py" "$base" "$exact_relation" 4
        python3 "$src/tests/corrupt_model.py" "$base" "$dli_relation" 5 3
        python3 "$dli_src/tests/corrupt_page.py" "$base" "$posting_relation" "$posting_root" posting
        python3 "$dli_src/tests/corrupt_page.py" "$base" "$posting_relation" "$hierarchy_root" hierarchy
        python3 "$dli_src/tests/corrupt_page.py" "$base" "$posting_relation" "$directory_root" directory
        python3 "$dli_src/tests/corrupt_page.py" "$base" "$posting_relation" "$level_model_root" model
        python3 "$dli_src/tests/corrupt_page.py" "$base" "$mutable_relation" "$mutable_anchor" anchor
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
        if "${dli_psql[@]}" -c "SET enable_seqscan=off; SET dli.probes=2; SELECT id FROM dli_fixture ORDER BY embedding <=> '[1,0]' LIMIT 5" >"$base/dli-model-corruption.log" 2>&1; then
            echo 'corrupted DLI model unexpectedly scanned' >&2
            exit 1
        fi
        grep -F 'LMI model checksum mismatch' "$base/dli-model-corruption.log"
        echo 'PASS: v0.3, v0.4 and DLI format v5 reject physically corrupted model pages'
        if "${dli_psql[@]}" -c 'SELECT posting_check()' >"$base/dli-posting-corruption.log" 2>&1; then
            echo 'corrupted posting unexpectedly scanned' >&2
            exit 1
        fi
        grep -F 'invalid DLI posting page' "$base/dli-posting-corruption.log"
        echo 'PASS: sealed temporal posting reader rejects a physically corrupted payload'

        if "${dli_psql[@]}" -c "SELECT dli_fixture_hierarchy_roots('posting_idx',$hierarchy_root,2,768)" >"$base/hierarchy-corruption.log" 2>&1; then
            echo 'corrupted hierarchy root unexpectedly opened' >&2
            exit 1
        fi
        grep -F 'invalid DLI hierarchy or level directory' "$base/hierarchy-corruption.log"
        # Generations 1 and 3 have intact top-level roots. Their respective
        # shallow-level directory and model are separately fault-injected.
        for generation in 1 3; do
            if "${dli_psql[@]}" -c "SELECT hierarchy_check($generation)" >"$base/level-$generation-corruption.log" 2>&1; then
                echo "corrupted component unexpectedly scanned for generation $generation" >&2
                exit 1
            fi
            grep -F 'invalid DLI hierarchy or level directory' "$base/level-$generation-corruption.log"
        done
        if "${dli_psql[@]}" -c 'SELECT mutable_check(61,63)' >"$base/buffer-corruption.log" 2>&1; then
            echo 'corrupted buffer anchor unexpectedly scanned' >&2
            exit 1
        fi
        grep -F 'invalid DLI posting page' "$base/buffer-corruption.log"
        echo 'PASS: physical hierarchy, level directory, stored router and mutable anchor corruption all fail closed'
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

if [[ -n ${CRASH_TRIALS:-} ]]; then
    # Seeded DLI crash-recovery trials (SIGKILL of the working backend or immediate stop, then the checks of
    # native/dli/tests/crash_trials.py); with WAL_CHECK=1 the standby replays every crash and recovery too.
    test -f "$base/data/postmaster.pid" || start
    "$bin/createdb" -h "$base/socket" crash_trials
    "$bin/psql" -X -h "$base/socket" -d crash_trials -v ON_ERROR_STOP=1 -c 'CREATE EXTENSION vector' \
        -c 'CREATE EXTENSION lmi' -c 'CREATE EXTENSION dli'
    python3 "$dli_src/tests/crash_trials.py" --bin "$bin" --socket "$base/socket" --data "$base/data" \
        --db crash_trials --trials "$CRASH_TRIALS" --seed "${CRASH_SEED:-20261211}" \
        --out "${CRASH_OUT:-$base/crash-trials.jsonl}"
fi

if [[ ${WAL_CHECK:-0} == 1 ]]; then
    test -f "$base/data/postmaster.pid" || start
    if [[ ${1:-} == --learned && ${CLI_CENTROID_NATIVE:-0} != 1 ]]; then
        # The CLI suites end by dropping their index (selector_drop.sql); rebuild the native CLI fixture so that CLI
        # pages are also in the final page comparison (every earlier CLI record, publications included, was checked
        # by wal_consistency_checking during replay; publication.sql needs the earlier suites' state, so not rerun).
        "$bin/createdb" -h "$base/socket" wal_check_cli
        wal_cli=("$bin/psql" -X -h "$base/socket" -d wal_check_cli -v ON_ERROR_STOP=1)
        "${wal_cli[@]}" -v model="$cli_model" -v centroid=0 -f "$cli_src/tests/native_am.sql" >wal-check-cli.log 2>&1
        echo "WAL_CHECK: CLI fixture rebuilt for the page comparison"
    fi
    "$bin/psql" -X -h "$base/socket" -d postgres -Atc 'CHECKPOINT'
    python3 "$src/tests/wal_check_compare.py" --bin "$bin" --primary-socket "$base/socket" \
        --standby-socket "$base/standby-socket" --primary-data "$base/data" --standby-data "$base/standby" \
        --standby-log "$base/standby.log"
fi
