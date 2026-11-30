#!/usr/bin/env bash
# Run cheap-branch comparison solves on a laptop and save logs under
# experiments/cheap_branch/logs/<tag>.log so they can be committed and pushed.
#
# Usage:
#   ./experiments/cheap_branch/run_laptop.sh --list
#   ./experiments/cheap_branch/run_laptop.sh nug30_r15 kra30b_r15 tai35b_r15
#   JOBS=8 ./experiments/cheap_branch/run_laptop.sh tai35b_r15 tai35b_r13
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

JOBS="${JOBS:-8}"
LOGDIR="experiments/cheap_branch/logs"
mkdir -p "$LOGDIR"

usage() {
  cat <<'EOF'
Available run tags (logs written to experiments/cheap_branch/logs/<tag>.log):
  nug30_r15      nug30  (ub=6124,    sym, CP cuts)   — ~80 s on M2 Pro    (vs 1,302 g5e / 909 r11x2)
  kra30b_r15     kra30b (ub=18284,   sym, no cuts)   — ~2 min on M2 Pro   (vs 1,686 R9)
  tho30_r15      tho30  (ub=149936,  sym, no cuts)   — ~10 min on M2 Pro  (10,196 nodes vs 14,822 R9)
  tho30_r15_sb   tho30  (ub=149936,  sym, d1 SB)     — ~9.5 min on M2 Pro (8,436 nodes, 562s wall)
  tai35b_r15     tai35b (ub=283315445, CP cuts)      — ~10 min on M2 Pro  (gated R15 vs R9)
  tai35b_r13     tai35b (ub=283315445, CP cuts)      — ~10 min on M2 Pro  (zero-cost y_cov)
  tai35b_r9      tai35b (ub=283315445, CP cuts)      — ~10 min on M2 Pro  (exact R9 control)
  tai40b_r15     tai40b (ub=637250948, CP cuts)      — ~15 min on M2 Pro  (vs 731-733 R9)

Example:
  ./experiments/cheap_branch/run_laptop.sh nug30_r15 kra30b_r15 tai35b_r15
EOF
}

if [[ $# -eq 0 || "${1:-}" == "--list" || "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

# Always ensure the binary matches HEAD before running
echo "==> Building latest/bnbdrv (commit $(git rev-parse --short HEAD))..."
make -C latest -j"$JOBS" bnb

run_tag() {
  local tag="$1"
  local dat="" ub="" par="" extra=""
  case "$tag" in
    nug30_r15)
      dat="qaplib/nug30.dat"; ub="6124"
      par="experiments/cheap_branch/par/nug30_r15.par"
      extra="-s SYM/nug30.sym"
      ;;
    kra30b_r15)
      dat="qaplib/kra30b.dat"; ub="18284"
      par="experiments/cheap_branch/par/kra30b_r15.par"
      extra="-s SYM/kra30b.sym"
      ;;
    tho30_r15)
      dat="qaplib/tho30.dat"; ub="149936"
      par="experiments/cheap_branch/par/tho30_r15.par"
      extra="-s SYM/tho30.sym"
      ;;
    tho30_r15_sb)
      dat="qaplib/tho30.dat"; ub="149936"
      par="experiments/cheap_branch/par/tho30_r15_sb.par"
      extra="-s SYM/tho30.sym"
      ;;
    tai35b_r15)
      dat="qaplib/tai35b.dat"; ub="283315445"
      par="experiments/cheap_branch/par/tai35b_r15.par"
      ;;
    tai35b_r13)
      dat="qaplib/tai35b.dat"; ub="283315445"
      par="experiments/cheap_branch/par/tai35b_r13.par"
      ;;
    tai35b_r9)
      dat="qaplib/tai35b.dat"; ub="283315445"
      par="experiments/cheap_branch/par/tai35b_r9.par"
      ;;
    tai40b_r15)
      dat="qaplib/tai40b.dat"; ub="637250948"
      par="experiments/cheap_branch/par/tai40b_r15.par"
      ;;
    *)
      echo "Unknown tag: $tag" >&2
      usage
      exit 2
      ;;
  esac

  local log="$LOGDIR/${tag}.log"
  echo ""
  echo "==> Running $tag ($dat, ub=$ub, jobs=$JOBS) -> $log"
  {
    echo "# tag: $tag"
    echo "# commit: $(git rev-parse --short HEAD) ($(git rev-parse --abbrev-ref HEAD))"
    echo "# date: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "# cmd: python3 bench/parallel.py $dat --jobs $JOBS --ub $ub --params $par${extra:+ --extra \"$extra\"}"
  } > "$log"

  if [[ -n "$extra" ]]; then
    python3 bench/parallel.py "$dat" --jobs "$JOBS" --ub "$ub" --params "$par" --extra "$extra" 2>&1 | tee -a "$log"
  else
    python3 bench/parallel.py "$dat" --jobs "$JOBS" --ub "$ub" --params "$par" 2>&1 | tee -a "$log"
  fi
}

for tag in "$@"; do
  run_tag "$tag"
done

echo ""
echo "==> Summary of saved logs in $LOGDIR:"
for tag in "$@"; do
  log="$LOGDIR/${tag}.log"
  nodes=$(grep -E "Nodes:" "$log" | tail -n1 | sed 's/^[[:space:]]*//')
  parline=$(grep -E "^parallel: [0-9]+ workers," "$log" | tail -n1)
  printf "  %-14s | %-28s | %s\n" "$tag" "${nodes:-?}" "${parline:-?}"
done
echo ""
echo "To push results back:"
echo "  git add $LOGDIR && git commit -m 'cheap-branch: add laptop logs' && git push"
