#!/usr/bin/env bash
# Collect completed runs one at a time, checking each before any publication.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
case ${1:-} in
  tai60b) arms=(base adaptive compact sweeps) ;;
  sko42) arms=(off adaptive) ;;
  *) echo "usage: $0 {tai60b|sko42} [--push]" >&2; exit 2 ;;
esac
family=$1
shift
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --push ) ]]; then
  echo "only --push is supported" >&2
  exit 2
fi
baseline=$family-next-${arms[0]}
for arm in "${arms[@]}"; do
  run=$family-next-$arm
  folder=infra/phase1/runs/$run
  args=("$run")
  if [[ $run != "$baseline" ]]; then args+=(--against "$baseline"); fi
  # Reuse a complete local download on restart. finish.py still verifies
  # status, objective, export coverage and the entire tree before pushing.
  if [[ -f $folder/collect.txt && -f $folder/nodes.txt.gz &&
        -f ${QAP_EXPORT_DIR:-infra/phase1/exports}/$run/manifest.json ]] &&
      grep -q " $run: COMPLETE; collect complete$" "$folder/collect.txt"; then
    args+=(--collected)
  fi
  infra/phase1/finish.py "${args[@]}" "$@"
done
