#!/usr/bin/env bash
set -euo pipefail
source_root=$1
inputs=$2
results=$3
runtime=$4
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd "$source_root"
"$runtime/python/bin/python3" -m native.cli.experiments.validate_primary --inputs "$inputs" --output "$results"
