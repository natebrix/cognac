#!/bin/bash
# probe.sh N REQUESTS OUT : run pair_probe on the saved root of taiNb
set -eu
n=$1
cd /home/user/work/pairs/n$n
v=$(awk 'NR==1 {print $2+0}' /home/user/cognac/QAPSOLN/tai${n}b.sln)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
nice -n 10 ../pair_probe /home/user/cognac/qaplib/tai${n}b.dat ${ROOT:-root.state} $v.05 clusters.txt sets.txt < $2 > $3
