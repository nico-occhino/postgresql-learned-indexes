#!/bin/bash
# Runs INSIDE the pinned Ubuntu image, on a build allocation. No WSL binaries.
# The unprivileged toolchain must be provisioned and pinned in the input stage.
set -euo pipefail
: "${BUILD_INPUT:?sealed sources and toolchain}" "${BUILD_WORK:?private build scratch}" "${BUILD_OUTPUT:?new output directory}"
: "${BUILD_PYTHON:?cluster Python executable}"
cd "$BUILD_INPUT"
sha256sum -c inputs.sha256
mkdir "$BUILD_WORK/source" "$BUILD_WORK/runtime" "$BUILD_OUTPUT"
# The minimal R3 image has no lbzip2/bzip2 executable. Use the already
# pinned cluster Python's bz2 module instead of tar's external helper.
"$BUILD_PYTHON" - "$BUILD_INPUT/postgresql-18.6.tar.bz2" "$BUILD_WORK/source" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1], 'r:bz2') as source:
    source.extractall(sys.argv[2], filter='data')
PY
tar -xzf pgvector.tar.gz -C "$BUILD_WORK/source"
tar -xf native-overlay.tar -C "$BUILD_WORK/source"
tar -xzf toolchain.tar.gz -C "$BUILD_WORK"
export PATH="$BUILD_WORK/toolchain/usr/bin:$PATH"
export LD_LIBRARY_PATH="$BUILD_WORK/toolchain/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
export BISON_PKGDATADIR="$BUILD_WORK/toolchain/usr/share/bison"
export M4="$BUILD_WORK/toolchain/usr/bin/m4"
export PERL5LIB="$BUILD_WORK/toolchain/usr/share/perl/5.40:$BUILD_WORK/toolchain/usr/lib/x86_64-linux-gnu/perl/5.40"
export CC="gcc --sysroot=$BUILD_WORK/toolchain"
perl -MFile::Compare -MFindBin -MFile::Find -MGetopt::Long -MIPC::Open3 -MTime::HiRes -MList::Util -e 'print "Perl toolchain module preflight passed\n";'
test -r "$BISON_PKGDATADIR/m4sugar/m4sugar.m4"
getconf GNU_LIBC_VERSION > "$BUILD_OUTPUT/build-environment.txt"
gcc --version >> "$BUILD_OUTPUT/build-environment.txt"
cd "$BUILD_WORK/source/postgresql-18.6"
./configure --prefix="$BUILD_WORK/runtime" --without-readline --without-zlib --without-icu > "$BUILD_OUTPUT/configure.log" 2>&1
if [[ ${FPG_CONFIGURE_ONLY:-0} == 1 ]]; then
  exit 0
fi
make -j8 > "$BUILD_OUTPUT/postgresql-build.log" 2>&1
make install > "$BUILD_OUTPUT/postgresql-install.log" 2>&1
pgvector=$(find "$BUILD_WORK/source" -maxdepth 1 -type d -name 'pgvector-*' -print)
test -n "$pgvector"
"$BUILD_PYTHON" "$BUILD_WORK/source/native/lmi/fork/apply_overlay.py" "$pgvector"
cd "$BUILD_WORK/source"
"$BUILD_PYTHON" -m native.dli.experiments.hnsw_query_counter_overlay "$pgvector"
"$BUILD_PYTHON" -m native.dli.experiments.ivfflat_query_counter_overlay "$pgvector"
mkdir "$BUILD_WORK/current"
tar -xf "$BUILD_INPUT/cli-source.tar" -C "$BUILD_WORK/current"
"$BUILD_PYTHON" "$BUILD_WORK/current/native/dli/experiments/cli_combined_overlay.py" "$pgvector" "$BUILD_WORK/current"
# Run as a module from the unpacked source tree: it imports native.dli.experiments (26336993 failed here).
(cd "$BUILD_WORK/current" && "$BUILD_PYTHON" -m native.dli.experiments.hnsw_stop_overlay "$pgvector")
# PGXS expands the object prerequisites when included. Add native objects
# to the original OBJS assignment before that include, not at file end.
"$BUILD_PYTHON" - "$pgvector" <<'PY'
from pathlib import Path
import sys
tree=Path(sys.argv[1])
p=tree/'Makefile'
lines=p.read_text().splitlines()
assert sum(line.startswith('OBJS = ') for line in lines)==1
extra=' '.join('src/'+f.stem+'.o' for pattern in ('dli_*.c','cli_*.c') for f in sorted((tree/'src').glob(pattern)))
lines=[line+' '+extra if line.startswith('OBJS = ') else line for line in lines]
p.write_text('\n'.join(lines)+'\n')
PY
pg_config="$BUILD_WORK/runtime/bin/pg_config"
headers=$("$pg_config" --includedir-server)
internal=$("$pg_config" --includedir)/internal
lib=$("$pg_config" --pkglibdir)
share=$("$pg_config" --sharedir)/extension
test -f "$headers/postgres.h"
make -C "$pgvector" PG_CONFIG="$pg_config" CC="$CC" OPTFLAGS= PG_CFLAGS=-ffp-contract=off -j8 > "$BUILD_OUTPUT/extensions-build.log" 2>&1
make -C "$pgvector" PG_CONFIG="$pg_config" CC="$CC" OPTFLAGS= PG_CFLAGS=-ffp-contract=off install > "$BUILD_OUTPUT/extensions-install.log" 2>&1
$CC -O2 -fPIC -shared -I"$headers" -I"$internal" native/lmi/lmi.c -o "$lib/lmi.so"
$CC -O2 -fPIC -shared -I"$headers" -I"$internal" native/dli/task43_counter/task43_counter.c -o "$lib/task43_counter.so"
cp native/lmi/extension/* native/dli/extension/* "$BUILD_WORK/current/native/cli/extension/"* "$share/"
"$BUILD_WORK/runtime/bin/postgres" --version >> "$BUILD_OUTPUT/build-environment.txt"
(cd "$BUILD_WORK" && find runtime/bin runtime/lib -type f \( -name '*.so*' -o -executable \) -print0 | sort -z | xargs -0 sha256sum > "$BUILD_OUTPUT/binaries.sha256")
while IFS= read -r -d '' file; do
  printf '%s\n' "${file#"$BUILD_WORK/"}" >> "$BUILD_OUTPUT/glibc-requirements.txt"
  objdump -T "$file" 2>/dev/null | grep 'GLIBC_' >> "$BUILD_OUTPUT/glibc-requirements.txt" || true
done < <(find "$BUILD_WORK/runtime/bin" "$BUILD_WORK/runtime/lib" -type f \( -name '*.so*' -o -executable \) -print0)
tar -czf "$BUILD_OUTPUT/runtime.tar.gz" -C "$BUILD_WORK" runtime
(cd "$BUILD_OUTPUT" && sha256sum runtime.tar.gz binaries.sha256 glibc-requirements.txt build-environment.txt *.log > SHA256SUMS)
