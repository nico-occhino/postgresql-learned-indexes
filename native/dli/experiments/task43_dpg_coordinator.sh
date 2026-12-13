#!/bin/bash
# D-PG coordinator (inside the pinned container on the head node), run by task43_dpg_launch.py once every shard
# server is ready. Runs the arms in ARMS ("+"-separated) one after another, each in its own database on every shard.
set -eo pipefail
: "${ARMS:?}" "${MODE:?gate|mpg-build|mpg-base|main}"
w=/headjob/dpg-coordinator
mkdir "$w"
tar -xzf /inputs/runtime.tar.gz -C "$w"
(cd "$w" && sha256sum -c --quiet /inputs/binaries.sha256)
export LD_LIBRARY_PATH="$w/runtime/lib"
mkdir "$w/source"
tar -xf /inputs/source.tar -C "$w/source"
tar -xzf /inputs/trainer.tar.gz -C "$w"
"$w/python/bin/python3.12" -m venv "$w/venv"
"$w/venv/bin/python" -m pip install --disable-pip-version-check --no-index --no-deps "$w/wheels/"*.whl \
  > /outputs/python-install.log 2>&1
py="$w/venv/bin/python"
"$py" -m pip check > /outputs/python-check.log
"$py" -m pip freeze > /outputs/python-versions.txt
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$w/source"
if [[ $MODE == gate && ( $ARMS == cli || $ARMS == ccli ) ]]; then
  "$py" -c 'import glob,json; p=glob.glob("/outputs/nodes/*.probe.json"); models=[json.load(open(f))["cpu_model"] for f in p]; print(models); sys_exit = len(p)!=2 or len(set(models))!=1; raise SystemExit(sys_exit)'
fi
for arm in ${ARMS//+/ }; do
  "$py" /inputs/make_dpg_config.py /research "/outputs/config-$arm.json" "$arm" "$MODE" ${PART:+"$PART"}
  "$py" -m native.dli.experiments.run_distributed --config "/outputs/config-$arm.json" --shards /outputs/shards.json \
    --password-file /outputs/.secret/pw --output "/outputs/$arm" > "/outputs/driver-$arm.log" 2>&1
done
# A14.3 paired gate. Use two disposable head-local servers with private sockets.
if [[ $MODE == gate && ( $ARMS == cli || $ARMS == ccli ) ]]; then
  bin="$w/runtime/bin"
  stop_reference() {
    for i in 0 1; do
      if test -f "$w/ref$i/postmaster.pid"; then "$bin/pg_ctl" -D "$w/ref$i" -m fast -w stop; fi
    done
  }
  trap stop_reference EXIT
  for i in 0 1; do
    mkdir -m 700 "$w/s$i"
    "$bin/initdb" -U task43 -D "$w/ref$i" --auth-host=reject --auth-local=trust -E UTF8 --no-locale
    "$bin/pg_ctl" -D "$w/ref$i" -l "$w/server$i.log" -o "-c listen_addresses='' -k $w/s$i -c autovacuum=off" -w start
  done
  printf '[{"address":"%s/s0","port":5432},{"address":"%s/s1","port":5432}]\n' "$w" "$w" > "$w/ref.json"
  "$py" -m native.dli.experiments.run_distributed --config "/outputs/config-$ARMS.json" --shards "$w/ref.json" \
    --password-file /outputs/.secret/pw --output /outputs/reference > /outputs/reference.log 2>&1
  "$py" -I tools/pg_cli_parity.py /outputs/reference "/outputs/$ARMS" > /outputs/parity.log
fi
