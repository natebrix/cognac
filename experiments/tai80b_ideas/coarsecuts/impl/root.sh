#!/bin/bash
# root.sh N ARM [HYPER [CP_ITERS]]: the root of taiNb with the production recipe of the coarse-cut study
# (../par/rootN.par: comb regions, cut.cp = 100:1000, CP_ITERS steps, default the file's) and,
# unless ARM is off, cut.hyper = HYPER (default 300:6). bnbdrv -d 0, state and DNN state kept.
# Output: $W/nN.ARM/{log.txt,dnn.txt,nodes.txt,root.state,warm/}.
set -u
n=$1; arm=$2; hyper=${3:-300:6}; iters=${4:-}
H=$(cd "$(dirname "$0")" && pwd); R=/home/user/cognac; W=${W:-/home/user/work/coarsecuts/impl/roots}; B=${B:-/home/user/work/coarsecuts/impl/latest/bnbdrv}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
D=$W/n$n.$arm; mkdir -p $D/warm
cp $H/../par/root$n.par $D/root.par
[ -n "$iters" ] && sed -i "s/^cut.cp_iters = .*/cut.cp_iters = $iters/" $D/root.par
[ $arm != off ] && sed -i "s/^cut.cp = 100:1000/cut.cp = 100:1000\ncut.hyper = $hyper/" $D/root.par
v=$(awk 'NR==1 {print $2+0}' $R/QAPSOLN/tai${n}b.sln)
rm -f $D/nodes.txt $D/dnn.txt
QAP_NODE_TRACE=$D/nodes.txt QAP_DNN_TRACE=$D/dnn.txt QAP_DNN_TRACE_HIST=1 QAP_DNN_WARM_DIR=$D/warm \
  nice -n 10 $B -p $D/root.par -u $((v+1)) -d 0 -o $D/root.state $R/qaplib/tai${n}b.dat > $D/log.txt 2>&1
echo "tai${n}b $arm exit $? $(cut -c1-400 $D/dnn.txt | sed 's/hist.*//')"
