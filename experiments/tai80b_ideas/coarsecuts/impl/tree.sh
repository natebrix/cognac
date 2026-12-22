#!/bin/bash
# tree.sh N ARM [HYPER [BNBDRV ARGS...]]: taiNb with the small study's settings (experiments/triangle_slack/tai80b/
# grouped/small.zip, N.par: pool on, cut.cp = 100:1000, 250-step phases), incumbent = optimum + 1.
# ARM off: as archived. ARM on (or any other name): cut.hyper = HYPER (default 300:6) in [settings].
# Extra arguments go to bnbdrv (-d 1 stops below depth 1). Output: $W/nN.ARM.{log,trace,dnn}.
# Unpack small.zip into $W first.
set -u
n=$1; arm=$2; hyper=${3:-300:6}; shift; shift; [ $# -gt 0 ] && shift
R=/home/user/cognac; W=${W:-/home/user/work/coarsecuts/impl/small}; B=${B:-/home/user/work/coarsecuts/impl/latest/bnbdrv}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd $W
if [ $arm = off ]; then cp $n.par $n.$arm.par; else sed "s/^cut.cp = 100:1000/cut.cp = 100:1000\ncut.hyper = $hyper/" $n.par > $n.$arm.par; fi
v=$(awk 'NR==1 {print $2+0}' $R/QAPSOLN/tai${n}b.sln)
rm -f n$n.$arm.trace n$n.$arm.dnn
QAP_NODE_TRACE=$W/n$n.$arm.trace QAP_DNN_TRACE=$W/n$n.$arm.dnn nice -n 10 $B -p $n.$arm.par -u $((v+1)) "$@" $R/qaplib/tai${n}b.dat > n$n.$arm.log 2>&1
echo "tai${n}b $arm exit $? $(grep 'New objective value' n$n.$arm.log | tail -n 1) | $(grep -E '^ *Nodes:' n$n.$arm.log | tr -s ' ')"
