#!/bin/bash
# d1.sh N ROOTDIR ARM [HYPER]: the depth-one children of a saved root (ROOTDIR/root.state, ROOTDIR/warm,
# ROOTDIR/root.par or ../par/rootN.par), resumed with bnbdrv -r ... -d 1: each child gets its first solve
# with the root's pool (dnn.giveup = 100 iterations) and, if that misses, a cut phase of at most CAP
# steps (cut.giveup = CAP:0, default 400; production is 2400). HYPER sets cut.hyper for the children
# (empty: unset, so rows of 4+ members in the root's pool are inherited but none are separated).
# Output: $W/nN.ARM/{log.txt,dnn.txt,nodes.txt,d1.state}
set -u
n=$1; root=$2; arm=$3; hyper=${4:-}; cap=${CAP:-400}
H=$(cd "$(dirname "$0")" && pwd); R=/home/user/cognac; W=${W:-/home/user/work/coarsecuts/impl/d1}; B=${B:-/home/user/work/coarsecuts/impl/latest/bnbdrv}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
D=$W/n$n.$arm; rm -rf $D; mkdir -p $D
cp -r $root/warm $D/warm; cp $root/root.state $D/root.state
sed "s/^cut.giveup = 2400:0/cut.giveup = $cap:0/" $H/../par/root$n.par > $D/d1.par
[ -n "$hyper" ] && sed -i "s/^cut.cp = 100:1000/cut.cp = 100:1000\ncut.hyper = $hyper/" $D/d1.par
v=$(awk 'NR==1 {print $2+0}' $R/QAPSOLN/tai${n}b.sln)
cd $D
QAP_NODE_TRACE=$D/nodes.txt QAP_DNN_TRACE=$D/dnn.txt QAP_DNN_WARM_DIR=$D/warm \
  nice -n 10 $B -p $D/d1.par -u $((v+1)) -r root.state --allow-settings-change -d 1 -o d1.state $R/qaplib/tai${n}b.dat > $D/log.txt 2>&1
echo "tai${n}b d1 $arm exit $? nodes $(grep -c '^node 1 ' $D/nodes.txt) $(grep -E 'DNN bound|cut phase' $D/log.txt | tr -s ' ' | tr '\n' ';')"
