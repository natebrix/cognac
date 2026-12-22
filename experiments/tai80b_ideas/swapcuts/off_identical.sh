#!/bin/bash
# off_identical.sh WORKDIR PATCHED_BNBDRV: with cut.swap = 0 (the default) the patched solver against the
# unpatched one (latest/bnbdrv) on the allkeys recipes of experiments/bound_lab/integration (regions, pool,
# handover, extrapolation, penalty rules), incumbent = optimum + step. The logs, node traces and DNN traces
# must agree once their CPU times are removed.
W=$1; P=$2; R=$(cd "$(dirname "$0")/../../.." && pwd); S=$R/experiments/bound_lab/integration/allkeys
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p $W; cd $W
strip() { sed -E 's/cpu [0-9.e+-]+/cpu X/g; s/cpcpu [0-9.]+/cpcpu X/g; s/[0-9.]+ s\b/X s/g; /^ *[0-9]+ +[0-9]+\t/s/\t *[0-9.]+$/\tT/' "$1" |   # (the per-level tables end in a time)
   grep -v -i -E 'time|seconds|host|^Date|cpu|per second|elapsed' |
  grep -v -E '^settings [0-9]+ hash|^setting cut.swap(_eff)? [0-9.]+ default|^setting QAP_(DNN|NODE)_TRACE'; }   # the registry's new key; file names
for t in tai12b:39464925:1 tai15b:51765268:1 nug15:1150:2 nug16b:1240:2; do
  IFS=: read n opt d <<< "$t"
  grep -v "^dnn.dscale" $S/$n.par | sed "s#/home/user/qap/#$R/#g" > $n.par   # (dnn.dscale: a key retired on Dec 3)
  for v in base new; do
    B=$R/latest/bnbdrv; [ $v = new ] && B=$P
    rm -f $n.$v.dnn $n.$v.nodes
    ( cd $(dirname $B) && QAP_DNN_POOL_CHECK=20 QAP_DNN_TRACE=$W/$n.$v.dnn QAP_NODE_TRACE=$W/$n.$v.nodes nice -n 10 $B -p $W/$n.par -u $((opt + d)) $R/qaplib/$n.dat > $W/$n.$v.log 2> $W/$n.$v.err )
    strip $n.$v.log > $n.$v.log.s
    sed -E 's/ [0-9.]+$//' $n.$v.nodes > $n.$v.nodes.s
    sed -E 's/^pid [0-9]+ //; s/cpu [0-9.e+-]+/cpu X/g' $n.$v.dnn > $n.$v.dnn.s
  done
  r=same
  for f in log nodes dnn; do cmp -s $n.base.$f.s $n.new.$f.s || r="DIFFERENT($f)"; done
  echo "$n: $r | nodes $(wc -l < $n.new.nodes) dnn lines $(wc -l < $n.new.dnn) | $(grep 'New objective value' $n.new.log | tail -n 1) | phases $(grep -c 'cut 1' $n.new.dnn) pooled $(grep -c 'pool 1' $n.new.dnn)"
done
