#!/usr/bin/env bash
# Inner runner for a private disposable PostgreSQL cluster.
set -euo pipefail
work=$(realpath "$1") corpus=$(realpath "$2") order=$3
shift 3
cd "$work"
export PYTHONPATH="$work/source"
export LD_LIBRARY_PATH="$work/runtime/extra-libs:$work/runtime/usr/lib/x86_64-linux-gnu"
export PGHOST="$work/socket" PGDATABASE=postgres
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
bin="$work/runtime/usr/lib/postgresql/18/bin"
mkdir -m 700 "$PGHOST"
"$bin/initdb" -D db -L "$work/runtime/usr/share/postgresql/18" \
    --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject > initdb.log
start() { "$bin/pg_ctl" -D db -l "$work/server.log" -o "-h '' -k $PGHOST -c autovacuum=off -c synchronous_commit=on" -w start; }
stop() { "$bin/pg_ctl" -D db -m "$1" -w stop; }
start
trap 'if [[ -e db/postmaster.pid ]]; then stop fast; fi' EXIT
env/bin/python -m native.dli.experiments.sustained_maintenance "$corpus" replay --order "$order" "$@"
stop immediate
start
env/bin/python -m native.dli.experiments.sustained_maintenance "$corpus" replay --order "$order" --recover
