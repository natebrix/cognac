#!/bin/bash
# level.sh DIR N TO [BUDGET_S]: one more level of a tree kept level by level, so that an unfinished
# tree can be compared at equal depth: resumes DIR/d{TO-1}.state (TO = 0: starts at the root) with
# DIR/run.par and bnbdrv -d TO -o DIR/d{TO}.state; traces DIR/nodes.{TO}.txt, DIR/dnn.{TO}.txt, log
# DIR/log.{TO}.txt. BUDGET_S (default 3600): timeout of this level; an unfinished level leaves no state.
# DIR/run.par is the caller's (tree: small/N.par with or without cut.hyper; d1.sh's d1.par).
set -u
D=$1; n=$2; to=$3; budget=${4:-3600}
R=/home/user/cognac; B=${B:-/home/user/work/coarsecuts/impl/latest/bnbdrv}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
v=$(awk 'NR==1 {print $2+0}' $R/QAPSOLN/tai${n}b.sln)
cd $D; mkdir -p warm
from=""; [ $to -gt 0 ] && from="-r d$((to-1)).state --allow-settings-change"
rm -f nodes.$to.txt dnn.$to.txt d$to.state
QAP_NODE_TRACE=$D/nodes.$to.txt QAP_DNN_TRACE=$D/dnn.$to.txt QAP_DNN_WARM_DIR=$D/warm \
  timeout $budget nice -n 10 $B -p $D/run.par -u $((v+1)) $from -d $to -o d$to.state $R/qaplib/tai${n}b.dat > log.$to.txt 2>&1
rc=$?
echo "$(basename $D) level $to exit $rc: nodes $(grep -c '^node' nodes.$to.txt) branched $(awk '$1=="node" && $(NF-4)=="B"' nodes.$to.txt | wc -l) open after $(grep -m1 '^nodes ' d$to.state 2>/dev/null | cut -d' ' -f2) | $(grep 'Total Time' log.$to.txt | tr -s ' ')"
