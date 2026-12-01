#!/bin/bash
# infra/phase1/node.sh's coordinator loop and its watchdog (docs/coordinator_throughput.md), against a
# stand-in for `python -m coord.qapctl coordinator` that follows a script, one line a start:
#   exit RC S     log a line, wait S seconds, exit RC
#   slowstart S   wait S seconds, log a line, wait S more, exit 0
#   silent S      wait S seconds with no output, exit 0
# Checks: five quick exits in a row stop the run (the stopping marker); exits spaced out start the count
# afresh and the run goes on; a coordinator silent past the limit is stopped and restarted, counting
# from its own start when the log is old; one that logs in time is left alone.
#   bash tests/node_restart_test.sh
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/out"
sed -n '/^coord_watch() {/,/^}/p; /^coord_loop() {/,/^}/p' "$ROOT/infra/phase1/node.sh" > "$T/funcs.sh"
cat > "$T/fakepy" <<'EOF'
#!/bin/bash
line=$(head -1 "$FAKE_SCEN"); sed -i 1d "$FAKE_SCEN"
set -- $line
case $1 in
  exit) echo "coordinator: started"; sleep "$3"; exit "$2" ;;
  slowstart) sleep "$2"; echo "coordinator: first status"; sleep "$2"; exit 0 ;;
  silent) sleep "$2"; exit 0 ;;
esac
EOF
chmod +x "$T/fakepy"
cat > "$T/harness.sh" <<'EOF'
set -uo pipefail
OUT=$1/out; RUN=r; BK=b; EST=""; LOCAL=1; PY=$1/fakepy
step() { echo "STEP $*"; }
finish() { echo "FINISH $*"; }
source "$1/funcs.sh"
coord_loop; echo "returned $?"; [ -f "$OUT/stopping" ] && echo "stopping"
EOF
bad=0
check() {   # check NAME SCRIPT EXPECT [NOT]: run SCRIPT; its output must hold every ;-separated part of EXPECT, and not NOT
  rm -f "$T"/out/*
  [ -n "${OLDLOG:-}" ] && { echo old > "$T/out/coordinator.log"; touch -d '2 hours ago' "$T/out/coordinator.log"; }
  printf "$2" > "$T/scen"
  out=$(FAKE_SCEN="$T/scen" QAP_COORD_RAPID_S=${RAPID:-1800} QAP_COORD_PAUSE_S=0 QAP_COORD_SILENT_S=${SILENT:-3600} \
        QAP_COORD_WATCH_S=1 timeout 120 bash "$T/harness.sh" "$T" 2>&1)
  local ok=1 e
  IFS=';' read -r -a want <<< "$3"
  for e in "${want[@]}"; do echo "$out" | grep -q -- "$e" || ok=0; done
  [ -n "${4:-}" ] && echo "$out" | grep -q -- "$4" && ok=0
  if [ $ok = 1 ]; then
    echo "ok   $1"
  else
    echo "BAD  $1"; echo "$out" | sed 's/^/     /'; bad=$((bad + 1))
  fi
}
check "five quick exits in a row stop the run" "exit 1 0\nexit 1 0\nexit 1 0\nexit 1 0\nexit 1 0\nexit 0 0\n" "5 of 5 in a row;returned 1;stopping"
RAPID=2 check "exits spaced past QAP_COORD_RAPID_S start the count afresh" \
  "exit 1 3\nexit 1 3\nexit 1 3\nexit 1 3\nexit 1 3\nexit 1 3\nexit 0 0\n" "6 of 20 in all;returned 0" "2 of 5 in a row"
SILENT=3 check "a silent coordinator is stopped and restarted" "silent 30\nexit 0 0\n" "silent for;returned 0"
OLDLOG=1 SILENT=3 check "an old log: silence counts from the coordinator's start" "silent 30\nexit 0 0\n" "returned 0"
OLDLOG=1 SILENT=4 check "an old log, a coordinator that logs in time: left alone" "slowstart 2\n" "returned 0" "silent for"
check "a clean exit" "exit 0 0\n" "returned 0" "STEP"
[ $bad = 0 ] && echo "node restart: all checks passed" || { echo "node restart: $bad check(s) failed"; exit 1; }
