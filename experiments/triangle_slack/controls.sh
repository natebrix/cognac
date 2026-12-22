#!/usr/bin/env bash
# Run in experiments/triangle_slack. Supply the compiled slack binary.
# The large caps exceed the sum of all weights. All masks survive by cost.
set -eu
bin=$1
run() {
    local label=$1
    shift
    echo "$label"
    timeout 15 "$bin" "$@" || { code=$?; if [ "$code" = 124 ]; then echo timeout; else exit "$code"; fi; }
}
run no-slack25 data/tai25b.pool 25 21 573702051 ../../qaplib/tai25b.dat - 344355647 1 1
run no-slack25f3 data/tai25b_f3.pool 22 22 337858783 ../../qaplib/tai25b.dat 0:3,1:14,2:9 344355647 1 1
run no-gl25 data/tai25b.pool 25 21 527062 ../../qaplib/tai25b.dat -
run no-gl25f3 data/tai25b_f3.pool 22 22 33544 ../../qaplib/tai25b.dat 0:3,1:14,2:9
