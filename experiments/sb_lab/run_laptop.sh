#!/usr/bin/env bash
# Run strong-branching (sb.exp=auto + sb.screen) hard-instance comparisons on a laptop
# and save logs under experiments/sb_lab/logs/<tag>.log so they can be committed & pushed.
#
# Usage:
#   ./experiments/sb_lab/run_laptop.sh --list
#   ./experiments/sb_lab/run_laptop.sh tho30_sb_auto_scr40 tho30_sb_auto_it50
#   ./experiments/sb_lab/run_laptop.sh tho40_d2_r15 tho40_d2_sb_scr40
#   ./experiments/sb_lab/run_laptop.sh wil50_d2_fire_auto150 wil50_d2_fire_scr50
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

JOBS="${JOBS:-8}"
LOGDIR="experiments/sb_lab/logs"
mkdir -p "$LOGDIR"

usage() {
  cat <<'EOF'
Available hard-instance SB run tags (logs -> experiments/sb_lab/logs/<tag>.log):

  --- tho30 full solves (ub=149936, SYM/tho30.sym; vs tho30_r15_sb: 8,436 nd / 4,091s CPU / 562s wall) ---
  tho30_sb_auto150        Rule 15 + d1 SB (sb.exp=auto, 150 iters, hybrid, early=2, reuse=1)  ~8 min
  tho30_sb_auto_scr40     Rule 15 + d1 SB (sb.exp=auto, sb.screen=40:2, hybrid, early=2, reuse=1) ~7 min
  tho30_sb_auto_it50      Rule 15 + d1 SB (sb.exp=auto, single-stage 50 iters, hybrid, early=2, reuse=1) ~6 min
  tho30_sb_auto_d12_scr40 Rule 15 + d1-2 SB (gap 2:0.06, sb.exp=auto, sb.screen=40:2)         ~7 min

  --- tho40 complete depth-2 subtree -F 26:10,8:0 (ub=240516, tho40c cuts; Nov 16 comb: 877 nd / 3,894s CPU) ---
  tho40_d2_r15            tho40c + Rule 15 (no SB control)                                    ~6 min
  tho40_d2_sb_scr40       tho40c + Rule 15 + d2 SB (auto + screen=40:2 + early=2 + reuse=1)   ~6 min
  tho40_d2_sb_d23_scr40   tho40c + Rule 15 + d2-3 SB (gap 3:0.06, auto + screen=40:2)         ~7 min

  --- sko42 complete depth-1 subtree -F 36:0 (ub=15812, sko42 cuts; Rule 9 baseline: 242 nd / 1.6 c7a CPU h) ---
  sko42_36_0_r15          sko42 + Rule 15 (no SB control)                                     ~10 min
  sko42_36_0_sb_scr40     sko42 + Rule 15 + d1 SB (auto + screen=40:2 + early=2 + reuse=1)    ~10 min
  sko42_36_0_sb_d12_scr40 sko42 + Rule 15 + d1-2 SB (gap 2:0.06, auto + screen=40:2)          ~12 min

  --- wil50 depth-2 firing A/B at -F 21:1,45:0 (ub=48816, m=48 pooled; tests c9 + speedup) ---
  wil50_d2_fire_auto150   Single-process firing (-d 2): auto, 150 iters, hybrid, early=2      ~25 min
  wil50_d2_fire_scr50     Single-process firing (-d 2): auto, screen=50:2, hybrid, early=2    ~12 min
  wil50_d2_sub_scr50      Complete subtree (-F 21:1,45:0): Rule 15 + d2 SB (auto, screen=50:2) (auto-checkpoints)

  --- tai40b full solve (ub=637250948, loose-QPB test of gated hybrid->ycov SB) ---
  tai40b_sb_d01_scr40     Rule 15 + d0-1 SB (auto + screen=40:2 + gated hybrid->ycov)         ~15 min

Examples:
  ./experiments/sb_lab/run_laptop.sh tho30_sb_auto_scr40 tho30_sb_auto_it50 tho30_sb_auto_d12_scr40
  ./experiments/sb_lab/run_laptop.sh tho40_d2_r15 tho40_d2_sb_scr40
  ./experiments/sb_lab/run_laptop.sh wil50_d2_fire_scr50 wil50_d2_fire_auto150
EOF
}

if [[ $# -eq 0 || "${1:-}" == "--list" || "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

echo "==> Building latest/bnbdrv (commit $(git rev-parse --short HEAD))..."
make -C latest -j"$JOBS" bnb

run_tag() {
  local tag="$1"
  local mode="parallel" dat="" ub="" par="" extra="" fdepth="0" use_ckpt=0
  case "$tag" in
    tho30_sb_auto150)
      dat="qaplib/tho30.dat"; ub="149936"
      par="experiments/sb_lab/par/tho30_sb_auto150.par"
      extra="-s SYM/tho30.sym"
      ;;
    tho30_sb_auto_scr40)
      dat="qaplib/tho30.dat"; ub="149936"
      par="experiments/sb_lab/par/tho30_sb_auto_scr40.par"
      extra="-s SYM/tho30.sym"
      ;;
    tho30_sb_auto_it50)
      dat="qaplib/tho30.dat"; ub="149936"
      par="experiments/sb_lab/par/tho30_sb_auto_it50.par"
      extra="-s SYM/tho30.sym"
      ;;
    tho30_sb_auto_d12_scr40)
      dat="qaplib/tho30.dat"; ub="149936"
      par="experiments/sb_lab/par/tho30_sb_auto_d12_scr40.par"
      extra="-s SYM/tho30.sym"
      ;;
    tho40_d2_r15)
      dat="qaplib/tho40t.dat"; ub="240516"
      par="experiments/sb_lab/par/tho40_r15.par"
      extra="-F 26:10,8:0"; fdepth="2"
      ;;
    tho40_d2_sb_scr40)
      dat="qaplib/tho40t.dat"; ub="240516"
      par="experiments/sb_lab/par/tho40_r15_sb_d2_scr40.par"
      extra="-F 26:10,8:0"; fdepth="2"
      ;;
    tho40_d2_sb_d23_scr40)
      dat="qaplib/tho40t.dat"; ub="240516"
      par="experiments/sb_lab/par/tho40_r15_sb_d23_scr40.par"
      extra="-F 26:10,8:0"; fdepth="2"
      ;;
    sko42_36_0_r15)
      dat="qaplib/sko42t.dat"; ub="15812"
      par="experiments/sb_lab/par/sko42_r15.par"
      extra="-F 36:0"; fdepth="1"
      ;;
    sko42_36_0_sb_scr40)
      dat="qaplib/sko42t.dat"; ub="15812"
      par="experiments/sb_lab/par/sko42_r15_sb_d1_scr40.par"
      extra="-F 36:0"; fdepth="1"
      ;;
    sko42_36_0_sb_d12_scr40)
      dat="qaplib/sko42t.dat"; ub="15812"
      par="experiments/sb_lab/par/sko42_r15_sb_d12_scr40.par"
      extra="-F 36:0"; fdepth="1"
      ;;
    wil50_d2_fire_auto150)
      mode="serial"
      dat="qaplib/wil50t.dat"; ub="48816"
      par="experiments/sb_lab/par/wil50_d2_fire_auto150.par"
      extra="-F 21:1,45:0 -d 2"
      ;;
    wil50_d2_fire_scr50)
      mode="serial"
      dat="qaplib/wil50t.dat"; ub="48816"
      par="experiments/sb_lab/par/wil50_d2_fire_scr50.par"
      extra="-F 21:1,45:0 -d 2"
      ;;
    wil50_d2_sub_scr50)
      dat="qaplib/wil50t.dat"; ub="48816"
      par="experiments/sb_lab/par/wil50_r15_sb_d2_scr50.par"
      extra="-F 21:1,45:0"; fdepth="2"
      use_ckpt=1
      ;;
    tai40b_sb_d01_scr40)
      dat="qaplib/tai40b.dat"; ub="637250948"
      par="experiments/sb_lab/par/tai40b_r15_sb_d01_scr40.par"
      ;;
    *)
      echo "Unknown tag: $tag" >&2
      usage
      exit 2
      ;;
  esac

  local log="$LOGDIR/${tag}.log"
  local trace="$LOGDIR/${tag}.sb.txt"
  local par_abs="$ROOT/$par"

  if [[ "$mode" == "serial" ]]; then
    echo ""
    echo "==> Running serial firing $tag ($dat, ub=$ub) -> $log"
    (
      cd "$ROOT/latest"
      OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 QAP_SB_TRACE="$ROOT/$trace" \
        ./bnbdrv -p "$par_abs" -u "$ub" $extra "$ROOT/$dat"
    ) 2>&1 | tee "$log"
    echo "==> Saved $log (SB trace: $trace)"
    return
  fi

  local cmd=(python3 bench/parallel.py "$dat" --jobs "$JOBS" --ub "$ub" --depth "$fdepth" --params "$par_abs")
  if [[ -n "$extra" ]]; then
    cmd+=(--extra "$extra")
  fi

  local resuming=0
  if [[ "$use_ckpt" -eq 1 ]]; then
    local ckdir="/tmp/qap-ckpt-${tag}"
    local ckpt="$ckdir/ckpt.state"
    mkdir -p "$ckdir"
    cmd+=(--checkpoint "$ckpt" --checkpoint-every 300)
    if [[ -f "$ckpt" ]] && grep -q "^node " "$ckpt"; then
      resuming=1
      cmd+=(--resume "$ckpt")
      echo ""
      echo "==> Resuming $tag from $ckpt -> $log"
    fi
  fi

  if [[ "$resuming" -eq 0 ]]; then
    echo ""
    echo "==> Running $tag ($dat, ub=$ub, jobs=$JOBS) -> $log"
  fi
  echo "    cmd: ${cmd[*]}"

  if [[ "$resuming" -eq 1 ]]; then
    {
      echo ""
      echo "=== RESUMED $(date '+%Y-%m-%d %H:%M:%S %Z') ==="
      OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 QAP_SB_TRACE="$ROOT/$trace" "${cmd[@]}"
    } 2>&1 | tee -a "$log"
  else
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 QAP_SB_TRACE="$ROOT/$trace" "${cmd[@]}" 2>&1 | tee "$log"
  fi
  echo "==> Saved $log"
}

for tag in "$@"; do
  run_tag "$tag"
done
