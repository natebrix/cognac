# tai80b: five ideas tested in one day (Dec 20, 2026)

Question: after the depth-two survey (5,457 nodes, 37% branch again, about 143,000 nodes at depth
three), what would change tai80b by orders of magnitude, and can it be built cleanly?

Five studies ran side by side on small instances (tai25b to tai40b) and on tai80b's data. Each
folder has its own README with the tables, the commands and what is certified.

| Folder | Idea | Verdict |
|---|---|---|
| `coarsecuts/` | Exact cluster-level inequalities; rows on more than three facilities | **Lead, in the solver.** Count rows on the existing regions close 66% of tai35b's root gap, 58% of tai40b's and 31% of tai50b's, certified, and halve the tai35b tree level by level. The share falls with n: about a tenth of tai80b's gap if the trend holds |
| `landscape/` | What any exact method has to refute on tai80b (no bound involved) | **Explains the tree.** About 1e9 memberships inside the 2.0% gap, about 2,500 inside 0.5% |
| `swapcuts/` | Cuts that say "no exchange improves the optimum" | Useful off the optimal path (6 of 6 nodes fathomed); limited on tai80b by real local optima |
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

tai60b took 331,149 nodes and 3,597 core hours with 700 memberships inside its gap. At tai60b's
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

Not known: tai80b itself (one root, about two hours on a fast machine, is the next test), a tree
at n >= 40, tuning of K and S (larger S may matter more as the regions grow).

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

`latest/` carries the count rows (`coarsecuts/hyper.patch`, above). The swap rows are still a
patch against the solver before the count rows (`swapcuts/swaprows.patch`, in progress).
