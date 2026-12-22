#!/bin/bash
# The whole study for one instance. Run from the repository root:
#   experiments/tai80b_ideas/landscape/run.sh NAME K ROOTGAP_PCT [WORKDIR]
#   run.sh tai80b 7 2.0105 ; run.sh tai60b 7 0.4767 ; run.sh tai50b 5 1.1483
# One process at a time. CPU: about 50 minutes for tai80b, 20 for tai60b, 8 for tai50b.
#
# As run on Dec 20: tai80b's tabu step was cut off at facility 64 by a time limit and resumed with
# a last argument 64 and seed 2 (outputs tai80b.part1.fperm and tai80b.fperm; summary.py reads both),
# it also made 6 robust-tabu runs from random permutations (arguments "6 300000", 3.5-7.4% above the
# reference, of no use), its ILS step had 6 runs of 150,000 and a second set of 8 with seed 11
# (results/tai80b.ils_global2.log), and its k=2 check (the last argument of compose) was off.
set -euo pipefail
name=$1; K=$2; gap=$3; W=${4:-/home/user/work/landscape}
here=experiments/tai80b_ideas/landscape
mkdir -p "$W" $here/results
[ -x "$W/land" ] || g++ -O3 -march=native -std=c++17 -Wall -o "$W/land" $here/land.cpp
python3 $here/prep.py "$name" "$W" "$K" | tee "$W/$name.prep.log"
L="$W/land"; args="qaplib/$name.dat $W/$name.cl $W/$name.ref"
ref=$(head -1 QAPSOLN/$name.sln | awk '{print $2}')
$L selftest $args
# 1. exhaustive Hamming 2, 3, 4 around the reference; writes the single swaps ("atoms")
$L enum $args "$W/$name" "$gap" > "$W/$name.enum.log"
# 2. constrained tabu searches: facility a forced into cluster k; the 100 heaviest pairs flipped
$L tabu $args "$W/$name" 60000 60000 0 0 2.5 1 > "$W/$name.tabu.log"
# 3. a random walk over signatures within 1%, then iterated local search from 4 random permutations
$L ils $args "$W/$name" 1000000 1.0 4 100000 0.3 2.5 1 > "$W/$name.ils.log"
# 4. how many signatures are k disjoint cheap swaps away? (importance sampling; the last argument
#    checks the k=2 estimate against every pair)
: > "$W/$name.compose.log"
for pct in $gap 2.0105 1.0 0.5 0.25; do
  G=$(python3 -c "print(int($pct/100*$ref))")
  $L compose $args "$W/$name" "$W/$name.atoms" "$G" 32 15000 7 1 >> "$W/$name.compose.log"
done
# 5. the reference membership held fixed
$L within $args 200000 200 3 > "$W/$name.within.log"
python3 $here/linear.py "$name" "$W" >> "$W/$name.within.log"
python3 $here/coarse_gqap.py "$name" "$W" >> "$W/$name.within.log"
python3 $here/summary.py "$name" "$W" "$gap" $here/results | tee $here/results/${name}_summary.txt
