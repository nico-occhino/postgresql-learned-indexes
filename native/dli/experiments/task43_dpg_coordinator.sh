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
for arm in ${ARMS//+/ }; do
  "$py" /inputs/make_dpg_config.py /research "/outputs/config-$arm.json" "$arm" "$MODE" ${PART:+"$PART"}
  "$py" -m native.dli.experiments.run_distributed --config "/outputs/config-$arm.json" --shards /outputs/shards.json \
    --password-file /outputs/.secret/pw --output "/outputs/$arm" > "/outputs/driver-$arm.log" 2>&1
done
