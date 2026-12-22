#!/bin/bash
# The falsification tests on a finished tai80b root (reads the saved state only; no DNN iterations).
#   ./tai80b.sh [ROOT_DIR] [OUT_DIR]        default ROOT_DIR /home/user/t80/root (needs root.json and warm/)
# About 1.5 GB of memory; analyze.py takes minutes (43 s on a synthetic n = 80 iterate), hull.py up to
# its --tmax per stage (Python, one thread). Needs numpy and scipy.
# Read first: "[1]" (triangles left over the production regions) and "[1d]" (hypermetric rows on the
# same regions; tai30b's root, with no gap, shows -0.0007 on its clusters, tai35b's -0.17), then
# "[4]" (membership) and "[b]" (the coarse QAP inequality against a heuristic minimum).
# The certified test is cont.C's MODE 0 against MODE 1 on the root (README.md, "tai80b").
set -eu
H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd)
root=${1:-/home/user/t80/root}; out=${2:-/home/user/work/coarsecuts/t80}
test -f "$root/root.json" || { echo "no $root/root.json yet: the root is not finished"; exit 1; }
mkdir -p "$out"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
lb=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['node'].split()[5])" "$root/root.json")
echo "certified root bound $lb"
nice -n 10 python3 -I "$H/analyze.py" tai80b "$root/warm" --K 7 --bound "$lb" --triples 2000 --fast \
  --regions "$R/experiments/triangle_slack/tai80b/tai80b.comb7.txt" 2>&1 | tee "$out/analysis.txt"
nice -n 10 python3 -I "$H/hull.py" tai80b "$root/warm" --K 7 --bound "$lb" --fw 600 --tmax 600 --thetas 0.1,0.3 2>&1 | tee "$out/hull.txt"
