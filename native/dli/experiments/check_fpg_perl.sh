#!/bin/bash
# Tiny toolchain preflight only; no PostgreSQL build or study data.
set -euo pipefail
: "${FPG_BUILD_PREP:?}"
toolchain="$FPG_BUILD_PREP/toolchain"
export PATH="$toolchain/usr/bin:$PATH"
export LD_LIBRARY_PATH="$toolchain/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
export PERL5LIB="$toolchain/usr/share/perl/5.40:$toolchain/usr/lib/x86_64-linux-gnu/perl/5.40"
perl -MFile::Compare -MFindBin -MFile::Find -MGetopt::Long -MIPC::Open3 -MTime::HiRes -MList::Util -e 'print "PASS: private Perl core and XS module imports\n";'
