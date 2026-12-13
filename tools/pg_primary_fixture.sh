#!/bin/bash
set -euo pipefail
w=$(mktemp -d /tmp/ps.XXXX)
echo "$w"
export LD_LIBRARY_PATH="$1/lib" PATH="$1/bin:$PATH" PYTHONPATH="$PWD" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
stop_servers() {
  for i in 0; do
    if test -f "$w/db$i/postmaster.pid"; then pg_ctl -D "$w/db$i" -m fast -w stop; fi
  done
}
trap stop_servers EXIT
for i in 0; do
  mkdir "$w/$i"
  initdb -U task43 -D "$w/db$i" --auth-host=reject --auth-local=trust -E UTF8 --no-locale >/dev/null
  pg_ctl -D "$w/db$i" -l "$w/server$i.log" -o "-c listen_addresses='' -k $w/$i -c autovacuum=off" -w start
done
shift
py=$1
shift
for spec in "$@"; do
  IFS=: read -r arm mode <<< "$spec"
  "$py" -B tools/pg_primary_fixture.py "$w" "$arm" "$mode"
done
