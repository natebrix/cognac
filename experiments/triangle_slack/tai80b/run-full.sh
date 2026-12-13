#!/bin/bash
# Run the full-budget pilot from the Cognac checkout. See README.md.
# Run locally, one solver process at a time. No cloud calls or uploads.
set -euo pipefail

cd "$(dirname "$0")/../../.."
pilot=experiments/triangle_slack/tai80b/pilot.py
make solver
out=$(mktemp -d "$HOME/Downloads/tai80b-full-XXXXXX")
echo "Output directory: $out"
git rev-parse HEAD > "$out/revision.txt"
# Use pilot.py's default solver in the checkout. Keep the comparison on
# one build even if the checkout is updated during a long run.
shasum -a 256 latest/bnbdrv "$pilot" "${pilot%.py}.par" \
    experiments/triangle_slack/tai80b/tai80b.comb7.txt qaplib/tai80b.dat QAPSOLN/tai80b.sln \
    > "$out/inputs.sha256"

run_pilot_node() {
    local arm=$1 node=$2
    shift 2
    if ! shasum -a 256 -c "$out/inputs.sha256" >/dev/null; then
        echo 'Build or inputs changed. Stopping to keep the recorded results comparable.' >&2
        exit 1
    fi
    printf '\n%s  Starting %s/%s. This may take hours.\n' "$(date)" "$arm" "$node"
    echo "Solver log: $out/$arm/$node.log"
    python3 -I "$pilot" "$out/$arm" "$node" --full "$@"
    (cd "$out" && zip -q results.zip revision.txt inputs.sha256 */pilot.par */*.json)
    echo "Updated $out/results.zip"
}

run_pilot_node control root --control
run_pilot_node wide root
# A solved root or a single survivor can leave no child or sibling to replay.
cases=$(python3 -I - "$out/wide/root.json" <<'PY'
import json
import sys
with open(sys.argv[1]) as f:
    r = json.load(f)
if r["objective"] is None and r["children"]:
    print("path sibling" if r["children"] > 1 else "path")
PY
)
if [[ -z "$cases" ]]; then
    echo 'Wide root closed or updated the incumbent. Inspect the root summaries before further work.'
else
    run_pilot_node wide path
    if [[ "$cases" == "path sibling" ]]; then
        run_pilot_node wide sibling
    fi
fi
echo "Done. Share only $out/results.zip"
