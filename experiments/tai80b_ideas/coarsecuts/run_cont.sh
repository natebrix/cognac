#!/bin/bash
# Continue the saved root of taiNb for STEPS steps:  ./run_cont.sh N STEPS TAG MODE HYP_K [PRICE_FILE]
# MODE 0 control, MODE 1 + hypermetric rows (HYP_K new ones per 100 steps; CONT_HYP_MAX=s caps the support).
# Output cont_out/nN.TAG.txt and the final Y in cont_out/nN.TAG.Y.bin (for analyze.py and hyper_regions.py).
# The binary: make -C /home/user/work/coarsecuts/latest -f $PWD/cont.mk cont   (a private copy of latest)
set -u
n=$1; steps=$2; tag=$3; mode=$4; hk=$5; price=${6:-}
R=/home/user/cognac; W=/home/user/work/coarsecuts; mkdir -p $W/cont_out
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
v=$(awk 'NR==1 {print $2+0}' $R/QAPSOLN/tai${n}b.sln)
reg=$R/experiments/bound_lab/regions/regions/tai${n}b.comb.txt
[ $n = 50 ] && reg=$R/infra/phase1/recipes/tai50b.regions
cd $R/latest && CONT_SAVE_Y=$W/cont_out/n$n.$tag.Y.bin nice -n 10 $W/cont ../qaplib/tai${n}b.dat $W/roots/n$n/root.state $v.05 $reg $steps $mode $hk $price > $W/cont_out/n$n.$tag.txt 2>&1
