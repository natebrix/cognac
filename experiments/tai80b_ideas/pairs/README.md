# Balanced dichotomies in the lifted space (pairs, membership bits)

**Dead for tai80b.** At converged roots of tai35b and tai40b the best dichotomy of
either kind has a weaker side that gains at most 8% of the root gap (16% for one
within-cluster pair on tai30b), and none of their 36 dichotomy sides closed, while
the solver's own line closed 89% and 93% of its children there (97% on tai30b) in a
median of 20 to 70 iterations. On tai80b itself, forcing any of the 30 heaviest facilities out of its
cluster, or flipping any of the 30 heaviest pairs, has a feasible witness within
0.02 to 0.42 root gaps of the best known solution (medians 0.18 and 0.16). The
side of a dichotomy that contradicts the best known solution therefore cannot
close until the relaxation is about five times tighter than at today's root.

Dec 20, 2026. Settings, commands and all outputs are below and in `results/`.

## What was compared

At a node, three ways to split, each bounded from the same saved root with the
root's cut pool frozen at its multipliers (`dnn_pool_bound`, as
`grouped/group_probe.C`), the same warm start, at most 200 iterations, no RC:

* **P, pair.** Facilities a and b on the same side of a partition of the locations
  (the clusters, or a set and its complement), or on different sides. "Same" sets
  Y[ia,jb] = 0 whenever i and j are in different parts, "different" whenever they
  are in the same part. These are zeros on entries of Y, which the solver cannot
  express, so a private copy takes an entry mask ([entry.patch](entry.patch), 26
  changed lines: the Y-step zeroes the entries and the Gilmore-Lawler certificate
  prices them out of the inner assignment problem of their row, as it does for
  `DNNParams::elim`).
* **M, membership bit.** Facility a inside a set of locations or outside it,
  through the existing mask `DNNParams::elim`.
* **A, the status quo.** The single-assignment children of the line the solver
  chose, each reduced and warm-started as the solver does (`dnn_warm_child`).

Sets are the clusters (locations joined at one tenth of the largest distance) and
every node of a single-linkage dendrogram below them ([geom.py](geom.py)).
Candidates are ranked on the root's Y ([score.py](score.py)): flow(a,b) s(1-s)
for a pair with same-side moment s, flow degree(a) z(1-z) for a bit with moment z.
"c" rows use the clusters only, "f" rows every set.

A gain is (child bound - lb0) / (cutoff - lb0), where lb0 is the root continued
for the same 200 iterations on its frozen pool, and 1 when the child is fathomed.
Every bound is a certified `lb`. Moments, scores and witnesses never prune.

**Check of the entry mask.** [tiny.py](tiny.py): on four seeded clustered
instances of size 8, 1,548 nonempty random nodes (one to four restrictions of the
five kinds) had certified bounds at or below the exact constrained minimum over
all 40,320 permutations; 1,161 were above the root bound.

## 1. Gains at converged roots

Roots: 3,000 CP steps for tai30b and tai35b (`mkroot.sh`), the archived 6,000-step
root for tai40b (`child_witness/tai40b-warm-root.zip`). The tai35b bound was still
1.09% below the optimum after 3,000 steps.

| Root | Gap | Kind | Dichotomies | Sides closed | Best min gain | Median gain, side with / without the optimum |
|---|---:|---|---:|---:|---:|---|
| tai30b | 0.046% | cP | 4 | 4 of 8 | 0.003 | 0.002 / closed |
| | | cM | 4 | 4 of 8 | 0.001 | 0.000 / closed |
| | | fP | 6 | 2 of 12 | 0.160 | 0.021 / 0.557 |
| | | fM | 6 | 3 of 12 | 0.113 | -0.090 / closed |
| tai35b | 1.09% | cP | 4 | 0 of 8 | 0.052 | 0.030 / 0.260 |
| | | cM | 4 | 0 of 8 | 0.058 | 0.058 / 0.283 |
| | | fP | 3 | 0 of 6 | 0.039 | 0.030 / 0.054 |
| | | fM | 3 | 0 of 6 | 0.076 | 0.043 / 0.019 |
| tai40b | 0.168% | cP | 2 | 0 of 4 | 0.039 | 0.172 / 0.326 |
| | | cM | 2 | 0 of 4 | 0.048 | 0.048 / 0.816 |

| Root | Line | Children closed | Iterations of the closed, median | Survivors (gain) | Line CPU s |
|---|---|---:|---:|---|---:|
| tai30b | r22 | 29 of 30 | 38 | the optimum's child | 54 |
| tai35b | r19 | 31 of 35 | 20 | 0.13, 0.46, 0.56, the optimum's child | 134 |
| tai40b | r23 | 37 of 40 | 70 | 0.06, 0.13, the optimum's child | 488 |

Full tables: [q1_tai30b.txt](q1_tai30b.txt), [q1_tai35b.txt](q1_tai35b.txt),
[q1_tai40b.txt](q1_tai40b.txt). A dichotomy (two sides) cost 9 to 17 CPU s on
tai30b, 36 to 43 on tai35b and 63 to 79 on tai40b.

What the tables show:

* **Splits are lopsided, not balanced.** The side that holds the optimum gains a few
  percent of the gap. The other side gains 0.2 to 0.8 and closes only on tai30b,
  where the gap is tiny. No candidate reached a min gain of 0.2.
* **At tai30b's root nothing is fractional at cluster level.** All 90 membership
  moments are within 0.012 of 0 or 1 and name the optimum's cluster, and none of
  the 435 pair moments is between 0.05 and 0.95. A cluster-level dichotomy there closes one side and leaves the other
  node unchanged. tai35b and tai40b do have fractional cluster moments (64 of 105
  bits between 0.05 and 0.95 on tai35b; typical 0.65 on tai40b, where the largest
  moment names the optimum's cluster for 39 of 40 facilities), and the gains are
  still lopsided.
* **A single assignment is a much sharper restriction.** A child of a line keeps a
  few percent of the relaxation's mass and its bound jumps past the cutoff in tens
  of iterations on a problem one size smaller. A dichotomy side keeps a third to
  two thirds of the mass and its bound moves little.
* Negative gains are bounds that had not recovered from the restriction in 200
  iterations.

## 2. Implied trees

`nodes` in the tables repeats one split until the gains add up to the gap:
N(G) = 1 + sum N(G - g_i). For the best dichotomy of each root it gives 27 nodes
(tai30b, within-cluster pair), 489 (tai35b) and 367 (tai40b), every one a
full-size solve; for a typical tai35b dichotomy (0.03, 0.28) it gives 2,281. The
same recursion on tai35b's line, with the optimum's child set aside, gives 1,157
nodes of which 1,054 are children that close in about 20 iterations and 103 are
survivors or their parents. The model is crude (it cannot represent the child that
holds the optimum, which neither scheme can close), so read it with the measured
trees below.

## 3. Trees

tai25b from its 3,000-step root (gap 0.087%, 0.043% after 200 more frozen-pool
iterations), cutoff optimum + 0.05, RC off, greedy choice by score, 200 iterations
per node on the root's frozen pool:

| Tree | Nodes | Fathomed | Iterations | CPU s | State at the end |
|---|---:|---:|---:|---:|---|
| Solver, frozen pool, 200-iteration cap (`cut.zone = 0`) | 215 | 193 | 8,053 | 48 | complete proof, optimum found |
| Solver, CP at every node (the root's recipe, 60 + 250) | 230 | 207 | 10,633 | 76 | complete proof, optimum found |
| P to depth 12 | 24 | 12 | 3,509 | 66 | 1 open node (holds the optimum), 99.95% of the gap closed |
| M to depth 12 | 26 | 13 | 3,794 | 112 | 1 open node (holds the optimum), 99.5% closed |

Here the gap is small against the cost of contradicting the optimum (section 5),
and both dichotomy trees are caterpillars: every side without the optimum closed at
once, in 50 to 190 iterations. That is still no gain. The solver's tree is also a
caterpillar (about 95% of the children close at each of its first ten levels), its iterations run on
shrinking problems (8,053 of them cost about what 2,000 cost at full size), and it
finishes. The dichotomy trees spent 3,500 to 3,800 full-size iterations to reach a
node that still has all 25 facilities free and cannot close; an unlimited M run
was at depth 15 and 98.7% when stopped ([results/tai25b.treeM_dive.out](results/tai25b.treeM_dive.out)).
CPU seconds are noisy (six jobs shared four cores); compare iterations.

tai35b from its 3,000-step root (gap 1.09%), the regime nearest tai80b, P to depth 4
against one level of the solver's line, same bound settings:

| Tree | Nodes | Fathomed | Iterations | CPU s | Open nodes | Gap closed on the open nodes |
|---|---:|---:|---:|---:|---:|---|
| Line r19, one level | 35 | 31 | 1,611 | 134 | 4 | 0.13, 0.46, 0.56, and 0.00 for the optimum's child |
| P to depth 4 | 30 | 0 | 6,000 | 585 | 16 | mean 0.33, best 0.54, the optimum's node 0.28 |

No side closed in four levels. The greedy score chose within-cluster pairs first
(facilities 5, 6, 34 on sets of two locations), whose sides gain 0.05 to 0.15 each.

tai30b (gap 0.046%) sits between the two. A P tree stopped after 26 nodes
(4,474 iterations, 175 CPU s) had closed 11 and was four levels down the optimum's
path, with the sides off that path needing two to five more levels each
([results/tai30b.treeP_partial.out](results/tai30b.treeP_partial.out)). The
solver's line r22 closed 29 of 30 children in 1,420 iterations and 54 CPU s.

## 4. How a node would carry each dichotomy

* **M.** An m x m bit mask on X (or an allowed-location set per facility). The DNN
  solve, the CP projector and the certificate take it today as `DNNParams::elim`.
  The tree does not: a `bnb.C` node is a partial permutation, and state files, the
  coordinator's ledger, the estimator's dives, Rule 9, symmetry and the child
  reduced-cost tests all read it that way. With `elim` set the solver also turns
  off the RC probes, the frozen-pool RC search and the exit certificate
  (`!par.elim` in `dnn.C`), and the CP projector leaves its fast path
  (`pstep_groups`). `geo.C`'s packets are this node in transient form.
* **P.** A list of (a, b, partition, same | different) per node; the Y-entry zeros
  are derived from it on the fly ([pair_probe.C](pair_probe.C), `entries`). Same is
  an equivalence, different carries across it, and with two parts different from
  the same facility means same (`DNode::close`). In the solver the plain Y-step
  and the certificate need the 26 lines of the patch. The CP projector would need
  the same zeros in `pstep` and `pstep_rows1` and must not take `pstep_groups`;
  this study did not do that, so every bound here is on the root's frozen pool.
* **Contraction does not exist here.** In graph partitioning "same cluster" merges
  two vertices. In the QAP two facilities in one cluster still occupy two
  locations with different distances to everything else, so the lifted matrix
  keeps its (m^2+1)^2 entries. Only a cluster-aggregated model could merge them.
* **What breaks without a fixed assignment.** `reduceQAP` removes one row and one
  column per level, folds the fixed facility's flows into the linear term, and
  `dnn_warm_child` contracts the state; an iteration at depth d costs what a
  problem of size m - d costs. A dichotomy node stays at size m at every depth.
  The node that holds the best known solution can never close against a cutoff
  just above it, so a proof must follow it down: about n levels of shrinking
  problems for single assignments, several bits per facility at full size for
  dichotomies. A facility whose allowed set shrinks to one location can be fixed
  and reduced, which is the single-assignment child again.

## 5. Why this does not transfer to tai80b

Pure combinatorics on the instance data ([offside.py](offside.py), no bound): for
a restriction that contradicts the best known solution (BKS), a constrained
2-exchange descent from the BKS gives a feasible witness. Its excess over the BKS
is an upper bound on the excess of that side's optimum. A side whose optimum is
within e root gaps of the BKS closes only if the relaxation's own gap on that
node is below e times the root gap.

| Instance | Root gap | Cluster moves (facility to another cluster) with a witness within one root gap | Median excess of flipping a top-20 or top-30 bit / pair, in root gaps | Fewest children within one gap on a location / on a facility |
|---|---:|---:|---|---|
| tai25b | 0.087% | 0 of 50 | 101 / 101 | 1 / 1 |
| tai30b | 0.046% | 0 of 60 | 115 / 80 | 1 / 1 |
| tai35b | 1.09% | 5 of 70 | 4.3 / 3.8 | 4 / 2 |
| tai40b | 0.168% | 3 of 120 | 10.8 / 4.5 | 2 / 2 |
| tai60b | 0.48% | 5 of 180 | 4.8 / 3.1 | 4 / 2 |
| **tai80b** | **2.0%** | **395 of 480** | **0.18 / 0.16** | **42 / 26** |

tai80b's root gap is five or six cluster moves wide; on every solved instance it
was a fraction of one. 42 of 59 sampled pairs of cheap moves were jointly within
the gap too (joint excess 0.93 of the sum), which extrapolates to about 50,000
two-move configurations inside the gap. The last column is the same
count for single assignments: the best location has 42 children with a witness
inside the gap (location 6, the row the solver branched on, has 43; 70 of its 80
children did branch), against 1 to 4 on the solved instances. Shrinking the gap
to a quarter (0.5%) would leave 9 on the best location and 107 cluster moves;
to a twentieth (0.1%), 4 and 12 ([offside.txt](offside.txt)).

The counts are lower bounds (a better search finds more witnesses), the excesses
upper bounds. tai60b's root bound is taken as 0.48% below its optimum.

## Reproducing

```bash
W=/home/user/work/pairs; P=$PWD/experiments/tai80b_ideas/pairs
cp -r latest $W/latest && (cd $W && patch -p1 < $P/entry.patch) && make -C $W/latest
make -C $W/latest -f $P/pair.mk P=$P pair_probe
unzip -q experiments/triangle_slack/tai80b/grouped/small.zip -d $W/records
(cd $W/tiny && python3 -I $P/tiny.py 3)             # entry-mask check, seeds 1 2 3 5
$P/mkroot.sh 30 3000                                # root.state in $W/n30
python3 -I $P/geom.py 30 $W/n30 && python3 -I $P/optfile.py 30 $W/n30/opt.txt
echo "dump dump.txt" | $P/probe.sh 30 /dev/stdin dump.out
python3 -I $P/score.py 30 $W/n30 6 200 r22 4 > $W/n30/q1.req
$P/probe.sh 30 q1.req q1.out && python3 -I $P/table.py 30 $W/n30 q1.req q1.out
echo "tree P 200 120 12 opt.txt" > $W/n25/treep.req && $P/probe.sh 25 treep.req treeP.out
python3 -I $P/offside.py 30 --cells                 # tai80b; `20 60 605295622 --cells` for tai60b
```

`results/` holds the requests and raw outputs of every run reported here.
