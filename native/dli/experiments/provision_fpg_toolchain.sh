#!/bin/bash
# Downloads/extracts a private toolchain; never installs system packages.
set -euo pipefail
: "${FPG_BUILD_PREP:?private preparation directory}"
mkdir -p "$FPG_BUILD_PREP/lists/partial" "$FPG_BUILD_PREP/archives/partial" "$FPG_BUILD_PREP/toolchain"
opts=(-o "Dir::State::lists=$FPG_BUILD_PREP/lists" -o "Dir::Cache::archives=$FPG_BUILD_PREP/archives" -o "APT::Sandbox::User=$(id -un)" -o 'Dir::State::status=/dev/null' -o 'Debug::NoLocking=1')
apt-get "${opts[@]}" update > "$FPG_BUILD_PREP/apt-update.log" 2>&1
apt-get "${opts[@]}" --download-only --yes --no-install-recommends install gcc make perl bison flex pkg-config libc6-dev binutils > "$FPG_BUILD_PREP/apt-download.log" 2>&1
for package in "$FPG_BUILD_PREP/archives/"*.deb; do
  dpkg-deb -x "$package" "$FPG_BUILD_PREP/toolchain"
done
# Debian packages assume the base image's merged-/usr links already exist.
# An extracted sysroot must recreate those links inside its private root.
for name in bin sbin lib lib64; do
  if test ! -e "$FPG_BUILD_PREP/toolchain/$name"; then
    ln -s "usr/$name" "$FPG_BUILD_PREP/toolchain/$name"
  fi
done
(cd "$FPG_BUILD_PREP" && sha256sum archives/*.deb > packages.sha256)
export PATH="$FPG_BUILD_PREP/toolchain/usr/bin:$PATH"
export LD_LIBRARY_PATH="$FPG_BUILD_PREP/toolchain/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
gcc --version
tar -czf "$FPG_BUILD_PREP/toolchain.tar.gz" -C "$FPG_BUILD_PREP" toolchain
sha256sum "$FPG_BUILD_PREP/toolchain.tar.gz"
