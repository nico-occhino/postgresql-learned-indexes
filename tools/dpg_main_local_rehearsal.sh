#!/bin/bash
# Usage: dpg_main_local_rehearsal.sh LOCALDIR PYTHON TAG (two local servers on 25430/25431, user task43, LOCALDIR/pw).
# Local D-PG main rehearsal: per arm, one uninterrupted run (queries 0-6) and two parts (0-3, 3-6), S = 2.
set -e
L=$1; V=$2; TAG=$3
cd ~/work/postgresql-cli-20261128
for arm in dli_best hnsw; do
  for part in 0-6 0-3 3-6; do
    $V - "$L" "$arm" "$part" "$TAG" <<'PY'
import json, sys, psycopg
L, arm, part, tag = sys.argv[1:5]
for p in (25430, 25431):
    c = psycopg.connect(host="127.0.0.1", port=p, user="task43", password="localpw", dbname="postgres", autocommit=True)
    c.execute("DROP DATABASE IF EXISTS dpg_" + arm)
    c.close()
base = json.load(open(L + "/fx/base.json"))
s, e = (int(x) for x in part.split("-"))
base.update(arm=arm, grid=[1000, 10000] if arm == "dli_best" else [40, 200], query_start=s, query_end=e)
json.dump(base, open(f"{L}/cfg-{tag}-{arm}-{part}.json", "w"), indent=2)
PY
    $V -m native.dli.experiments.run_distributed --config "$L/cfg-$TAG-$arm-$part.json" --shards "$L/shards.json" \
      --password-file "$L/pw" --output "$L/out-$TAG-$arm-$part" > "$L/log-$TAG-$arm-$part.txt" 2>&1 \
      && echo "$arm $part ok" || { echo "$arm $part FAILED"; tail -5 "$L/log-$TAG-$arm-$part.txt"; }
  done
done
