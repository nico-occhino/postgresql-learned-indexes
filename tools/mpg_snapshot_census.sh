#!/usr/bin/env bash
# Run as an unprivileged user on local copies. Usage: script arm snapshot.tar runtime.tar.gz binaries.sha256
set -euo pipefail
case "$1" in
  e1) hash=b63999891675a0c7fc4be77cbe959216d741784fc2216bfd340b46f5819be356; F=5684077882 ;;
  dli_best) hash=e67af508231eda964ef4d65f2a04b0a2c2f9a95f8f02735980292b8c48e2d587; F=6278718778 ;;
  *) exit 2 ;;
esac
arm=$1
archive=$(realpath "$2")
runtime=$(realpath "$3")
binaries=$(realpath "$4")
classifier=$(realpath "$(dirname "$0")/classify_dli_pages.py")
echo "$hash  $archive" | sha256sum -c -
echo "48b51ab1bea516a0f6a286c05b55ee7b46f8f290617bffe4db50595629800e5d  $runtime" | sha256sum -c -
mkdir -m 700 "$arm"
cd "$arm"
tar xf "$runtime"
sha256sum --quiet -c "$binaries"
tar xf "$archive"
test "$(find data -type f ! -path 'data/pg_wal/*' -printf '%s\n' | awk '{n+=$1} END{printf "%.0f",n}')" = "$F"
export LD_LIBRARY_PATH="$PWD/runtime/lib"
bin=$PWD/runtime/bin
mkdir -m 700 sock
# The server touches only a disposable extraction. Preserve pristine segments separately.
mkdir original
cp --reflink=auto data/base/16384/16798 data/base/16384/16798.[0-9]* original/
(cd original && sha256sum * > ../segments.sha256)
"$bin/pg_ctl" -D data -l server.log -w -o "-c listen_addresses='' -c unix_socket_directories=$PWD/sock -c autovacuum=off -c default_transaction_read_only=on" start
trap '"$bin/pg_ctl" -D data -m fast -w stop' EXIT
sql=("$bin/psql" -XAtq -v ON_ERROR_STOP=1 -h "$PWD/sock" -U task43 -d "dpg_$arm")
test "$("${sql[@]}" -c "select pg_relation_filepath('temporal_idx'),current_setting('transaction_read_only')")" = 'base/16384/16798|on'
"${sql[@]}" -c "select dli_research.temporal_page_census('temporal_idx')" > census.json
"$bin/pg_ctl" -D data -m fast -w stop
trap - EXIT
(cd data/base/16384 && sha256sum --quiet -c ../../../segments.sha256)
python3 -B "$classifier" --file original/16798 --census census.json --out classified.json
cat census.json
