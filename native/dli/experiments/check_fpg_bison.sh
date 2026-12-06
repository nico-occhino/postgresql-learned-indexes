#!/bin/bash
# Targeted frontend tool diagnostic only; not a PostgreSQL build or rerun.
set -euo pipefail
: "${FPG_BUILD_PREP:?}"
toolchain="$FPG_BUILD_PREP/toolchain"
export PATH="$toolchain/usr/bin:$PATH"
export LD_LIBRARY_PATH="$toolchain/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
export BISON_PKGDATADIR="$toolchain/usr/share/bison"
export M4="$toolchain/usr/bin/m4"
work_dir=$(mktemp -d /tmp/fpg-bison.XXXXXXXX)
printf '%%%%\nstart: ;\n%%%%\n' > "$work_dir/check.y"
bison --output="$work_dir/check.c" "$work_dir/check.y"
test -s "$work_dir/check.c"
printf '%s\n' 'PASS: private Bison generated C with explicit data/M4 paths'
bison --print-datadir
