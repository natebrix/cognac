#!/bin/sh
# Build the observational solver in an empty directory away from latest/.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
src="$here/../../../latest"
out=${1:?Supply a fresh directory for the experiment build}
mkdir -p "$out"
mkdir "$out/latest"
cp "$src"/*.C "$src"/*.c "$src"/*.h "$src"/makefile "$out/latest/"
(cd "$out" && patch -p1 < "$here/observe.patch")
shift
make -C "$out/latest" "$@" bnb
