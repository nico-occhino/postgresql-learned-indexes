#!/usr/bin/env bash
# Use the exact patched runtime from a successful run_wsl.sh --learned build.
# Arguments: that run's root directory, prepared clip.py input dir, Python.
set -euo pipefail
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
runtime=$(realpath "$1")
input=$(realpath "$2")
py=$(realpath "$3")
export LD_LIBRARY_PATH="$runtime/usr/lib/x86_64-linux-gnu"
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
bin="$runtime/usr/lib/postgresql/18/bin"
share="$runtime/usr/share/postgresql/18"
work=$(mktemp -d /tmp/lmi-clip-db.XXXXXXXX)
echo "Database scratch: $work"
mkdir -m 700 "$work/socket"
"$bin/initdb" -D "$work/data" -L "$share" --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null
stop() { "$bin/pg_ctl" -D "$work/data" -m fast -w stop; }
trap 'if test -f "$work/data/postmaster.pid"; then stop; fi' EXIT
"$bin/pg_ctl" -D "$work/data" -l "$work/server.log" -o "-h '' -k $work/socket" -w start
export PGHOST="$work/socket"
psql() { "$bin/psql" -X -v ON_ERROR_STOP=1 "$@"; }
cd "$input"
"$bin/createdb" clip_golden
psql -d clip_golden -f "$src/clip_golden.sql"
"$py" "$src/clip.py" golden "$input"
pin=$("$py" -c 'import json; print(json.load(open("clip-inputs.json"))["model_sha256"])')
for type in vector halfvec; do
    mkdir "$input/$type"
    cd "$input/$type"
    "$bin/createdb" "clip_$type"
    ops=lmi_research.lmi_cosine_ops
    if [[ $type == halfvec ]]; then ops=lmi_research.lmi_halfvec_cosine_ops; fi
    psql -d "clip_$type" -v type="$type" -v pg_ops="${type}_cosine_ops" -v lmi_ops="$ops" -v pin="$pin"         -f "$src/clip.sql" > benchmark.log 2>&1 || { tail -45 benchmark.log; exit 1; }
    cat benchmark-summary.csv benchmark-builds.csv
done
"$py" "$src/clip.py" validate "$input"
