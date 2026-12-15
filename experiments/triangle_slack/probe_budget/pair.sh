#!/bin/bash
# From the repo root, with the output of grid.py and a trial.patch build.
set -euo pipefail
inputs=$1
binary=$2
out=$3
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
cd latest
trial() {
    local run="$out/$1"
    mkdir "$run"
    if [[ $1 == ratio ]]; then export TEST_RC_CEILING=1000000; else unset TEST_RC_CEILING; fi
    QAP_DNN_WARM_DIR="$run" QAP_NODE_TRACE="$run/nodes" QAP_DNN_TRACE="$run/dnn" \
    QAP_RC_TRACE="$run/rc" "$binary" -p "$inputs/c22-auto.par" -r "$inputs/c22-auto.input" \
        --allow-settings-change -d 6 -s SYM/sko49t.sym -o "$run/out.state" ../qaplib/sko49t.dat \
        >"$run/log" 2>&1
    grep -E '^(trial step |after_walk |cp_end )' "$run/log" >"$run/times"
    cat "$run/nodes" "$run/times"
}
trial base &
base_pid=$!
trial ratio &
ratio_pid=$!
wait "$base_pid"
wait "$ratio_pid"
