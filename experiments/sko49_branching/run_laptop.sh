#!/usr/bin/env bash
# Re-entrant M2 Pro laptop runner for sko42 -> sko49 branching experiments.
# Saves logs to experiments/sko49_branching/logs/<tag>.log (and <tag>.sb.txt).
# Supports Ctrl-C + restart via bench/parallel.py --checkpoint / --resume.
#
# Usage:
#   ./experiments/sko49_branching/run_laptop.sh --list
#   ./experiments/sko49_branching/run_laptop.sh d2_16_ctrl d2_16_r10_r12 d2_16_r12 d2_16_sb_r12 d2_16_sb_r12_reuse1
#   JOBS=8 ./experiments/sko49_branching/run_laptop.sh wave1
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
EXP="$ROOT/experiments/sko49_branching"
PAR="$EXP/par"
LOG="$EXP/logs"
CKPT="$EXP/ckpt"
mkdir -p "$LOG" "$CKPT"

JOBS="${JOBS:-8}"
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1

# Ensure solver is built
if [[ "${SKIP_BUILD:-0}" != "1" ]]; then
  make -C "$ROOT/latest" -j"${JOBS}"
fi

# Format: tag | mode(par|serial) | dat | sym | ub | fixes | depth | parfile | desc
TAGS=(
  # --- Wave 1: Fast canary depth-2 subtree 22:0,16:41 (7.7 c7a h ~= 23 min wall on M2 Pro 8w) ---
  "d2_16_ctrl|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:0,16:41|2|$PAR/sko42_d2_ctrl.par|22:0,16:41 control (R10 d2, R9 d3+)"
  "d2_16_r10_r12|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:0,16:41|2|$PAR/sko42_d2_r10_r12.par|22:0,16:41 R10 d2 + R12 d3+"
  "d2_16_r12|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:0,16:41|2|$PAR/sko42_d2_r12.par|22:0,16:41 pure R12 (auto la_exp)"
  "d2_16_sb_r12|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:0,16:41|2|$PAR/sko42_d2_sb_r12.par|22:0,16:41 d2 SB (auto/hyb/scr40/reuse2) + R12 d3+"
  "d2_16_sb_r12_r1|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:0,16:41|2|$PAR/sko42_d2_sb_r12_reuse1.par|22:0,16:41 d2 SB (reuse=1 ablation) + R12 d3+"
  "d2_16_d23_sb|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:0,16:41|2|$PAR/sko42_d23_sb_r12.par|22:0,16:41 d2+d3(gap>=0.04) SB (reuse2) + R12"

  # --- Wave 2: Heavier depth-2 confirmation (12-13 c7a h ~= 35-40 min wall each) ---
  "d2_10_ctrl|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:0,10:41|2|$PAR/sko42_d2_ctrl.par|22:0,10:41 control (R10 d2, R9 d3+)"
  "d2_10_r12|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:0,10:41|2|$PAR/sko42_d2_r12.par|22:0,10:41 pure R12"
  "d2_10_sb_r12|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:0,10:41|2|$PAR/sko42_d2_sb_r12.par|22:0,10:41 d2 SB (auto/hyb/scr40/reuse2) + R12 d3+"
  "d2_21_ctrl|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:1,21:0|2|$PAR/sko42_d2_ctrl.par|22:1,21:0 control (R10 d2, R9 d3+)"
  "d2_21_sb_r12|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:1,21:0|2|$PAR/sko42_d2_sb_r12.par|22:1,21:0 d2 SB (auto/hyb/scr40/reuse2) + R12 d3+"

  # --- Wave 3: Depth-1 validation (P=1 vs auto, and full candidate sko49 stack) ---
  "d1_22_9_old|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:9|1|$PAR/sko42_d1_old.par|22:9 current sko42_d2r10_sb_early (8.3 c7a h)"
  "d1_22_9_cand|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|22:9|1|$PAR/sko42_d12_cand.par|22:9 full sko49 candidate stack (d1-2 SB auto/hyb/scr40/reuse2 + R12)"
  "d1_36_14_old|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|36:14|1|$PAR/sko42_d1_old.par|36:14 old P=1 (picks c0; 22.3 c7a h)"
  "d1_36_14_auto|par|qaplib/sko42t.dat|SYM/sko42t.sym|15812|36:14|1|$PAR/sko42_d1_auto_r12.par|36:14 auto+hyb+scr40+reuse2 (picks c35) + R12"

  # --- Quick single-node continuation check on wil50 d2 (~38 min CPU / single thread) ---
  "wil50_d2_scr50_cont|serial|qaplib/wil50t.dat|SYM/wil50t.sym|48818|21:1,45:0|2|$ROOT/infra/phase1/recipes/wil50_d2r10_g150xl2_sb.par|wil50 d2 firing check (override via temp par)"
)

if [[ $# -eq 0 || "$1" == "--list" ]]; then
  echo "Available tags (JOBS=$JOBS):"
  echo "  Presets: wave1 | wave2 | wave3"
  for entry in "${TAGS[@]}"; do
    IFS='|' read -r tag mode dat sym ub fixes depth pf desc <<< "$entry"
    printf "  %-20s  %s\n" "$tag" "$desc"
  done
  exit 0
fi

# Expand preset groups
REQUESTED=()
for arg in "$@"; do
  case "$arg" in
    wave1) REQUESTED+=(d2_16_ctrl d2_16_r10_r12 d2_16_r12 d2_16_sb_r12 d2_16_sb_r12_r1 d2_16_d23_sb) ;;
    wave2) REQUESTED+=(d2_10_ctrl d2_10_r12 d2_10_sb_r12 d2_21_ctrl d2_21_sb_r12) ;;
    wave3) REQUESTED+=(d1_22_9_old d1_22_9_cand d1_36_14_old d1_36_14_auto) ;;
    *) REQUESTED+=("$arg") ;;
  esac
done

run_tag() {
  local want="$1"
  local found=0
  for entry in "${TAGS[@]}"; do
    IFS='|' read -r tag mode dat sym ub fixes depth pf desc <<< "$entry"
    [[ "$tag" == "$want" ]] || continue
    found=1
    local logfile="$LOG/${tag}.log"
    local sbtrace="$LOG/${tag}.sb.txt"
    local ckptfile="$CKPT/${tag}.state"
    echo "============================================================"
    echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] Running $tag: $desc"
    echo "============================================================"
    if [[ "$tag" == "wil50_d2_scr50_cont" ]]; then
      local tpar="$CKPT/wil50_d2_scr50_cont.par"
      grep -v -E '^sb\.(depths|exp|early|reuse|shortlist|screen|all)' "$pf" > "$tpar"
      cat >> "$tpar" <<'EOF'
sb.depths = 2:2
sb.k = 4
sb.shortlist = hybrid
sb.iters = 150
sb.screen = 50:2
sb.exp = auto
sb.early = 2
sb.reuse = 2
EOF
      rm -f "$sbtrace"
      (cd "$ROOT/latest" && QAP_SB_TRACE="$sbtrace" ./bnbdrv -p "$tpar" -s "$sym" -u "$ub" -F "$fixes" -d "$depth" "$ROOT/$dat") 2>&1 | tee "$logfile"
      return 0
    fi
    local resume_args=()
    if [[ -f "$ckptfile" ]]; then
      echo "Resuming $tag from existing checkpoint $ckptfile"
      resume_args=(--resume "$ckptfile")
    elif [[ -f "$logfile" ]] && grep -qE "^(parallel: .* workers,|    Total Time:)" "$logfile"; then
      echo "Skipping $tag (already complete in $logfile)"
      return 0
    else
      rm -f "$sbtrace" "$logfile"
    fi
    QAP_SB_TRACE="$sbtrace" python3 "$ROOT/bench/parallel.py" "$ROOT/$dat" \
      --solver "$ROOT/latest/bnbdrv" \
      --params "$pf" \
      --ub "$ub" \
      --jobs "$JOBS" \
      --depth "$depth" \
      --checkpoint "$ckptfile" \
      --checkpoint-every 300 \
      --extra "-s $sym -F $fixes" \
      ${resume_args[@]+"${resume_args[@]}"} 2>&1 | tee -a "$logfile"
    rm -f "$ckptfile"
    return 0
  done
  if [[ "$found" -eq 0 ]]; then
    echo "Unknown tag: $want (use --list)" >&2
    exit 1
  fi
}

for t in "${REQUESTED[@]}"; do
  run_tag "$t"
done
