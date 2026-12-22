#!/bin/bash
# off_identical.sh WORKDIR BASE_BNBDRV PATCHED_BNBDRV
# With cut.hyper unset and cut.swap = 0 (the defaults) the patched solver against the unpatched one on the allkeys recipes of
# experiments/bound_lab/integration (regions, pool, handover, extrapolation, penalty rules, strong
# branching by rule 9), incumbent = optimum + step: (1) the full solve: log, node trace and DNN trace;
# (2) the same search stopped at depth 2 with its frontier written: the state file, whose nodes carry
# the pools. Everything must agree once CPU times and the settings registry's new keys are removed.
W=$1; B0=$2; B1=$3; R=$(cd "$(dirname "$0")/../../../.." && pwd); S=$R/experiments/bound_lab/integration/allkeys
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p $W; cd $W
strip() { sed -E 's/cpu [0-9.e+-]+/cpu X/g; s/cpcpu [0-9.]+/cpcpu X/g; s/[0-9.]+ s\b/X s/g; /^ *[0-9]+ +[0-9]+\t/s/\t *[0-9.]+$/\tT/' "$1" |
  grep -v -i -E 'time|seconds|host|^Date|cpu|per second|elapsed' |
  grep -v -E '^settings [0-9]+ hash|^setting cut.hyper "" default|^setting cut.swap(_eff)? [0-9.]+ default|^setting QAP_(DNN|NODE|SB)_TRACE|^state file|^parameters file'; }
# nug17 and nug18: tests/par/sb.par (DNN strong branching at depths 1 to 3, whose child solves take the
# node's pool) with the pool and a cut phase switched on, prefix regions on side 0 (nug17) and the 3 x 6
# grid's on side 1 (nug18)
for t in tai12b:39464925:1 tai15b:51765268:1 nug15:1150:2 nug16b:1240:2 nug17:1732:2 nug18:1930:2; do
  IFS=: read n opt d <<< "$t"
  if [ -f $S/$n.par ]; then
    grep -v "^dnn.dscale" $S/$n.par | sed "s#/home/user/qap/#$R/#g" > $n.par   # (dnn.dscale: a key retired on Dec 3)
  else
    extra="pool.on = 1\ncut.zone = 1\ncut.warmy = 1\ncut.cp = 20:200\ncut.rounds = 4\ncut.iters = 50\ncut.freeze = 0\ncut.stall = 0"
    [ $n = nug18 ] && extra="$extra\ncut.grid = 3:6\ncut.side = 1"
    sed "s/^\[settings\]/[settings]\n$extra/" $R/tests/par/sb.par > $n.par
  fi
  for v in base new; do
    B=$B0; [ $v = new ] && B=$B1
    rm -f $n.$v.dnn $n.$v.nodes $n.$v.state $n.$v.d2.state
    rm -f $n.$v.sb
    ( cd $(dirname $B) && QAP_SB_TRACE=$W/$n.$v.sb QAP_DNN_POOL_CHECK=20 QAP_DNN_TRACE=$W/$n.$v.dnn QAP_NODE_TRACE=$W/$n.$v.nodes nice -n 10 $B -p $W/$n.par -u $((opt + d)) $R/qaplib/$n.dat > $W/$n.$v.log 2> $W/$n.$v.err
      nice -n 10 $B -p $W/$n.par -u $((opt + d)) -d 2 -o $W/$n.$v.d2.state $R/qaplib/$n.dat > $W/$n.$v.d2.log 2> $W/$n.$v.d2.err )
    strip $n.$v.log > $n.$v.log.s
    sed -E 's/ [0-9.]+$//' $n.$v.nodes > $n.$v.nodes.s
    sed -E 's/^pid [0-9]+ //; s/cpu [0-9.e+-]+/cpu X/g' $n.$v.dnn > $n.$v.dnn.s
  done
  r=same
  for f in log nodes dnn; do cmp -s $n.base.$f.s $n.new.$f.s || r="$r DIFFERENT($f)"; done
  if [ -f $n.new.sb ]; then cmp -s <(sed -E 's/ [0-9.]+ CPU s/ X CPU s/g' $n.base.sb) <(sed -E 's/ [0-9.]+ CPU s/ X CPU s/g' $n.new.sb) || r="$r DIFFERENT(sb)"; fi
  echo "$n: $r | nodes $(wc -l < $n.new.nodes) dnn lines $(wc -l < $n.new.dnn) | $(grep 'New objective value' $n.new.log | tail -n 1) | phases $(grep -c 'cut 1' $n.new.dnn) pooled $(grep -c 'pool 1' $n.new.dnn) | depth-2 state: $(wc -c < $n.new.d2.state) bytes, pool tokens $(grep -o 'P1/' $n.new.d2.state | wc -l), lines differing from base other than times and the settings hash: $(diff $n.base.d2.state $n.new.d2.state | grep '^>' | grep -c -v -E '^> (times|settings|t_level|t_strat|dnn_time|dnn_t_level|cut_t_level|sb_t_level) ') | strong-branching child solves $(grep -c . $n.new.sb 2>/dev/null)"
done
