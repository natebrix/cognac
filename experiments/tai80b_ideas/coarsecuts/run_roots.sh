#!/bin/bash
# Roots for the coarse-cut study: production tai50b recipe, comb regions, 6,000 CP steps.
# usage: run_roots.sh N...   (one process at a time; outputs under /home/user/work/coarsecuts/roots/nN)
set -u
H=$(cd "$(dirname "$0")" && pwd); R=/home/user/cognac; W=/home/user/work/coarsecuts/roots
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for n in "$@"; do
  D=$W/n$n; mkdir -p $D/warm
  v=$(awk 'NR==1 {print $2+0}' $R/QAPSOLN/tai${n}b.sln)
  QAP_NODE_TRACE=$D/nodes.txt QAP_DNN_TRACE=$D/dnn.txt QAP_DNN_TRACE_HIST=1 QAP_DNN_WARM_DIR=$D/warm \
    nice -n 10 $R/latest/bnbdrv -p $H/par/root$n.par -u $((v+1)) -d 0 -o $D/root.state $R/qaplib/tai${n}b.dat > $D/log.txt 2>&1
  echo "n$n exit $? $(date -u +%T)" >> $W/done.txt
done
