#!/bin/bash
# Stop one server by its private data directory; no process-pattern matching.
# Called separately on each PBS node before logs or binaries are checksummed.
set -eo pipefail
if [ "$#" -ne 3 ]; then
  echo 'usage: task43_stop_postgres.sh PG_CTL DATA_DIR NODE_LOG' >&2
  exit 64
fi
pg_ctl=$1
data_dir=$2
node_log=$3
exec >>"$node_log" 2>&1
printf 'postgres stop requested %s\n' "$(date -u +%FT%TZ)"
if "$pg_ctl" -D "$data_dir" status >/dev/null 2>&1; then
  "$pg_ctl" -D "$data_dir" -m fast -w -t 120 stop
fi
if "$pg_ctl" -D "$data_dir" status >/dev/null 2>&1; then
  echo 'postgres remained running after stop' >&2
  exit 1
fi
printf 'postgres stopped %s\n' "$(date -u +%FT%TZ)"
