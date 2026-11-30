#!/usr/bin/env bash
# Start a private database with no TCP listener.
set -euo pipefail
umask 077
runtime=$(realpath "$1")
python=$(realpath -s "$2")
work=$(realpath -m "$3")
shift 3
repo=$(cd -- "$(dirname -- "$0")/../../.." && pwd)
mkdir -m 700 "$work" "$work/socket"
export PYTHONPATH="$repo${PYTHONPATH:+:$PYTHONPATH}" TMPDIR="$work"
export LD_LIBRARY_PATH="$runtime/extra-libs:$runtime/usr/lib/x86_64-linux-gnu"
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2
bin="$runtime/usr/lib/postgresql/18/bin"
"$bin/initdb" -D "$work/db" -L "$runtime/usr/share/postgresql/18" \
    --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject > "$work/initdb.log"
trap 'if [[ -f "$work/db/postmaster.pid" ]]; then "$bin/pg_ctl" -D "$work/db" -m fast -w stop; fi' EXIT
"$bin/pg_ctl" -D "$work/db" -l "$work/server.log" \
    -o "-h '' -k $work/socket -c dynamic_shared_memory_type=mmap -c autovacuum=off" -w start
"$python" -m native.dli.experiments.temporal_compute_preflight "$work" "$bin/pg_ctl" "$@" \
    2>&1 | tee "$work/workload.log"
