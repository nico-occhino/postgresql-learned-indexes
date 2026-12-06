#!/bin/bash
# D-PG shard server (inside the pinned container on one node). Started by task43_dpg_node.sh.
# Admits the sealed runtime, initialises a private cluster on node-local scratch, accepts password (SCRAM) TCP
# connections only from the allocated nodes' addresses (OUT/hosts.txt), signals ready, and stops only through
# task43_stop_postgres.sh once OUT/STOP exists. No process-pattern kill is used.
set -eo pipefail
: "${NODE:?}" "${PORT:?}"
nodes=/outputs/nodes
fail() { echo "$*" > "$nodes/$NODE.failed"; echo "$*" >&2; exit 1; }
w=/job/dpg-server
mkdir "$w" || fail "stale server directory on scratch"
tar -xzf /inputs/runtime.tar.gz -C "$w"
(cd "$w" && sha256sum -c --quiet /inputs/binaries.sha256) || fail "runtime binary admission failed"
export LD_LIBRARY_PATH="$w/runtime/lib"
bin="$w/runtime/bin"
"$bin/initdb" -D "$w/data" -U task43 --pwfile=/outputs/.secret/pw -L "$("$bin/pg_config" --sharedir)" \
  --no-locale -E UTF8 --auth-local=trust --auth-host=scram-sha-256 > "$nodes/$NODE.initdb.log" 2>&1 \
  || fail "initdb failed"
# Replace the default host rules: only the allocated nodes, only the task43 role, only SCRAM.
grep -v '^host' "$w/data/pg_hba.conf" > "$w/hba" || true
while read -r h addr; do
  case "$addr" in ''|*[!0-9.]*) fail "invalid node address for $h";; esac
  echo "host all task43 $addr/32 scram-sha-256" >> "$w/hba"
done < /outputs/hosts.txt
mv "$w/hba" "$w/data/pg_hba.conf"
mkdir -m 700 "$w/sock"
"$bin/pg_ctl" -D "$w/data" -l "$w/server.log" -w -t 120 \
  -o "-c listen_addresses='*' -p $PORT -c unix_socket_directories=$w/sock -c autovacuum=off" start \
  || fail "server start failed"
echo "$PORT" > "$nodes/$NODE.ready"
while [ ! -e /outputs/STOP ]; do sleep 5; done
rc=0
bash /inputs/task43_stop_postgres.sh "$bin/pg_ctl" "$w/data" "$nodes/$NODE.stop.log" || rc=1
cp "$w/server.log" "$nodes/$NODE.server.log"
if [ "$rc" -eq 0 ]; then touch "$nodes/$NODE.stopped"; else fail "server did not stop"; fi
