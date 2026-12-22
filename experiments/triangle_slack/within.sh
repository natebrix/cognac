#!/usr/bin/env bash
# Run here with the compiled binary as the first argument. Repeat with
# no ten-second limit to separate changes in work from timing noise.
set -euo pipefail
bin=$1
compare_centers() {
    local name=$1
    shift
    echo "$name between"
    "$bin" "data/$name.pool" "$@" | tail -1
    echo "$name between and within"
    "$bin" "data/$name.pool" "$@" --within | tail -1
}
compare_centers tai35b_f3 32 35 10000 ../../qaplib/tai35b.dat 19:26,18:12,15:32 281398122 1 1
compare_centers tai30b_f3 27 28 100000 ../../qaplib/tai30b.dat 18:27,20:11,26:24 636857048 1 1
compare_centers tai25b 25 21 527062 ../../qaplib/tai25b.dat - 344355647 1 1
echo 'tai30b root between and within'
"$bin" data/tai30b.pool 30 28 10000 ../../qaplib/tai30b.dat - 636628454 1 1 --within | tail -1
