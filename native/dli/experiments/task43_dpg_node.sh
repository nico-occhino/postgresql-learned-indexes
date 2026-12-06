#!/bin/bash
# D-PG node (host side), started on every allocated node by pbsdsh through task43_pbsdsh_worker.sh.
#   task43_dpg_node.sh IN OUT JOB_ID
# Resolves this node's own scratch and job-derived port (never the head node's SCRATCHDIR), records CPU model and
# ports, then runs one PostgreSQL server inside the pinned container until the coordinator writes OUT/STOP.
set -eo pipefail
if [ "$#" -ne 3 ]; then echo 'usage: task43_dpg_node.sh IN OUT JOB_ID' >&2; exit 64; fi
IN=$1 OUT=$2 JOB_ID=$3
host=$(hostname -s)
fail() { echo "$*" > "$OUT/nodes/$host.failed"; echo "$*" >&2; exit 1; }
/usr/bin/python3 -I "$IN/task43_node_resources.py" --job-id "$JOB_ID" --output "$OUT/nodes/$host.probe.json" \
  || fail "node probe failed (scratch or ports)"
read -r scratch port < <(/usr/bin/python3 -I -c 'import json,sys; p=json.load(open(sys.argv[1])); print(p["scratch"], p["ports"]["postgres"])' "$OUT/nodes/$host.probe.json")
test -d "$scratch" || fail "resolved scratch missing"
exec singularity exec --cleanenv \
  --bind "$IN:/inputs:ro" --bind "$scratch:/job" --bind "$OUT:/outputs" \
  --env "NODE=$host,PORT=$port" \
  "$IN/ubuntu-26.04.sif" /bin/bash /inputs/task43_dpg_server.sh
