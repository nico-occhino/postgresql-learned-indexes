#!/usr/bin/env bash
# Crash-recovery and WAL-completeness trials on the sealed Task 4.3 build itself (local engineering test).
#   [CONCURRENCY_SECONDS=S] bash native/dli/tests/run_task43_build_trials.sh RUNTIME_DIR TRIALS SEED OUT_DIR
# RUNTIME_DIR is the unpacked runtime.tar.gz of build 26336463 (bin/, lib/, share/ with the dli, cli, lmi and vector
# extensions); its vector.so and lmi.so are checked against the recorded binaries.sha256 values, so the access
# methods under test are exactly the ones every Task 4.3 job ran. A primary (wal_level=replica,
# wal_consistency_checking=all) streams to a standby made by pg_basebackup; crash_trials.py runs the seeded trials on
# the primary with DLI-best's options; wal_check_compare.py then requires a replay without inconsistency and
# identical index pages on both clusters.
set -euo pipefail
runtime=${1:?runtime dir}; trials=${2:?trials}; seed=${3:?seed}; out=${4:?output dir}
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
echo "9cf5bbcbe636a136a53234ed961ca4269d1c5dba62e9982e7ff7f0808a1690cf  $runtime/lib/postgresql/vector.so
8c490536f5f598322a2a6aff370e50d51ae1287a1812736f7d56c506402ba5bc  $runtime/lib/postgresql/lmi.so" | sha256sum -c --quiet
mkdir -p "$out"
work=$(mktemp -d /tmp/t43trials.XXXX)   # short path: Unix socket names are limited to 107 bytes
bin="$runtime/bin"
export LD_LIBRARY_PATH="$runtime/lib"
"$bin/postgres" --version | grep -q ' 18\.6'
"$bin/initdb" -D "$work/primary" -L "$runtime/share/postgresql" --no-locale --encoding=UTF8 --auth-local=trust \
    --auth-host=reject >/dev/null
cat >> "$work/primary/postgresql.conf" <<'CONF'
wal_level = replica
max_wal_senders = 4
max_slot_wal_keep_size = 3072
wal_consistency_checking = 'all'
CONF
mkdir -m 700 "$work/s1" "$work/s2"
stop_all() {
    for d in primary standby; do
        if test -f "$work/$d/postmaster.pid"; then "$bin/pg_ctl" -D "$work/$d" -m immediate -w stop >/dev/null || true; fi
    done
    cp "$work/server.log" "$out/primary-seed$seed.log" 2>/dev/null || true
    cp "$work/standby.log" "$out/standby-seed$seed.log" 2>/dev/null || true
    rm -rf "${work:?}"   # this run's own scratch cluster (tmpfs /tmp is small; WAL carries full-page images)
}
trap stop_all EXIT
"$bin/pg_ctl" -D "$work/primary" -l "$work/server.log" -o "-h '' -k $work/s1" -w start >/dev/null
"$bin/pg_basebackup" -h "$work/s1" -D "$work/standby" -R -X stream -c fast -C -S trials_standby
"$bin/pg_ctl" -D "$work/standby" -l "$work/standby.log" -o "-h '' -k $work/s2" -w start >/dev/null
"$bin/createdb" -h "$work/s1" crash_trials
"$bin/psql" -X -h "$work/s1" -d crash_trials -v ON_ERROR_STOP=1 -q -c 'CREATE EXTENSION vector' \
    -c 'CREATE EXTENSION lmi' -c 'CREATE EXTENSION dli' -c 'ALTER DATABASE crash_trials SET dli.temporal_consolidate = on'
"$bin/psql" -X -h "$work/s1" -d crash_trials -Atc \
    "SELECT extname || ' ' || extversion FROM pg_extension ORDER BY 1" | tee "$out/extensions.txt"
python3 "$here/crash_trials.py" --bin "$bin" --socket "$work/s1" --data "$work/primary" --db crash_trials \
    --trials "$trials" --seed "$seed" --out "$out/crash-trials-seed$seed.jsonl" | tee "$out/crash-trials-seed$seed.txt"
if [[ -n ${CONCURRENCY_SECONDS:-} ]]; then
    python3 "$here/concurrency_visibility.py" --bin "$bin" --socket "$work/s1" --db crash_trials \
        --seconds "$CONCURRENCY_SECONDS" --readers "${CONCURRENCY_READERS:-1,4,8}" --seed "$seed" \
        --out "$out/concurrency-seed$seed.json" | tee "$out/concurrency-seed$seed.txt"
fi
"$bin/psql" -X -h "$work/s1" -d postgres -Atqc 'CHECKPOINT'
python3 "$here/../../lmi/tests/wal_check_compare.py" --bin "$bin" --primary-socket "$work/s1" \
    --standby-socket "$work/s2" --primary-data "$work/primary" --standby-data "$work/standby" \
    --standby-log "$work/standby.log" | tee "$out/wal-check-seed$seed.txt"
