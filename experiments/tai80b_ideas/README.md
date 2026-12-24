# tai80b: five ideas tested in one day (Dec 20, 2026)

Question: after the depth-two survey (5,457 nodes, 37% branch again, about 143,000 nodes at depth
three), what would change tai80b by orders of magnitude, and can it be built cleanly?

Five studies ran side by side on small instances (tai25b to tai40b) and on tai80b's data. Each
folder has its own README with the tables, the commands and what is certified.

| Folder | Idea | Verdict |
|---|---|---|
| `coarsecuts/` | Exact cluster-level inequalities; rows on more than three facilities | **Lead, in the solver.** Count rows on the existing regions close 66% of tai35b's root gap, 58% of tai40b's and 31% of tai50b's, certified, and halve the tai35b tree level by level. Those shares are a weak separator's: with 125 times the search tai50b's share at 3,000 steps goes from 20% to 40%, at the same CPU. **tai80b from scratch (the Mac, 3,000 steps): 806,538,648 with `10000:6:1000` against 801,860,630, +4.68M, gap 1.45% from 2.02%; 803,901,282 with `300:6`.** On tai80b's own plain root, 1,000 more steps: +70 thousand over the control with 300 rows a round, +502 thousand with 1,000, +1.43M with 3,000 and five times the search (803,784,653), rising 6 times as fast as the control at the end |
| `landscape/` | What any exact method has to refute on tai80b (no bound involved) | **Explains the tree.** About 1e9 memberships inside the 2.0% gap, about 2,500 inside 0.5% |
| `swapcuts/` | Cuts that say "no exchange improves the optimum" | **In the solver, off by default.** Halve the tai35b tree at the small recipe (5,573 to 2,614 nodes); limited on tai80b by real local optima |
| `membership/` | Branch on cluster membership, nodes that keep a mask | Loses as a tree; pays as "shaving" with a mask the node keeps |
| `pairs/` | Binary branching (pair together or apart, membership bits) | Dead |
| `lead/` | Two small tools of the coordinating session | `ydiag.py`, `stable.cpp` (below) |

## What the tree has to do (`landscape/`, data only)

A membership is the map facility -> cluster of its location (7 clusters on tai80b). Memberships
that hold a permutation within x of 818,415,043, counted by witnesses (lower bounds on the counts):

| within | tai80b | tai60b | tai50b |
|---|---:|---:|---:|
| 0.25% | 129 | 68 | 3 |
| 0.5% | 2.5e3 | 8.4e2 | 31 |
| 1% | 3.9e5 | 5.9e4 | 288 |
| 2.01% (tai80b's root gap) | **1.2e9** | 1.7e7 | 1.7e4 |
| its own root gap | **1.2e9** | **7.0e2** (0.48%) | 4.7e2 (1.15%) |

tai60b took 331,149 nodes and 3,597 core hours with 700 memberships inside its gap (its first
solve, Nov 17; with reduced-cost screening of children the same root gap is 740 nodes and 58 CPU h
since Dec 15, `tai60b-geo-base`). At tai60b's
relative gap tai80b has 1,484: twice as many, not a million times. The count on tai80b falls by
about 2.6 for each 1M of root bound. **The six orders of magnitude are the root gap.** A root
bound near 814.3M (gap 0.5%; today 801.96M) puts tai80b in tai60b's regime; nothing else measured
here moves the count by more than a small factor per level.

Two more facts from the same data:

- With the membership fixed, the inter-cluster cost (96% of the total) is linear in the
  arrangement inside the clusters to R^2 = 0.9974. What is left is seven small QAPs with linear
  terms (sizes 3, 10, 20, 10, 21, 10, 6), coupled at about 0.1M.
- Real 2-exchange local optima sit very close to the best known permutation
  (`lead/perm_check.py`: 0.019%, 0.062%, 0.070%, 0.13%, 0.19% above, 24 to 42 locations
  different, most with no facility in another cluster). No argument from exchanges removes those.

## The lead: count rows on the regional membership moments (`coarsecuts/`)

For one region S and facilities with signs b in {-1, 0, 1}, the number b.z of them inside S
(z the 0/1 membership) is an integer, so `(b.z - k)(b.z - k - 1) >= 0` for every integer k. With
three facilities these are the four triangle types the solver has; with four or more they are new
(the clique and cut inequalities of the Boolean quadric polytope, the hypermetric family). They
are rows on the same moments (p_i, W_ij) of the same regions and go through `CutProjector`
unchanged; separation is a local search on each region's covariance.

Certified, tai35b root (converged, gap 0.89%; triangles exhausted: none violated above 1e-3):

| arm, steps after the saved root | +1,500 | +4,500 |
|---|---:|---:|
| control (production cut phase continued) | 280,874,252 | 280,963,277 |
| + count rows, support >= 4 | +778,944 | **+1,555,897 = 62% of the root gap**, still rising |
| + count rows, support 4 to 6 | +743,651 | |
| exact coarse QAP inequality, priced | +221,298 | +464,630 (subsumed by the rows) |

tai40b (root not converged): +543,262 at +1,500 steps. tai30b (no gap): nothing.

### In the solver (`coarsecuts/hyper.patch`, applied to `latest/` on this branch)

One setting, `cut.hyper = K:S` (unset: today's solver, identical to the digit on tai12b, tai15b,
nug15, nug16b, nug17 and nug18, in two separate builds). A pool row is now `(region, k, members, signs)`;
the four triangles are its three-member cases and are written to state files as before. A child
keeps a row whose member it fixes (k less the member's sign if it went inside the region).
Validity: 300 random instances at n = 8 against enumeration, no bound above its node's optimum;
the same test with the right-hand side lowered by one fails on 38 of 40.

Roots from scratch through `bnbdrv`, certified, equal steps, `cut.hyper = 300:6`:

| root | steps | rows off | rows on | gain | of the root gap |
|---|---:|---:|---:|---:|---:|
| tai35b | 6,000 | 280,789,962 | 282,450,105 | +1,660,143 | 65.7% |
| tai40b | 3,000 | 635,055,622 | 636,322,848 | +1,267,226 | 57.7% |
| tai50b | 3,000 | 454,790,908 | 455,609,922 | +819,013 | 20.3% |
| tai50b | 6,000 | 455,451,615 | 456,513,610 | +1,061,995 | 31.5% |

The arm with the rows passes the other arm's final bound at step 1,640 on tai35b and tai40b, and
at step 2,750 of 6,000 on tai50b. Cost per step: +7% on tai35b, +0.2% on tai40b, none measurable
on tai50b (4,016 against 4,067 CPU s); estimated under 2% at n = 80.

The share falls as n grows. At 3,000 steps the rows close 42.5% of tai35b's gap, 57.7% of
tai40b's and 20.3% of tai50b's; as a share of the best known value, 0.43%, 0.20% and 0.18%. tai50b's
share is still growing at 6,000 steps (the rows-on arm gains 206 thousand in its last 1,000
steps, the other 140 thousand), but the trend is plain. Carried to tai80b at the same 3,000 steps
(an extrapolation from three instances, not a measurement), 0.2% of the best known value is about
1.6M: a tenth of the 16.5M gap, where the target is three quarters of it. So on this evidence the
count rows are one factor at n = 80, not the change of regime, unless its seven large clusters
behave differently from tai50b's.
(Dec 21: withdrawn. The numbers of this section are those of a search of 40 descents a region;
see "The search was the limit" and the tai80b section below.)

The tree below the tai35b root (production recipe, children's phases capped at 400 steps):

| | rows off | rows on |
|---|---:|---:|
| nodes at depths 1 to 5 | 871 | 393 |
| DNN CPU s at depths 1 to 5 | 3,062 | 1,234 |
| open at depth 6 | 300 | 60 |
| whole tree | stopped (unknown) | 985 nodes, optimum proved, 2,492 s |

The gain travels in the pool: the four hard depth-one children start 1.35M higher on average in
their first solve, and children that inherit the rows without separating any do as well as
children that separate (400 steps). With 250-step phases everywhere (the small study's recipe)
the rows gain nothing: tai25b 262 against 255 nodes, tai30b 849 against 959 at equal CPU. So the
rows belong in long phases (the root, the first levels) and in the pool below them.

Row size is not what limits tai50b: at 3,000 steps `300:10` gives 455,562,030 and `300:16`
455,563,598, against 455,609,922 for `300:6` (47 thousand less, with the same number of rows
active). Nor is K: 6,854 rows over 61 separations is well under 300 each.

### The search was the limit (Dec 21)

Those two sentences are true and miss the point: K did not bind on tai50b because the search
found few rows. It makes 40 greedy descents per region and separation. With more descents
(`cut.hyper = K:S:T`, T descents; tai50b's root, 3,000 steps, one core,
`coarsecuts/impl/results/starts_tai50b.txt`):

| `cut.hyper` | descents a region | bound | over no rows | share of the gap | rows added | active at the end | CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| unset | | 454,790,908 | | | | | 2,078 |
| `300:6` | 40 | 455,609,922 | +819,013 | 20.3% | 4,898 | 2,054 | 2,089 |
| `3000:6:200` | 200 | 456,003,092 | +1,212,184 | 30.1% | 17,622 | 3,826 | 1,984 |
| `3000:6:1000` | 1,000 | 456,257,779 | +1,466,871 | 36.4% | 29,380 | 5,442 | 2,024 |
| `3000:10:1000` | 1,000 | 456,258,752 | +1,467,844 | 36.4% | 32,092 | 5,190 | 2,002 |
| `10000:6:5000` | 5,000 | 456,408,884 | **+1,617,976** | **40.1%** | 71,138 | 7,128 | 2,091 |

- The gain doubles, from 20% to 40% of the gap, at the same steps and the same CPU: the search and
  the extra rows cost nothing measurable beside the Y-steps.
- Each five-fold step adds less (+393, +255, +151 thousand): if that ratio holds the family on
  these regions levels near +1.85M at 3,000 steps, 46% of the gap.
- Enumerating every row on four members exactly (a scratch build; the 2,000 most violated a
  region and separation offered) is not the way: with 40 descents it gives 455,857,660
  (+1,066,751, 26.5%, below 200 descents), and on top of 5,000 descents nothing (456,407,503
  against 456,408,884). The descents already find the four-member rows that matter; what more
  descents add is rows on five and six.
- Rows of up to ten members still add nothing (+973 over six).
- The gain is there early: +1.24M at step 1,000 with 1,000 descents, against +0.52M with 40.
- 3,000 steps with 5,000 descents (456,408,884) is within 105 thousand of 6,000 steps with 40
  (456,513,610).

Two more roots with `10000:6:5000`:

| tai50b root | no count rows | `300:6` | `10000:6:5000` | share of the gap |
|---|---:|---:|---:|---:|
| 6,000 steps, the 61 regions | 455,451,615 | 456,513,610 | **457,271,859** | 31.5% to 54.0% |
| 3,000 steps, 356 regions | 454,927,954 | | 456,622,840 | 45.5% of the 61-region gap |

- At 6,000 steps the wide search leaves a root gap of 1.55M (0.34%) where the plain root leaves
  3.37M (0.73%); CPU 4,266 s against 4,349 s.
- More regions (the union of `comb`, `line2`, `line4`, `hier`, `fspec2` and `random30`, 356
  without duplicates) add 214 thousand to the wide search's root at 3,000 steps and 137 thousand
  to the plain one, for 1.9 and 1.6 times the CPU (3,977 and 3,235 s, measured beside other
  jobs). The same CPU spent on steps gives more (the 6,000-step line above): regions are not the
  next lever.

Whole trees with `10000:6:5000` (the production-recipe trees of the sections below, the roots
and every level with the wide search; `coarsecuts/impl/results/levels_tai35b.txt`,
`levels_tai40b.txt`); both prove the optimum:

| | root, `300:6` | root, wide | tree nodes, `300:6` | tree nodes, wide | DNN CPU s, `300:6` | wide |
|---|---:|---:|---:|---:|---:|---:|
| tai35b (6,000-step root) | 282,450,105 | 282,662,437 (74% of the gap) | 984 | 865 | 1,733 | 1,544 |
| tai40b (3,000-step root) | 636,322,848 | 636,555,027 (68%) | 1,125 | 1,259 | 3,103 | 4,017 |

On these two the wide search does not pay in the tree: tai35b gains 12%, tai40b loses 12% in
nodes and 29% in CPU. Both trees are nearly one path with either setting (one to three nodes
branch per level), so their size is the path's length times the children per level and a
different choice at one level moves it more than the bound does: tai40b's wide tree has two or
three branching nodes at depths 4 to 9 where the other has one, and fewer at depths 11 and 12.
Where the tree is wide the search pays (tai50b's first level, 16 to 8 branching children, below).

Not on a grid instance (sko42, Dec 21; `coarsecuts/impl/results/levels_sko42.txt`). The run
recipe `sko42_d2r10_sb_early_r12.par` without strong branching, root and its 42 children, with
and without `cut.hyper = 10000:6:1000`: all 42 children branch in both arms. The root has no cut
phase (its gap 3.16% is outside `cut.zone`). At the children the plain arm finds a violated
triangle at 5 of 39 and runs a phase there (+19 to +23 on a gap of about 300, no row active at
the end); the count-row arm finds a few rows at each (686 over 39 phases, 17 active), so the
phase runs at 34, gains the same +16 to +23, and agrees with the plain arm to 0.006 on the 5
children both ran. The gain is the phase's 470 extra steps, not the rows, and the level's CPU
triples (1,350 to 4,123 s). On the grid family (sko49 with it) the moments of the 6 x 7 regions
violate almost no count row: this lever is the tai*b family's.

tai60b's root (Dec 21; the run recipe `infra/phase1/recipes/tai60b.par` as it is, 3,000 steps,
one core, `coarsecuts/impl/results/roots.txt`):

| tai60b root, best known 608,215,054 | no count rows | `10000:6:1000` |
|---|---:|---:|
| bound | 605,315,697 | **606,566,823** |
| gap | 2,899,357 (0.477%) | 1,648,232 (0.271%) |
| count rows found, active at the end | | 57,135, 8,325 |
| CPU s | 5,126 | 5,122 |

+1,251,126, 43% of the gap, at the same CPU. In the landscape table's terms the plain gap holds
700 memberships and the new one is just above the 0.25% line, which holds 68 (not counted at
0.271% itself).

What that is worth in the tree is not known, and less than the 331,149 nodes of the first solve
suggest: `tai60b.par` is the Dec 5 recipe (99,947 nodes, 1,088 CPU h), and the solves since
Dec 12 screen children by reduced costs. The current baseline, `tai60b-geo-base` (Dec 19,
`tai60b_probe2m.par`), is 740 nodes and 58.1 CPU h: its root is 605,515,697 after the
reduced-cost step, 52 of the 60 children are generated and 4 branch. So tai60b's tree is
nearly a path already, as tai35b's and tai40b's are, and the rows can only shorten it. Its use is
as the cheapest whole-tree test with the reduced-cost keys, which no run here has had with count
rows. The same root with `tai60b_probe2m.par` and `10000:6:1000` (one core, 4,980 CPU s): the
reduced-cost step takes 606,566,823 to **606,816,823** (gap 0.230%, the baseline's 0.444%) and
leaves **45 children, 15 excluded**, against 52 and 8. The whole tree is a run for the fleet
(`infra/phase1/specs/tai60b-hyper.spec`, both arms at one commit, about 58 CPU h for the
baseline arm); not launched.

The same recipe level by level here (one core, `level.sh`, Dec 21), beside the baseline's trace:

| tai60b, `tai60b_probe2m.par` | depth 1 | depth 2 | depth 3 | depth 4 | depth 5 |
|---|---:|---:|---:|---:|---:|
| baseline on record: nodes / branching | 52 / 4 | 118 / 3 | 114 / 12 | 79 / 14 | 105 / 12 |
| with `10000:6:1000`: nodes / branching | 45 / 2 | 19 / 2 | 12 / 5 | 51 / 6 | 17 / 9 |
| baseline: children left | 118 | 114 | 79 | 105 | 27 |
| with `10000:6:1000`: children left | 19 | 12 | 51 | **17** | 16 |
| baseline: node CPU s | 10,443 | 10,538 | 19,481 | 39,080 | 39,410 |
| with `10000:6:1000`: node CPU s | 6,848 | 3,885 | 13,159 | 21,873 | 15,031 |

The two branching children at depth one are two of the baseline's four (`44:45`, `44:58`), and
the reduced-cost screening then keeps 11 and 8 of their children where the baseline keeps 38 to
40 of each: the tighter bound and the screening multiply. At depth two the branching nodes are `44:58,43:45` and
`44:45,43:58`, two of the baseline's three, with 6 children each where the baseline generates 57
and 53.

Depth three (Dec 21 to 22): the 12 nodes are the baseline's 12 branching nodes of that depth,
row 1 at 19, 24, 29, 33, 39 and 59 under each of the two parents, and they cost the same there
and here (about 1,100 s each; the baseline's other 102 nodes are fathomed at 40 s apiece). With
the rows 7 of the 12 are closed (no child survives the reduced-cost screening) and 5 branch,
leaving 51 children against the baseline's 79 from all of depth three. The rows do not win at every node: `1:33`
has the lower bound here under both parents (606.77M and 606.78M against 607.05M) and keeps 22
children each time where the baseline keeps 11. Through depth three: 76 nodes and 23,892 CPU s
against 284 and 40,462.

Depth four (Dec 22): of the 51 nodes 28 are fathomed in their first solve, 17 in the phase, and 6
branch, all under `1:33` (row 22 at 9, 31 and 48 under each parent), with 1 to 5 children each:
17 children for depth five where the baseline has 105 (its depth five is its dearest level,
39,410 s). Through depth four: 127 nodes and 45,765 CPU s against 363 and 79,542, and the
baseline's tree has 376 more nodes below (17 more levels, 124,400 CPU s).

Depth five (Dec 22): 17 nodes, 8 closed and 9 branching (one of them with no child left), 16
children for depth six where the baseline has 27. From here the two trees are the same width
(the baseline's levels below are 27, 35, 32, 10, 15, ...), so what the rows saved is in depths
one to five: 144 nodes and 60,796 CPU s against 468 and 118,952.

Depth six (Dec 22): 16 nodes, 4 closed and 12 branching with one child each, so 12 nodes for
depth seven where the baseline has 35. 12,398 CPU s for the level; through depth six, 160 nodes
and 73,194 CPU s against the baseline's 495 nodes.

Depth seven (Dec 22): 12 nodes, 7 closed and 5 branching, 8 nodes for depth eight where the
baseline has 32. 9,602 CPU s for the level; through depth seven, 172 nodes and 82,796 CPU s
against the baseline's 530 nodes.

Depth eight (Dec 22): 8 nodes, 3 closed and 5 branching, 8 nodes for depth nine where the
baseline has 10, so the two trees are about the same width again. 7,524 CPU s for the level;
through depth eight, 180 nodes and 90,320 CPU s against the baseline's 562 nodes.

Depth nine (Dec 22): 8 nodes, 2 closed and 6 branching, 9 nodes for depth ten where the
baseline has 15. 6,614 CPU s for the level; through depth nine, 188 nodes and 96,934 CPU s
against the baseline's 572 nodes.

Depth ten (Dec 22): 9 nodes, 6 closed and 3 branching with one child each, 3 nodes for depth
eleven where the baseline has 14. 6,352 CPU s for the level. Through depth ten: 197 nodes and
103,286 CPU s against the baseline's 587 and 170,083. Depths six to ten alone are 53 nodes and
42,490 CPU s against 119 and 51,131: fewer nodes, each about twice as dear (800 s against 430),
so below depth five the rows save little and the gain stays what the upper levels gave. The
baseline has 152 nodes and 33,860 CPU s left below depth ten.

Depths eleven to thirteen (Dec 23): 3, 3 and 2 nodes, 4,203 CPU s, against the baseline's 14, 12
and 12 and 15,358. Every branching node keeps one child, so two chains go on. Through depth
thirteen: 205 nodes and 107,489 CPU s against 625 and 185,441.

**The tree ends at depth eighteen (Dec 23).** Depths fourteen to eighteen are two nodes each,
3,129 CPU s, and the last node finds 608,215,054 (the solve started from 608,215,055). With
the root: **216 nodes and 115,599 CPU s (32.1 h) against the baseline's 740 and 209,198
(58.1 h)**, 71% fewer nodes and 45% less CPU, 85 nodes fathomed by the first solve and 61 in
the phase. The baseline ran on AWS and this tree on the session's machine; the 12 depth-three
nodes the two trees share cost the same on both, so the CPU columns are comparable, but it is
one tree on one machine, not the AWS A/B.

The same holds on tai80b: every number above for `300:6`, the roots and the trees, is a number
for a weak separator. Running when this was written: tai50b's first level below the 6,000-step
root with `10000:6:5000`, to set beside the 16 branching children of `300:6` and the 24 without
rows.

### tai80b from scratch (Nathan's Mac, Dec 21 to 22): +2.04M at 3,000 steps with `300:6`, +4.68M with the wide search

The full pilot's root with `--hyper 300:6`, against the same recipe without count rows on the same
machine (`experiments/triangle_slack/tai80b`, "Full pilot on the Mac"; the first solves are
identical, 766,115,002.6947 at 370 iterations; `coarsecuts/impl/results/mac_tai80b_hyper300.txt`):

| step | no count rows | `300:6` | ahead by |
|---:|---:|---:|---:|
| 500 | 793,339,194 | 794,100,568 | +761,374 |
| 1,000 | 798,236,425 | 799,313,052 | +1,076,627 |
| 2,000 | 801,007,786 | 802,675,439 | +1,667,652 |
| 3,000 | 801,860,630 | **803,901,282** | **+2,040,651** |
| after the reduced-cost step | 801,960,631 | **804,051,282** | +2,090,651 |

- 12.3% of the root gap (16.55M to 14.51M before the reduced-cost step; 1.755% of the best known
  value after it), at the control's CPU (6,319 against 6,482 s in the phase), 4.7 GB.
- 7,565 count rows in 31 separations (244 each, under a cap of 300 with 40 descents), 3,893 active.
- The gap between the arms grows to the end: the last 500 steps add 539 thousand against 360.
- This is the weak setting. The session's guess before the result ("about level with the plain
  root") was wrong: it was read off the continuation below, where the rows are added to an iterate
  that has already run 3,000 steps without them and gain 70 thousand in 1,000 steps at the same
  setting. From scratch the rows work from step 250. The continuation arms are a comparison of
  doses, not a measure of what a dose is worth from scratch.
**The wider searches, from scratch on the same Mac (Dec 21 to 22, the two run side by side):**

| root, 3,000 steps | bound | ahead of no rows | gap | after the reduced-cost step |
|---|---:|---:|---:|---:|
| no count rows | 801,860,630 | | 2.023% | 801,960,631 |
| `300:6` | 803,901,282 | +2,040,651 | 1.773% | 804,051,282 |
| `3000:6:200` | 805,493,993 | +3,633,363 | 1.579% | 805,593,994 |
| `10000:6:1000` | **806,538,648** | **+4,678,018** | **1.451%** | **806,638,649** (1.439%) |

- 28% of the root gap in the same 3,000 steps. The root is now above where the plain recipe's
  child on the published permutation's path ends (`6:0`, 806,012,956 at its give-up, a shortfall
  of 12.40M; `experiments/triangle_slack/tai80b`, "Full pilot on the Mac"): the rows are worth
  more than a level of branching at the top.
- From scratch is the efficient way: 806.54M is what the continuation reaches 2,000 steps after
  3,000 plain ones (806,567,833 at 5,000 steps in all, below).
- All 80 children are kept in every arm; the reduced-cost step adds 100 to 150 thousand.
- Both chose row 6, as the plain root did, so the children are comparable one for one.
- Solver CPU 10,161 and 10,223 s against 6,916 for `300:6`, but these two shared the machine, so
  the difference is not a measured cost of the search (on one core here the wide search costs
  the control's CPU per step, tai50b, tai60b and the continuation). Peak 4.5 and 4.7 GB.
- **The same root with the AWS recipe as drafted (`infra/phase1/recipes/tai80b_hyper.par`), on the
  session machine alone (Dec 23; `coarsecuts/impl/results/tai80b_hyper_root.txt`):** 806,526,092 at
  step 3,000 and **806,626,092** after the reduced-cost step (1.440%), 80 children on row 6, within
  12.6 thousand of the Mac's root, so the frontier run should start from this bound. Against the
  same machine's root without count rows (801,882,800; 801,982,800 after the reduced-cost step) the
  rows add 4,643,292, 28.1% of the root gap, for 0.7% more CPU (28,876 s against 28,677; 2.0% more
  in the phase). That is the measured cost of the wide search at the root, one process on the
  machine. 66,663 count rows found in 31 separations, 12,459 active at the end.

**The two children of the plain pilot, from the `10000:6:1000` root (the Mac, Dec 21, the two side
by side; `coarsecuts/impl/results/mac_tai80b_wide.txt`):**

| | plain pilot | from the rows root |
|---|---:|---:|
| `6:0` (the published permutation's child): first solve | 802,131,858 (110 it) | 802,239,245 (150 it) |
| phase best at steps 100, 250, 500, 750 | 803.04, 804.30, 805.29, 805.73M | 804.30, 806.52, 808.06, 808.87M |
| final, at the give-up (step 1,000) | 806,012,956 | 809,379,110 |
| after the reduced-cost step | 806,012,956 | **809,629,111** |
| shortfall | 12,402,087 (1.52%) | **8,785,932 (1.07%)** |
| children kept | 79 | 79 |
| `6:1` (first sibling): first solve | 812,725,506 (110 it) | 815,104,884 (260 it) |
| fathomed at phase step | 724 | **170** |
| iterations in all | 834 | 430 |

- At `6:0` the rows are worth 3.62M, 29% of the shortfall; less than at the root (4.68M), so
  rows and branching overlap: the plain child gains 4.15M on its root, this one 2.84M.
- The child starts low. Its first solve (802.24M) is the plain child's, 4.30M below its own
  parent's bound, and the phase is back at the parent's level only at step 250. It is stopped
  by `cut.giveup = 1000:0` while still adding 0.51M in 250 steps (the plain child 0.28M). On
  tai50b and tai60b the children with rows end their first solve at the parent's level
  (457.1 to 457.3M under a root of 457.27M; 606.6 to 606.8M under 606.57M). Why this child does
  not is still open (next section): 44% of its CPU (the first solve's 772 s and about 265 phase
  steps at 2.4 s) re-earns what its parent had.
- In the depth-two sample's terms (`infra/phase1/runs/tai80b-depth2/depth2.txt`: 3.6% of the
  children branch under a parent gap below 5M, 34% from 5 to 10M, 67% above), 8.79M is in the
  middle band and 12.40M in the top one.
- The sibling fathoms in half the iterations. CPU on the shared Mac is not comparable (1,729
  against 1,474 s for the sibling, 3,173 against 2,043 s for `6:0`).

- A state written with `cut.hyper` set by a build between `4b00721b` and `2991373d` (Dec 20,
  5:28 PM to Dec 21, 12:46 AM Pacific) hashes the unset `cut.swap` keys too: the current solver
  refuses it without `--allow-settings-change`. Children of such a root: keep that build's binary.

**Six children of the root with the AWS recipe, on the session machine (Dec 23; each alone,
`infra/phase1/recipes/tai80b_hyper.par`, `coarsecuts/impl/results/tai80b_hyper_kids.txt`),
against the plain frontier's records of the same nodes (`tai80b-depth2/depth2.txt`):**

| child | plain: short after its phase, children | with count rows from the root | closer by | CPU s |
|---|---|---|---:|---:|
| `6:66` | 3,251,453, 77 | **closed** at phase step 818 | | 8,624 |
| `6:14` | 3,890,124, 78 | 97,286 short, **1 child** (`9:59`) | 3.79M | 10,284 |
| `6:40` | 6,461,256, 79 on row 75 | 2,691,443 short, 78 on row 11 | 3.77M | 10,533 |
| `6:79` | 9,621,077, 79 on row 11 | 5,924,603 short, 79 on row 11 | 3.70M | 9,352 |
| `6:53` | 10,129,044, 79 on row 75 | 6,071,768 short, 79 on row 75 | 4.06M | 10,515 |
| `6:49` | 13,664,854, 79 on row 9 | 9,127,580 short, 79 on row 9 | 4.54M | 10,242 |

- The rows are worth 3.7M to 4.5M at depth one whatever the child's gap, most of the root's 4.64M,
  and the Mac's 3.62M at `6:0`. The two children under 4M short in the plain run are finished or
  all but finished at depth one; 14 of the plain frontier's 70 branching children were that close.
- `6:14,9:59` then closes at phase step 290 (2,702 CPU s), so `6:14` and everything below it take
  12,986 CPU s (3.6 h) here; the plain run's 78 children of `6:14` alone are about 16.9 CPU h
  (781 s each in its sample).
- No child moves a band and a half: the 13.66M child is now where the plain run's 9M children were.
  Read through the plain depth-two sample's rates by parent gap (a projection, not a measurement:
  it takes a node with rows at a given gap to behave as a plain node at that gap, which the paired
  depth-two children below test), a shift of 3.9M at every child leaves 4,423 depth-two nodes
  instead of 5,457, about 3,550 CPU h at that level instead of 6,277, and about 62 thousand
  depth-three nodes instead of 143 thousand. A factor of two or so on the tree below depth one,
  not a different order of size.
- Cost: 9,925 CPU s a node on average (first solve 2,300 to 2,700, the phase 6,000 to 8,000). Every
  first solve ends below the root's bound again (803.4M to 811.1M under 806.63M), as on the Mac.
- `6:53`, `6:79` and `6:49` branch on the plain run's row, so their children pair one for one with
  the four the plain depth-two run drew under each.

**The four paired children of `6:53` (Dec 24; same file):** each alone from `6:53`'s saved state,
against the same node in `infra/phase1/runs/tai80b-depth2`.

| child of `6:53` | plain: first solve, outcome, CPU s | rows: first solve, outcome, CPU s |
|---|---|---|
| `75:39` | 818,427,159, closed there, 573 | 819,157,440, closed there, 374 |
| `75:75` | 815,055,442, closed in the phase, 1,346 | 818,434,918, closed there, 1,011 |
| `75:76` | 810,750,989, 3,308,129 short, 77 on row 9, 8,634 | 814,098,006, closed at phase step 722, 5,924 |
| `75:12` | 809,837,131, 3,286,005 short, 76 on row 9, 8,502 | 813,306,652, closed at phase step 920, 6,940 |

- All four close: 14,249 CPU s, where the plain run's four take 19,055 and leave 153 depth-three
  children.
- The gain carries to depth two at about its depth-one size: the first solves that do not close at
  once are 3.35M to 3.47M above the plain ones (`6:53` itself gained 4.06M), and the two nodes the
  plain run left 3.3M short close, late in the phase (steps 722 and 920 of 1,000). It neither
  compounds nor fades here.
- That is what the projection above assumes, a shift of the same size at every node. Its rate for
  a parent at `6:53`'s gap is one child in three branching; none of four is a one-in-five draw
  under it, so this sample agrees with the projection and does not improve on it.
- A node that closes in the phase costs 5,900 to 6,900 CPU s against 8,500 for the plain node that
  runs its 1,000 steps and branches.

**Four children of `6:40`, where the rows do not pay (Dec 24; same file).** With rows `6:40` ends
2.69M short and branches on row 11; the plain run's ended 6.46M short and branched on row 75, so
these are not pairs. Locations 9, 30, 51 and 71 of the 78:

| | closed in the first solve | closed in the phase, at step | CPU s each | mean |
|---|---|---|---|---:|
| plain, row 75 (`75:47`, `75:69`, `75:68`, `75:54`) | 2 | 190, 170 | 241, 322, 1,980, 1,875 | 1,105 |
| rows, row 11 (`11:9`, `11:30`, `11:51`, `11:71`) | 1 | 227, 581, 334 | 163, 2,249, 4,636, 2,919 | 2,492 |

- Both sides close every child, so the node count below `6:40` is the same, and the rows side pays
  more for each: at these means about 205 thousand CPU s for `6:40` and its 78 children (56.9 h)
  against 87 thousand for the plain run's 79 children (24.2 h, before its own node). Four draws
  each, on different rows: the difference in means is 1.3 standard errors, a suggestion and no more.
- Where it could come from: the plain children on row 75 start their phase 3.2M to 3.4M above their
  parent's bound and need under 200 steps; the rows children on row 11 start at their parent's bound
  (815.6M to 816.2M under 815.72M) and need 230 to 580 steps for the last 2.3M to 2.8M. Either row
  11 is the weaker row here (the rule picks by the dual sums, which the rows change), or what the
  rows leave of a gap is slower to close than the same gap in a plain node. The second would make
  the projection's CPU column optimistic: its rate for children of a parent under 5M short is 0.29
  CPU h, these cost 0.69. Under `6:53` (6.07M short) the four cost 0.99 CPU h against its 1.16.
- The solver has no setting to force a branching row, so the two readings are not separated here.
  The AWS depth-two sample (four draws under every parent) measures the sum over rows and parents
  directly against `tai80b-depth2`.

**Paired depth-two children that the rows do not close (Dec 24; same file).** The children that
branched in the plain run under the two harder parents, `6:49` and `6:79`:

| child | plain: first solve, after the phase, children, CPU s | rows: first solve, after the phase, children, CPU s | gain |
|---|---|---|---:|
| `6:49,9:20` | 808,317,271, 5,364,996 short, 77 on row 11, 8,882 | 810,737,881, 1,538,556 short, 74 on row 11, 8,985 | 3.83M |
| `6:79,11:19` | 810,905,335, 4,259,043 short, 77 on row 9, 8,423 | 814,098,721, 773,267 short, 46 on row 9, 8,293 | 3.49M |

- The same 3.5M to 3.8M again at depth two, at the plain node's cost, and neither closes. The
  reduced-cost step excludes 4 of 78 children at 1.54M short and 32 of 78 at 0.77M (`6:14`, 97
  thousand short, kept one of 79).
- **Four depth-three children of `6:49,9:20`** (locations 10, 32, 52, 71 of the 74; no plain
  counterpart was run): all four close in the first solve, 456, 363, 382 and 893 CPU s, 523 on
  average. So the node and everything below it are about 13 CPU h at that rate. The plain node is
  5.36M short with 77 children; at the plain depth-two rate for such a parent (1.16 CPU h a child,
  a third branching again) its next level alone is about 89 CPU h.
- **Two levels down, by the same kind of projection.** Across the seven nodes that do not close on either side the
  rows are worth 3.5M to 4.5M, at both depths, and the three that close with rows gained at least
  3.3M: the tree with rows reads as the plain tree with every node about 3.6M closer. Half of the plain depth-two sample's
  branching nodes are inside that (53 of 107; their median is 3.63M short). Taking the plain sample
  node by node, shifting parents and nodes by 3.6M, thinning the children of a node under 2.5M short
  as the three reduced-cost counts above, and costing depth three by the plain depth-two rates per
  parent band (none of which is measured at depth three):

  | | depth-two nodes | depth-three nodes | depth-three CPU h | depth-four nodes |
  |---|---:|---:|---:|---:|
  | plain | 5,024 | 141 thousand | 83 thousand | 1.29 million |
  | rows, 3.6M shift (3.3M to 3.9M) | 4,145 | 65 thousand (72 to 58) | 26 thousand (30 to 24) | 0.30 million (0.38 to 0.29) |

  (The plain column is the fresh draw only, so 5,024 and 141 thousand, not the report's 5,457 and
  143 thousand.) The factor grows with depth, about 2 in depth-three nodes, 3 in depth-three CPU
  and 4 in depth-four nodes, because a constant shift trims every level again. It is still a
  constant shift: several times fewer nodes over the whole tree, as tai60b measured (3.4 times
  fewer nodes, 1.8 times less CPU), and not what by itself brings tai80b into reach.

### A child's first solve climbs back from far below (Dec 22)

The trace gave only where a first solve stopped. With its value at every check
(`QAP_DNN_TRACE_FIRST=1`, `| fhist` in the DNN trace; `results/firstsolve.txt`):

| first solve, value at check | 10 | 20 | 40 | 60 | 80 | 100 | 110 |
|---|---:|---:|---:|---:|---:|---:|---:|
| tai50b depth 2 under `31:47`, triangles in the pool (parent 456.13M) | 429.2 | 448.6 | 457.9 | | | | |
| tai50b depth 2 under `31:43`, `10000:6:5000` rows in the pool (parent 458.04M) | 417.5 | 444.0 | 453.7 | 456.1 | 457.2 | 457.8 | 458.1 |
| tai80b `6:0`, plain root (801.86M), triangles | 764.3 | 783.5 | 794.9 | 798.5 | 800.5 | 801.6 | 802.05 |
| tai80b `6:0,11:37` under a 300-step phase with rows (805.37M) | 790.2 | 799.1 | 804.1 | 805.6 | 806.4 | 806.7 | 806.84 |

- Every warm child starts 2 to 9% below its parent at the first check and climbs back; the
  bound it reports is where the give-up rule (`dnn.giveup_warm = 100`) stops the climb. On
  tai80b the plain child passes its parent near iteration 105, just as the rule first looks.
- The Mac's `6:0` under the `10000:6:1000` root stopped at 802.24M after 150 iterations with
  its primal value at 780.85M, below its own bound: a climb cut off far from the end. Its
  converged value cannot be below the parent's 806.54M (the rows a child drops say nothing
  once the row is fixed, `remap_pool`). **Not reproduced here:** the local grandchild, with
  12,414 inherited rows, passes its parent at iteration 60, sooner than the plain child.
- Not the scale of the solve (`poolscale.py`): with the Mac root's 23,489 rows priced in, the
  objective's largest entry is 1.165 times the plain one; tai60b's root 1.176, the local plain
  root 1.73. What does differ is the pool: on the Mac root the rows of four or more members
  carry 48% of the multiplier weight (425M of 882M, constant 207M), in the local child 15%
  (110M of 732M, constant 38M). tai60b's root has the heavy kind too (constant 128M) and its
  children are back at their parent by iteration 110, so that is a difference, not a cause.
- The phase after the first solve has its own flat start: its running best first passes the
  first solve's value at step 60 (Mac `6:0`), 70 (local `6:0`) and 170 of 200 (local
  grandchild). In the grandchild the phase's 1,632 s bought 0.51M over the first solve.
- To see the Mac child's climb itself: `pilot.py FOLDER path --full --hyper 10000:6:1000
  --variant long --set dnn.giveup=600 --set dnn.giveup_warm=600 --set cut.giveup=100:0` (the
  root's folder and build; writes `long.*` beside the child's files).

### Where a node's steps go after the first solve (Dec 22)

Three suspects for the steps a node spends below a value it already had, each tried on a node
that finishes in minutes to an hour (`results/firstsolve.txt`):

| suspect | test | result |
|---|---|---|
| the first solve is cut off too early | tai80b `6:0,11:37`, first solve to 600 iterations | 807.80M at 600 (806.84M at 110); at the CPU of the recipe's 110 + 200 phase steps, 807.50M against the phase's 807.35M. The 100-step phase after it adds nothing |
| the scheduled full eigendecomposition (`dnn.refresh = 120`) | the same first solve, and a tai50b child's, with `dnn.refresh = 1000000` (and 40 on tai50b) | **nothing.** The check after a refresh reads lower (tai80b: 1.12M at iteration 130, 0.55M at 250; tai50b 0.06M) and the two runs agree again 40 iterations later (0.001M apart at 240; tai50b 459.591M, 459.590M and 459.593M at 600) |
| the change of penalty between first solve and phase (`w=0.36` to `wc=2.88`) | `dnn.beta_sched = w=2.88,wc=2.88` on tai60b depth-3 node `44:45,43:58,1:19` and on tai80b `6:0,11:37` | **mixed: a shorter phase on the tai60b node, a lower bound on tai80b.** See below |

- The long first solve says what frozen rows are worth on that node: about 2.4M over the parent
  (805.37M), most of it by iteration 300. A phase is still what moves a far node (the Mac's
  `6:0` ended 2.8M over its parent after 1,000 steps and was still climbing); a longer first
  solve is not a substitute.
- The refresh's setback is in the value a check reads, for 30 to 40 iterations. It explains the
  plateaus every 120 steps in the Mac child's running best, and costs a solve nothing unless it
  stops inside one.

**The phase starts below the first solve it follows.** In the tai60b tree with rows, every
node but one that runs a phase has the phase's own value at step 100 below its first solve's
(41 of 42 nodes at depths 1 to 4; mean 0.09M to 0.20M below), and at depth 4 a fifth are still
below at step 250. The phases there run 600 to 1,000 steps, so the first 100 to 250 regain what
110 iterations at `w` had reached. The solver's own comment says as much for near phases
(`cut.cp_wc_gap`: "the change of penalty costs the first 30-150 iterations").

Both ways on two nodes (first solve 110 iterations in each; the phase's running best, M):

| phase step | first solve | 50 | 100 | 200 | 300 | 500 | 750 |
|---|---:|---:|---:|---:|---:|---:|---:|
| tai60b node, `w=0.36,wc=2.88` | 606.96 | 606.96 | 606.96 | 607.09 | 607.36 | 607.77 | 607.91 |
| tai60b node, `w=2.88,wc=2.88` | 605.72 | 606.47 | 607.03 | 607.50 | 607.75 | 607.87 | 607.98 |
| tai80b `6:0,11:37`, `w=0.36,wc=2.88` | 806.84 | 806.84 | 806.84 | **807.35** | | | |
| tai80b `6:0,11:37`, `w=2.88,wc=2.88` | 803.24 | 804.80 | 806.00 | 806.96 | | | |

- At the phase's penalty the first solve is worse on both (tai60b: it starts at 410M, not 564M,
  and ends 1.24M lower; tai80b 705M, not 790M, and 3.60M lower), and the phase that follows has
  no flat start.
- On the tai60b node that is worth a quarter to a third of the steps: the phase reaches the
  recipe's step-500 value near step 310 and its step-750 value near step 570. Both runs fathom
  at the same reduced-cost probe (step 750; the probes come at 100, 250, 500, 750), so there the
  lead bought nothing.
- On tai80b it loses: 3.6M behind after the first solve, the phase is still 0.39M behind at
  step 200 (806.96M against 807.35M; 807,312,133 against 807,652,434 after the reduced-cost
  step), at the same CPU (2,367 s and 2,460 s). The recipe's flat 160 steps are not idle: its
  phase's own value at step 100 is 806.80M, 0.04M under the first solve.
- So the low start of a child is not the change of penalty (the parent's phase ended at `wc`
  and the child starts lower there), and the recipe's two penalties stand for tai80b. It would
  not be a free setting on tai60b either: at depth 4 half the children fathom in their first
  solve at `w` (28 of 51), and they share their parent's
  inherited bound with the ones that need 1,000 steps.
- What is left of the flat start on tai80b is the rows: at equal iterations the frozen first
  solve is ahead of the phase (807.56M at iteration 310 against 807.35M at 110 + 200), as in the
  root's continuation below, where each round of new rows costs before it pays.

### Seven children of one tai80b node: none closes in 200 steps; five of six grandchildren close (Dec 22)

How many of a node's children close cheaply decides the tree, and this study's own runs had not
looked off the best known permutation. The plain recipe's survey of Dec 19 to 20 had
(`tai80b-frontier`, `tai80b-depth2`, `../triangle_slack/tai80b/README.md`): 70 of the root's 80
children branch, `6:0` is the sixth hardest of them (12.39M short), and 2,034 (± 128) of the
5,457 depth-two nodes branch, into about 143,000 depth-three nodes. Depth three is sampled
under five hard parents (`tai80b-rows`, `tai80b-nbest`, Dec 20 to 21,
`../triangle_slack/tai80b/choices/`): under `6:20` and `6:36` on row 75, 76% of 5,762
depth-three nodes close in the first solve, at 23 CPU minutes a node, and hand on about
22,900 depth-four nodes.
The local `6:0` (805,766,494 after the reduced-cost step, 79 children on row 11; its root is
the plain 3,000-step one and its own phase 300 steps, so it is 3.86M under the Mac's `6:0` and
0.26M under the survey's) and every 13th of its children, each alone, the pilot's recipe with
`10000:6:1000`, the phase stopped at step 200 (`coarsecuts/impl/results/children_tai80b.txt`,
about 2,400 CPU s a child):

| child of `6:0` | first solve | phase, step 100 | step 200 | after the reduced-cost step | short of 818.42M | children |
|---|---:|---:|---:|---:|---:|---:|
| `11:72` | 812.37 | 813.72 | 815.50 | 816.00 | 2.41 | 71 |
| `11:46` | 812.92 | 813.43 | 814.79 | 815.24 | 3.17 | 75 |
| `11:7` | 808.17 | 810.18 | 811.96 | 812.51 | 5.90 | 76 |
| `11:20` | 808.89 | 809.69 | 810.78 | 811.33 | 7.08 | 78 |
| `11:59` | 807.65 | 807.91 | 809.08 | 809.58 | 8.84 | 78 |
| `11:33` | 806.65 | 807.11 | 808.03 | 808.48 | 9.94 | 78 |
| `11:37` (the best known permutation) | 806.84 | 806.84 | 807.35 | 807.65 | 10.76 | 78 |

- No child closes, and the reduced-cost screening excludes at most 7 of a child's 78 lines: at
  this parent and this phase length the node count is multiplied by about 75 a level. The
  survey says the same of this parent without count rows (4 of 4 drawn children branch, 76.5
  children each), so rows on the children alone, under a parent no stronger, change nothing
  at depth two.
- The children differ by 8M, and the one on the best known permutation is the weakest of the
  seven and the slowest (0.51M in 200 steps where the others gain 1.4M to 3.8M). Runs along
  that path, which is all this study had for tai80b below the root, understate the other children.
- All seven are still climbing when stopped (0.25M to 0.38M over the last 20 steps), so 200
  steps is a floor. The recipe's phase is 1,000, and the median child `11:20` with it does not
  close either: 813.80M at step 1,000 (811.52M at 300, 812.49M at 500, 813.25M at 750),
  814.05M after the reduced-cost step, 4.36M short, 77 of its 78 children left, 7,305 CPU s.
  The last 200 steps add 0.36M, so a longer phase would not close it at any cost worth
  paying. Under this parent a typical depth-two node costs two hours and hands on 77
  children.
- **Depth three is where the leaves start.** Every 13th of `11:20`'s 77 children after its
  full phase (they inherit 814.05M), the phase again stopped at step 200:

  | child of `6:0,11:20` | first solve | step 200 | after the reduced-cost step | outcome | CPU s |
  |---|---:|---:|---:|---|---:|
  | `75:48` | 820.92 | | | closed by the first solve | 234 |
  | `75:22` | 818.53 | | | closed by the first solve | 336 |
  | `75:35` | 818.45 | | | closed by the first solve | 679 |
  | `75:61` | 818.49 | | | closed by the first solve | 767 |
  | `75:74` | 816.75 | 818.36 | closed | closed at step 200 (0.05M short, then every line excluded) | 1,653 |
  | `75:7` | 813.94 | 814.56 | 815.01 | 3.41M short, 74 children | 1,678 |

  Five of six close, four of them without a phase, at 891 CPU s a node on average against the
  parent's 7,305. One of six is a wide reading (a 95% interval for the branching share of 0.4%
  to 64%). Taken at face value, this depth-two node's subtree is its own 2.0 hours, 19 hours of
  depth three (77 nodes) and about 13 branching nodes handing on some 950 depth-four nodes of
  unknown cost. `75:7` with the recipe's full phase does not close either: 815.99M at step
  1,000 (815.36M at 500), 816.24M after the reduced-cost step, 2.18M short, 71 children,
  6,787 CPU s. Six of its 71 children (every 12th, 200 steps): five close in the first solve
  (818.45M to 818.86M, 292 to 585 CPU s) and `9:37` branches with 68 children after 1,816 CPU s,
  its own bound (814.20M) still 2.04M below the 816.24M it inherits. So depth four reads like
  depth three, one in six going on at 629 CPU s a node on average: the leaves are cheap and a thin
  chain of hard nodes continues, each gaining little on its parent. The plain recipe's samples
  read the same at depth three (76% closed by the first solve, 23 CPU minutes a node), so
  these six show no gain from count rows put on under a plain root.
- **The run that would show the gain** is the Dec 19 to 20 pair again with count rows from the
  root: `infra/phase1/specs/tai80b-hyper-frontier.spec`, then `tai80b-hyper-depth2.spec`
  (`infra/phase1/recipes/tai80b_hyper.par`, the frontier's recipe plus `cut.hyper`; same
  machines, hours and seed). Drafted Dec 22, not launched. Count rows had not been through
  the coordinator before: nug18 with them closes at 1,930 in its local mode (235 nodes, 108
  units, 199 of 221 traced nodes inheriting rows from another unit; 239 nodes without).
- The Mac's `6:0` is at 809.63M with a 1,000-step phase behind it. If its children sit the same
  3.86M higher, the two best of these seven would close by step 200, `11:7` would be 2.0M
  short and the median 3.2M. That is an assumption, not a measurement: the Mac's children
  have not been run off the path.
- The Mac has run two children of its root with count rows: `6:1` starts at 815.10M and closes
  at phase step 170, the best known permutation's `6:0` starts at 802.24M and ends 1,000
  steps 8.79M short, against 12.39M in the survey. `6:1` is one of the ten children that
  close without count rows too, so its closing says nothing about them; `6:0`'s 3.6M is the
  one paired reading of what the rows (root and child) give at depth one. The survey's
  gaps for the 70 children that branch are the other half of such pairs. The pilot takes any child since
  Dec 22: `pilot.py FOLDER sibling --full --hyper 10000:6:1000 --pick N` runs the
  root's N-th child off the path (from 0; `6:N+1` on this root) as `sibling-N`, beside the
  files of the others.

### tai80b itself: 1,000 more steps from the 3,000-step root

The root of this session's own run (801,882,800 at step 3,000, before the reduced-cost step),
continued by the prototype without count rows and with at most 300 and at most 1,000 new ones
per round (4 to 6 members, a round every 100 steps), certified, one core, 2.3 hours an arm
(`coarsecuts/impl/results/cont_tai80b.txt`):

| step after the root | control | 300 a round | 1,000 a round | 1,000 a round, ahead of the control by |
|---:|---:|---:|---:|---:|
| 200 | 801,976,968 | 801,935,040 | 801,928,632 | -48,336 |
| 400 | 802,126,612 | 802,049,057 | 801,928,632 | -197,980 |
| 600 | 802,227,869 | 802,163,991 | 802,330,703 | +102,834 |
| 800 | 802,270,698 | 802,291,830 | 802,616,118 | +345,419 |
| 1,000 | 802,353,502 | 802,423,480 | **802,855,911** | **+502,410** |

- The root is not converged at 3,000 steps: plain steps add 470,702 in the next 1,000 (the root's
  own last 1,000 added 829,408). If that decay holds (two points), the plain bound ends near
  803.0M, a gap of 1.9%.
- The rows cost at first (each round of new rows unsettles the iteration) and then pay: with
  1,000 a round the bound does not move for 400 steps, passes the control before step 600 and
  ends 502 thousand ahead, twice the control's gain over the root (+973 against +471 thousand).
  Over the last 300 steps it climbs 369 thousand against the control's 126 (2.9 times); with 300
  a round, 227 thousand.
- **The cap was the limit at n = 80, as it was not at n = 50.** With 300 a round the cap binds
  every round (+70 thousand at step 1,000); with 1,000 it binds twice, and from the third round
  on the search itself is the limit: it returns 670 to 1,040 rows from its 40 descents per region
  (5,520 descents, duplicates and rows already held included) and 600 to 990 of them are new. Of
  8,083 rows added, 2,440 are active at the end (845 of 3,000 with the smaller cap), and the
  bound's rate follows the active rows. So more descents is the next thing to try, not more members.
- CPU is the control's (8,486 against 8,667 s): 8,083 sparse rows beside 21,700 triangles cost
  nothing measurable.
- All 29,795 rows (24,712 with the smaller cap) hold at 25 random permutations.

So at n = 80 the rows work, late and at a rate set by how many are separated.

**With 200 descents a region and at most 3,000 rows a round** (`on3s`, the same 1,000 steps,
8,580 CPU s):

| step after the root | control | 40 descents, 1,000 a round | 200 descents, 3,000 a round | ahead of the control by |
|---:|---:|---:|---:|---:|
| 400 | 802,126,612 | 801,928,632 | 801,928,632 | -197,980 |
| 500 | 802,176,820 | 802,099,739 | 802,262,997 | +86,177 |
| 600 | 802,227,869 | 802,330,703 | 802,683,747 | +455,878 |
| 800 | 802,270,698 | 802,616,118 | 803,251,349 | +980,651 |
| 1,000 | 802,353,502 | 802,855,911 | **803,784,653** | **+1,431,151** |

The bound gains 1.90M over the root in 1,000 steps where plain steps gain 0.47M (4.0 times), and
over the last 300 steps 796 thousand against 126 (6.3 times), with no sign of slowing: +241
thousand in the last 100. It is already above where the plain bound was extrapolated to level
(803.0M). The cap of 3,000 binds for the first eight rounds (7,423 rows found at the first, 3,409
at the ninth); 5,343 of 26,877 rows are active at the end; all 48,589 rows hold at 25 random
permutations. Three doses, three answers (+70 thousand, +502 thousand, +1.43M at step 1,000): the
extrapolation from the smaller roots (a tenth of the gap) was a statement about a search of 40
descents and a cap of 300, and is withdrawn. Where the rows level at n = 80 is not known.
The long arm (Dec 21): 3,000 steps from the same plain root with 1,000 descents and at most
10,000 rows a round, certified every 100 steps (`coarsecuts/impl/results/cont_tai80b.txt`):

| step | 500 | 1,000 | 1,500 | 2,000 | 2,500 | 3,000 |
|---|---:|---:|---:|---:|---:|---:|
| bound | 802,726,868 | 804,806,283 | 805,894,636 | 806,567,833 | 807,023,305 | **807,350,825** |
| added in these 500 steps | | 2,079,415 | 1,088,353 | 673,197 | 455,472 | 327,520 |

At step 1,000 it is +2,452,781 over the control's 802,353,502 (+1,431,151 for 200 descents and
3,000 rows). At step 3,000 the gap is 11,064,218, 1.35% (2.02% at the root): 5.47M of the root's
16.53M gap in 3,000 steps, with 119,612 count rows found and 16,424 active; all 153,868 rows
hold at 25 random permutations; 25,891 CPU s, the control's cost per step. Each 500 steps add
0.62, 0.68, 0.72 of what the 500 before added. At a constant 0.72 the arm would level near
808.2M (gap 1.25%); the ratio is rising, so that is a floor on where it levels, not an estimate.
Either way the rows alone leave tai80b well short of the 0.5% of the landscape section (814.3M).
The control at equal steps (it had reached step 2,000 when the container restarted on Dec 21;
its last 1,000 steps were not run again):

| step | 500 | 1,000 | 1,500 | 2,000 |
|---|---:|---:|---:|---:|
| control, no count rows | 802,176,820 | 802,353,502 | 802,508,533 | 802,620,568 |
| long arm | 802,726,868 | 804,806,283 | 805,894,636 | 806,567,833 |
| ahead | 550,048 | 2,452,781 | 3,386,103 | **3,947,265** |

The control adds about 25K per 100 steps by then, so the plain root has levelled and what the
long arm adds after step 2,000 (0.78M) is the rows'.

Not known: a tree at n >= 50 past its first level.

## Swap cuts (`swapcuts/`), and their limit on tai80b (`lead/stable.cpp`)

For a fixed assignment r:a and a free cell (s,b), "if b sits at s, exchanging it with a must not
help" is linear in Y and holds at every global optimum. Priced, these rows fathom all six
off-path depth-one nodes that the standard tree branches on tai25b, tai30b and tai35b (certified).
They do nothing at a root or on the optimal path.

`stable.cpp` asks what such rows leave inside the row-6 children of tai80b: the cheapest
permutation found with facility a at location 6 that no exchange with location 6 improves
(`lead/stable6.txt`; witnesses from simulated annealing, so upper bounds). Of the 70 children the
survey branched, 18 hold such a permutation inside the child's own gap: swap rows cannot close
those at that gap. For 52 no witness was found inside the gap, which proves nothing (the search
is weak). So at depth one the rows can remove at most three quarters of the branching children.
A real factor per level, not orders of magnitude, and it multiplies with a better bound.

### In the solver (`swapcuts/swaprows.patch`, applied to `latest/` on this branch)

`cut.swap = K` (0, the default: today's solver, identical on tai12b, tai15b, nug15, nug16b, nug17
and nug18, logs, traces and depth-2 state files). A row is a cut of the projector like a
triangle, with its multiplier from the projection; it travels in the pool as type 9 and a child
rebuilds it from its own assignment. `cut.swap_eff` (0.01) is the least violation, relative to
the row's norm, that adds a row.

These are optimality cuts. A certified bound with them holds for the global optima inside the
node, which is all a fathom needs, and not for the node's own minimum: in the enumeration test
the traced bound is above the node's minimum at 17% of nodes. The traces do not flag this beyond
` swap A/N` on the DNN line. That flag in the node trace, and a look at every analysis that reads
a traced bound as a minimum, come before any production run.

Validity: 720 enumerated runs at n = 7 and 8 over six instance families end on the optimum, and
no node holding an optimum is bounded above it (4,297 such nodes, 51,033 rows priced); 288 more
with the reduced-cost keys, and 288 with both row kinds in the same phases. On this branch's
build, with `cut.swap = 50` alone and with `cut.hyper = 300:6`, the six small problems above all
prove their optimum (nug17 and nug18 with strong branching on the pool), and the DNN traces
match those of the build the trees below were checked against.

Full trees, small recipe (250-step phases), incumbent = optimum + 1, `cut.swap = 50`:

| | rows off: nodes | DNN iterations | CPU s | rows on: nodes | DNN iterations | CPU s |
|---|---:|---:|---:|---:|---:|---:|
| tai25b | 262 | 11,526 | 78 | 215 | 10,055 | 64 |
| tai30b | 849 | 55,255 | 505 | 622 | 33,609 | 489 |
| tai35b | 5,573 | 250,981 | 10,950 | 2,614 | 121,355 | 4,869 |

Where tai35b's gain comes from: locations 18 and 19 are near twins, and without the rows the
solver proves the hard part of the tree once per labelling of the pair. Three depth-one siblings
(132, 1,705 and 289 nodes, 40% of the tree's CPU) are the optimal subtree with the two
exchanged; with the rows each is one node, fathomed by one strongly violated row (0.22 to 0.35 of
its norm). Inside the shared optimal subtree 3,419 nodes become 2,583. On tai30b no row is that
strong (0.004 to 0.03) and the rows trade a few expensive shallow losses for many cheap deep
gains. So the first question for tai80b needs no solve: is any row above 0.01 of its norm on the
saved depth-one states? Row 6's near twins are locations 9 and 11.

Both row kinds together, tai35b, the production-recipe tree below the 6,000-step root with the
count rows (the tree of the table above, `cut.swap = 50` added; `coarsecuts/impl/results/levels_tai35b.txt`):

| | count rows | count and swap rows |
|---|---:|---:|
| nodes, whole tree | 984 | 654 |
| DNN iterations | 62,371 | 43,351 |
| children that branch at depth one | 3 | 1 |
| nodes at depth two | 102 | 34 |

Optimum proved in both. Nine swap rows in the whole tree, seven of them priced: the two depth-one
siblings that the count rows leave open are fathomed in their phase, and one more twin subtree
goes at depth eight. So the two kinds do different work and their gains multiply here: the count
rows shrink every subtree, the swap rows remove the twin images. (With neither, the same tree had
871 nodes through depth five and 300 open at depth six when it was stopped.)

tai40b, the same recipe below its 3,000-step roots, three arms side by side
(`coarsecuts/impl/results/levels_tai40b.txt`); all prove the optimum:

| | no rows | count rows | count and swap rows |
|---|---:|---:|---:|
| nodes, whole tree | 1,436 | 1,125 | 759 |
| DNN iterations | 94,400 | 75,008 | 54,118 |
| DNN CPU s | 4,515 | 3,103 | 2,500 |
| nodes at depth two | 117 | 39 | 39 |

A factor of 1.9 in nodes and 1.8 in CPU, less than on tai35b, and for a plain reason: tai40b's
tree is nearly one path already (two or three nodes branch per level with no rows), and a path of
40 levels with every child bounded is about 700 nodes. With both kinds one node branches at each
of the first fifteen levels: the tree is at that floor. So tai40b confirms that the rows work in
the solver at n = 40 and says little about a tree that is far from a path, which is tai80b's.

tai50b is not a path, and its tree is out of reach here (6,629 to 8,216 nodes and over 100 core
hours in the AWS runs, `docs/strong_branching_findings.md`, `docs/estimates_plan.md`), so only its
first level was run: the same recipe below the two 6,000-step roots, three arms
(`coarsecuts/impl/results/levels_tai50b.txt`):

| depth one, 50 children | no rows | count rows | count and swap rows | count rows, wide search |
|---|---:|---:|---:|---:|
| `cut.hyper` | unset | `300:6` | `300:6` | `10000:6:5000` |
| root bound | 455,451,615 | 456,513,610 | 456,513,610 | 457,271,859 |
| children that branch | 24 | 16 | 13 | **8** |
| gap they leave, summed | 27.9M | 12.2M | 10.6M | **4.6M** |
| largest gap left | 2.47M | 1.66M | 1.47M | 1.07M |
| DNN iterations | 19,035 | 16,288 | 15,518 | 13,390 |
| DNN CPU s | 9,296 | 7,937 | 7,513 | 6,954 |

The last column was added on Dec 21 (the wide search, below). Its eight branching children
(31:0, 7, 15, 17, 32, 40, 42, 43) are among the sixteen of `300:6`: a third of the plain tree's
width at this level, a sixth of the gap left, at three quarters of the CPU.

The three sets of branching children are nested. Count rows remove a third of them and more than
half of the gap they leave; swap rows remove three more (59 rows in 24 phases, 56 priced). This is
one level, not a tree: what it shows is that on an instance where half the children branch, the
rows still work on most of them, and that the gain per level is a factor below two, as on tai40b.
The first 17 and 22 children at depth two (count rows, both kinds) all end but one, 36 of them at
their first solve.

Depth two of the count-row arm, run again from its depth-one state for 6.5 hours (Dec 21, not
finished: 467 of 784 nodes, 9 of its 16 parents whole): of 441 children of those nine parents, 25
branch (5.7%, against 32% at depth one), all under three parents (31:17 11, 31:42 8, 31:43 4,
31:32 2); five parents end at this level. The 25 leave a gap of 13.2M summed, 0.53M each on
average (0.76M at depth one). The arm without rows was killed for memory at 130 of its 1,176
nodes: its first two parents, which the count-row arm never branched, cost 98 nodes and 2,305 s
to end. If the other seven parents are like these nine, about 25 x 16 / 9 = 44 nodes branch at
depth two, against 16 at depth one: the count-row tree widens by a factor near 3 a level here,
not by the 16 that depth one's fraction would give. The comparison with the other arm at this
depth was not obtained (`coarsecuts/impl/results/levels_tai50b.txt`).

Depth two under the wide search, whole (Dec 21, `10000:6:5000`, 7.6 hours beside two other jobs):
the 8 parents have 392 children and **6 branch** (1.5%), against 8 at depth one, so this tree
narrows where the `300:6` tree widened by 3 (the recorded baseline has 12 here: next paragraph). 385 end at their first solve and one in a cut phase;
five parents end at this level, among them 31:43, 31:42 and 31:17, which gave 23 of the `300:6`
arm's 25 branching children. The six are facilities 31 and 33 on two of the sites 0, 7 and 32, in
every order (the same three sites for both). They leave
2.87M of gap summed (4.58M at depth one), 0.65M at most. DNN CPU: 15,679 s for the level, 40 s a
node, against 49 s a node in the `300:6` arm's unfinished level.

Depth three, whole, and the comparison that matters: the recorded baseline tree
(`tai50b-261211-base`, `tai50b.par`, the same 6,000-step root 455,451,615; 6,633 nodes, 109 CPU h),
whose children run phases of up to 2,400 steps where the arms here stop at 400. The local arm
without rows (24 branching children at depth one) is therefore not the production tree, which has 10.

| by depth, nodes / branching | 1 | 2 | 3 | nodes to depth 3 | node CPU s, depths 1 to 3 |
|---|---:|---:|---:|---:|---:|
| baseline on record | 50 / 10 | 490 / 12 | 576 / 6 | 1,116 | 124,436 |
| wide search, here | 50 / 8 | 392 / 6 | 288 / 6 | 730 | 28,156 |

Both trees arrive at the same six nodes at depth three: facilities 31, 33 and 32 on sites 0, 7 and
32 in every order. The gap those six leave is 4.21M in the baseline and **1.74M** with the rows
(0.49M at most), at about 250 CPU s a node against 1,300. So through depth three the rows give a
third fewer nodes and a quarter of the CPU, and the baseline's other 5,517 nodes all lie under
these six, where the comparison is still to come (the baseline has 17, 14, 11, 10 branching nodes
at depths 4 to 7). With reduced-cost
screening of children the recorded tree is 924 nodes and 47.5 CPU h (`tai50b-rc-rc`); no arm here
has those keys.

Depth four (Dec 21) is where the short phases of the arm here show. The same 282 nodes in both
trees:

| depth 4 | branching | children generated | gap the branching nodes leave | node CPU s |
|---|---:|---:|---:|---:|
| baseline on record (phases to 2,400 steps) | 17 | 782 | 2.55M (0.41M at most) | 68,832 |
| wide search, here (phases to 400 steps) | 25 | 1,150 | 5.67M (0.53M at most) | 16,345 |

So the rows with 400-step phases are a quarter of the cost a node and leave half again as many
nodes for depth five: through depth four 1,012 nodes and 44,501 CPU s against 1,398 and 193,268,
and 1,150 against 782 to come. Which tree ends cheaper is not known from this; the arm that
would say what the rows are worth at depth is the baseline's own recipe with `cut.hyper` added
(as on tai60b below), not this one. Level five (1,150 nodes) was stopped on Dec 21 after 23 nodes: it
would not have finished in the 12 hours it was given, and the machine's memory was needed.

Not run: a tree at n >= 50 past its first level (about 80 s a node here; a job for the
coordinator); a recipe with the reduced-cost keys on a real instance. (The four small-recipe trees
of the table above, tai30b and tai35b with and without swap rows, were run again on this branch's
build: the same nodes and DNN iterations to the digit.) A line of the node trace does not
say whether swap rows priced its bound: an exact mark has to follow the bound a child inherits,
so it belongs in the node's state, not only in the trace; until then the run's settings record
(`cut.swap`) is the mark.

## Review of the solver change (Dec 21)

An independent read of `latest/` against the branch point (830 lines), with its own builds of
both and runs up to nug18:

- **Validity: no bug found.** The count-row algebra, k after a child fixes a member (a wrong k or
  sign would cost strength, never validity: every integer k gives a valid row), the index maps,
  and the swap rows (never reused from a parent: the pool holds only (r, a, s, b), and the
  coefficients are rebuilt from the node's own assignment) were read and derived. With the pool
  check on and both kinds set (`300:6` or `300:8`, `cut.swap` 50 or 500, up to 29,498 swap rows
  in a run) tai12a, tai12b, tai15b, nug15, nug16a, nug17 and nug18 prove their optimum; a tai12a
  run stopped and resumed gives the straight run's 517 DNN trace lines.
- **Unset, the solver is the earlier one** (DNN traces of tai15b, nug16a, nug17, nug18 and a
  nug18 depth-two state file identical), with one exception, now fixed: the three new keys moved
  the settings hash, so earlier state files were refused. They are left out of the hashed text
  when off (`params.C`, the `dnn.packet_geo` precedent); the earlier build's nug18 state resumes
  with the hash unchanged.
- **Fixed with it:** a first solve that prices inherited swap rows had no mark in the DNN trace
  (only phases had `swap A/N`); it now prints `kept_swap N`. RUNNING.md says what `cut.hyper`
  unset means for a pool that holds count rows (they are still priced and handed on, as
  triangles are; `cut.swap = 0` drops the swap rows), and names two untried limits of `cut.swap`
  (non-integer data; the reduced-cost keys discard a completion below a swap-priced bound).
- **Left for a decision, none of it a defect:** a swap cut is a `CPCut` with `s = -1` (seven
  branches on the sign; a kind tag or its own container is cleaner); about 450 lines of swap code
  in `dnncut.C` that could be a file of their own; the triangle encoded twice (`tri_cut` and the
  `rviolation` switch); the separator's constants (40 starts, 0.02/0.98, -2e-4) unnamed; one
  thing called `cut.hyper`, `hyp_*`, `kept4` and "rows of four or more members"; `hpass` no
  longer the exact Hildreth step its comment describes when both kinds are present (convergence
  only, now said in the code); no cap on the memory of swap rows (about 50 KB a row at n = 80).
- **Test added:** `make rows` (`tests/rows_test.py`, nug18, two minutes): the hash cases, both
  kinds set with the pool check on, and a depth-two state resumed with the rows set and unset.

## Order of work

1. Count rows in the solver (separator, one general row in the pool, inheritance). Test: the
   tai80b root with the rows on, against the same root without.
2. Swap rows as a second row kind in `CutProjector` (multipliers from the projection, no search).
3. Shaving with a mask the node keeps (`membership/`): cheap once the gap is near 0.5%, where a
   facility has 1.65 clusters within the gap instead of 4.6.
4. Later, if the end game needs it: the separable bound for nodes whose membership is decided, and
   facial reduction on a mask (dimension 1,034 against 6,242 at full membership).

## Lead tools

- `lead/ydiag.py INSTANCE.dat SOLUTION.sln STATE.dnn`: membership shares, cost by cluster pair and
  by flow size of a saved iterate against the reference permutation (numpy only).
- `lead/stable.cpp`: the search above. `lead/perm_check.py PERMS`: rescoring, improving exchanges
  and the 2-exchange descent of its witnesses.

`latest/` on this branch carries both row kinds: the count rows (`coarsecuts/hyper.patch`) and,
on top of them, the swap rows (`swapcuts/swaprows.patch`). Both are off unless set.
