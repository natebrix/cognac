#!/bin/bash
# mkroot.sh N CP_ITERS : converged-ish root of taiNb with a saved warm state
set -eu
n=$1; it=$2
cd /home/user/work/pairs
d=n$n; mkdir -p $d/warm
sed "s/cut.cp_iters = 250/cut.cp_iters = $it/" records/$n.par > $d/$n.par
cp records/$n.txt $d/
v=$(awk 'NR==1 {print $2+0}' /home/user/cognac/QAPSOLN/tai${n}b.sln)
cd $d
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
QAP_NODE_TRACE="$PWD/trace" QAP_DNN_TRACE="$PWD/dnn" QAP_DNN_WARM_DIR="$PWD/warm" \
  nice -n 10 ../latest/bnbdrv -p $n.par -u $((v+1)) -d 0 -o root.state /home/user/cognac/qaplib/tai${n}b.dat > log 2>&1
cat trace dnn
