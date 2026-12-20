# Interchange optimality cuts ("the optimum cannot be improved by a swap")

Dec 20, 2026. Investigator `swapcuts`. Small Taillard-b instances only (tai25b, tai30b, tai35b);
nothing was solved on tai80b; `twins.py` and `neighbors.py` read its data only.

**Verdict: useful, and worth one tai80b test before anything is built.** Every node that the
standard tree branches at depth one and that does not hold the optimum (6 of 6 on the three
instances, gaps 0.05% to 1.66%) is fathomed by a certified bound once interchange cuts are
priced, four of them inside the tree's own 310 iterations, the other two at 390 and 496. In
these trees that is worth one level of branching: the children of those nodes all fathom
quickly anyway (tai30b: 29 children, 501 and 826 iterations in all), so the saving here is
modest. Whether it is worth a level on tai80b, where a level is a factor of 25 or more, is the
open question. The multipliers were found by a crude search of a few solves per node.

## The cut

`f(pi) = sum_ij D[i,j] F[pi(i),pi(j)]`, D over locations (first matrix), F over facilities.
A global optimum cannot be improved by any relabeling. For the exchange of the contents of
two locations r and s, with a = pi(r), b = pi(s):

    f(pi) - f(pi with r, s exchanged) = 2 sum_{j != r,s} (D[r,j] - D[s,j]) (F[a,pi j] - F[b,pi j]) <= 0.

These are optimality cuts: valid at every global optimum, not at every permutation. A node may
be fathomed when a valid lower bound of "f plus nonnegative multiples of the left sides" over
the node exceeds the cutoff: if some permutation beat the cutoff, a global optimum would, it
satisfies every cut, so the priced objective at it is at most its value, and the leaf holding it
could not have been fathomed. Standard fathoming, RC eliminations and symmetry pruning stay
valid next to it (they hold for every permutation below the cutoff, or map optima to optima).
An incumbent must still be evaluated with the original objective.

Three forms, all linear in the lifted Y:

* **Location swap (r s)**, aggregated: `<(D - D^s) (x) F, Y> <= 0`. Pricing it is the same QAP
  with D replaced by `D + mu (D - D^s)`: the rows of r and s are pushed apart by a factor
  `1 + 2 mu` around their mean. No solver change (`swap_probe` passes replacement matrices).
* **Facility swap (a b)**: F replaced by `F + mu (F - F^t)`.
* **Disaggregated rows**, one per fixed assignment r:a and free cell (s, b):
  `v_sb(Y) = 2 sum_{j,l} (D[r,j] - D[s,j]) (F[a,l] - F[b,l]) Y[sb,jl] <= 0`
  ("if b sits at s, exchanging it with a must not help"). The location swap is `sum_b v_sb`,
  the facility swap is `sum_s v_sb`: this family refines both. A row touches one row of Y
  (m^2 entries, rank one: `Delta_s (x) phi_b`). Pricing needs a general lifted term
  (`DNNParams::L_add`; `ladd.patch` lets the cut phase keep a caller's term).

At the root nothing is violated and nothing can be gained: the relaxation is invariant under
relabeling. Measured: the largest g over all 2 x n(n-1)/2 transpositions at the three roots is
negative (tai25b -0.12M, tai30b -0.02M, tai35b -0.03M; the least satisfied are the near-twin
pairs). At the open nodes no transposition of two free indices is violated either, and no
3-cycle through a fixed index (0 of 552 to 1,122 per side at each of the 11 open nodes).
Only exchanges with a **fixed** assignment bite, because branching broke that symmetry.
(At tai25b children that fathom after 20 iterations, 2 of 13,800 free transpositions were
positive: an unconverged Y.)

`brute.py` checks the identities and the validity by enumeration (n = 6, 7, 8).

## What was run

`swap_probe.C` bounds a node exactly as `bnb.C` bounds a child (parent's Y, Z and cut pool,
`dnn_pool_bound`, then `dnn_cut_cp`; settings of `grouped/small.zip`: 60 first iterations,
250 cut-phase iterations, no RC). It reproduces `bnbdrv`'s depth-one values to the digit
(tai25b 18:1: 342484585.5233 and 343615349.0165). Cutoff = best known + 0.05.

A priced solve is one more solve of the same node from the same parent state with the priced
objective, 60 + 250 iterations unless it fathoms first. Multipliers come from the violations at
the unpriced solve's final Y: a Polyak step toward the cutoff, quartered when the certified value
falls (`swap.ascend`, `tree2.py`), at most four solves per node, and when none fathoms the best
multipliers once more with 60 + 750. "Fathomed" always means the solver's certified `lb` of the
priced problem exceeded the original cutoff.

### Depth one: every node the standard tree branches

| node | gap at 310 its | aggregated swap | disaggregated rows | fathomed at (iterations) |
|---|---:|---|---|---|
| tai25b 18:1 | 0.740M (0.21%) | (15 18) g +0.303M; mu 2: fathomed | 26/576 violated; one step: fathomed | 230 / **213** |
| tai30b 22:12 | 0.293M (0.05%) | none violated (max -0.395M) | 43/841; third step (1/16 Polyak): fathomed | **300** |
| tai30b 22:22 | 0.683M (0.11%) | none violated (max -1.164M) | 49/841; +60% of gap at 310 | **390** |
| tai35b 19:8 | 2.936M (1.04%) | (18 19) g +0.138M; mu 21: +65% at 310 | 39/1156; +5% (search failed) | **496** (aggregated) |
| tai35b 19:12 | 4.710M (1.66%) | (18 19) g +0.118M; mu 18.5: +42%, 0.99M short at 810 | 19/1156; one step: fathomed | **300** |
| tai35b 19:33 | 2.326M (0.82%) | (18 19) g +0.222M; mu 16: fathomed | 56/1156; +12% | **200** (aggregated) |

The unpriced tai35b 19:8 is still 1.39M below the cutoff after 60 + 750 iterations. Its children
(34) and their subtrees are what the tree pays instead.

Controls: the node holding the best-known permutation (18:7, 22:6, 19:26 and their on-path
children) got the same treatment and stayed open with every priced bound below the optimum
(asserted in `tree.py`, `tree2.py`, `ascent.py`). `valid.py` and `valid2.py` compare certified
priced bounds with a local search for the priced minimum inside fathomed nodes.

`tree2.py` asserts the same at the 1/16 and 1/4 Polyak steps, which on those nodes only shows
that the bound collapses; `valid2.py` is the sharper control (every violated row at 0.4, the
size that fathoms the siblings: priced bound 77.9M and 1.1M below the optimum, priced value of
the optimum exactly unchanged). `valid2.py` also checks the fathoming solve of tai30b 22:12:
certified 637,584,527, local-search minimum of the priced objective in the node 651,933,562,
cutoff 637,117,113.05, and the lifted term agrees with the direct formula.

### Depth two: there is almost nothing left to fathom

| parent | children run | fathomed by the tree's own bound | open off the optimal path | their iterations in all |
|---|---:|---:|---:|---:|
| tai25b 18:1 | 24 | 23 | 1 | 689 |
| tai25b 18:7 (optimal) | 24 | 23 | 0 | 753 |
| tai30b 22:12 | 29 | 29 | 0 | 501 |
| tai30b 22:22 | 29 | 29 | 0 | 826 |
| tai30b 22:6 (optimal) | 29 | 28 | 0 | 1,324 |
| tai35b 19:12 | 8 of 34 | 8 | 0 | 120 |
| tai35b 19:26 (optimal) | 13 of 34 | 12 | 0 | 542 |

The one open node, tai25b 18:1,15:7, is the optimum with facilities 1 and 7 exchanged between
two fixed locations. Its cut is the exchange of two **fixed** assignments, which is linear in
X (a term in C); priced through the location swap (15 18) at mu 0.38 it fathoms at 210
iterations (`logs/price.txt`, arm C1). The rows of `disagg.py` cover fixed-free pairs only
and see nothing there (0 of 1,058): a complete family needs both.

So the measured effect is: a node the tree branches is fathomed by one priced solve of about
the node's own cost, instead of by its 24 to 34 children. On these instances the children are
cheap (15 to 30 iterations each on average), hence a saving of the order of the children's iterations,
not a change of scale. No depth-two node needed the cuts and failed, so nothing here says
how the gain behaves on nodes whose children also branch, which is tai80b's regime.

## Why it works here

* The open nodes hold a 2-exchange neighbour of the optimum. tai25b 18:1 holds the optimum with
  locations 15 and 18 exchanged (344.78M, 0.12% above; cutoff 344.36M), tai35b 19:12 the
  optimum with 18 and 19 exchanged (0.04% above). A bound can fathom such a node only once its
  gap is below that excess; the row "7 at location 15 while 1 is at 18: exchange" excludes
  the neighbour by logic, and with it everything that re-exchanging would improve.
* tai35b: locations 18 and 19 are 11 apart (largest distance 1061; row difference 1.6% of a
  row sum). With a facility fixed at 19 the relaxation imitates the other order through the
  near-twin. The swap cut has tiny coefficients, hence multipliers of 16 to 21; the bound is
  almost linear in mu up to there.
* Near-twin locations are the rule in tai*b: 58 of tai80b's 80 locations have a partner within
  2% (`twins.py`); location 6, the depth-one row, has 9 (2.2%) and 11 (2.6%).
* **tai80b is much richer in such neighbours** (`neighbors.py`, data only): of the 3,160
  exchanges of the best-known permutation, 1,479 cost less than the 2.0% root gap, 616 less
  than 0.5%, 191 less than 0.05% (smallest: 476 units), and they touch all 80 locations. On
  row 6, 20 of the 79 other children hold one within 2% and 8 within 0.5%: no bound with the
  present gap can close those children at depth one, whatever the budget. (tai35b row 19: one
  child within 2%; tai30b row 22: 15; tai25b row 18: 2.)
* The exact, relaxation-free version (a child s:b of node r:a is dominated when the minimal
  scalar product of the two difference vectors is positive) fires rarely: 2,050 of 499,280
  (node, cell) pairs on tai80b row 6. The cuts matter because the relaxation only has to rule
  out the completions below the cutoff.

## Caveats

* Few nodes: these instances branch 2 to 4 children at depth one. The fractions are counts of
  single digits, and each of those nodes was one branching level from closing. tai80b's
  depth-one children have the same relative gaps (1.2% to 1.7%) but 37% of their children
  branch again; nothing here was that hard.
* Multiplier search. The reported solve has the tree's budget, but finding its multipliers took
  1 to 4 earlier solves, and the search is fragile: a full Polyak step overshoots by 4 to 16
  times on some nodes and is right on others; pricing only violated rows fails where the
  uniform twin multiplier works (19:8, 19:33), and the reverse (19:12). Violations from the
  first 60 iterations alone gave +54% and +21% of the gap, one fathom and two collapses
  (`price.py`, arm C1). The facility-side swap needs much smaller steps than the location side.
* g is measured at an unconverged Y (its primal value is 1.5M to 5M above the certified bound),
  so small violations are noise; pruning never uses g.
* A priced bound is not a bound on the node's own minimum. Anything downstream that assumes so
  (RC searches accepting leaves, child bounds from the certificate, the estimator's bound
  samples) must be kept on the unpriced objective or told.
* Off the optimal path only. Along it nothing changes, so depth of the tree is unchanged; what
  changes is how many siblings survive at each level.

## Implementing it cleanly

Rows, not perturbed data: a second row kind in `CutProjector` (`dnncut.C`), `<G, Y> <= 0` with
`G = Delta_s (x) phi_b` on the lifted row (s, b) and its mirror. Projection and `cert_term` cost
O(m^2) per active row, h = 0, the multiplier is the Dykstra correction as for triangles, so no
step-size rule. Separation on the phase's own Y is one O(m^4) pass per fixed assignment (39M
products at m = 79) at the existing `cut.cp` cadence. A row is named by (r:a | s:b) in original
indices and is valid at every descendant of r:a, so it travels in the pool with its multiplier;
a child that fixes s to another facility drops it, one that fixes s:b turns it into a linear
term in X. The aggregated twin swap is the special case with equal multipliers over b and can be
tried first with no solver change at all (replacement D through `reduceQAP`).

## What to test first on tai80b

1. No solve: `state_cuts.py tai80b STATE.dnn 6:a --rows` on the saved depth-one child states
   (and depth two: `6:a,i:b`). It prints the violated swaps and rows. Reproduces the driver on
   `bnbdrv`'s own tai25b state. Expect the twins (6 9), (6 11) among the location swaps.
2. One priced solve each for five hard children of row 6 (10M to 14M short after 1,000 steps):
   `swap_probe_l` with the row-6 twin swap at a Polyak multiplier and with the violated rows at
   1/4 and 1/16 Polyak, 1,000 cut-phase steps, against the existing unpriced bounds. About 0.6
   CPU hours and 8+ GB each. A gain of half the gap, as on tai35b's 1.0% to 1.7% nodes, would
   justify the row kind. The decisive reading is whether a child that branches again at depth
   two closes, or comes within reach, at depth one.

## Files

* `swap_probe.C`, `swap.mk`, `ladd.patch`: the native driver (build in a copy of `latest`).
* `swap.py` (driver wrapper, violations, pricing, ascent), `qaplib.py`.
* `brute.py`: enumeration checks. `valid.py`, `valid2.py`: checks on real nodes.
* `violate.py`: every depth-one child, aggregated families. `price.py`: first pass (half Polyak,
  cheap separation). `tree.py`, `ascent.py`, `long.py`: aggregated swaps. `disagg.py`,
  `tree2.py`: disaggregated rows. `summary.py`, `summary2.py`: tables.
* `twins.py`: near-twins and the exact dominance count (data only, includes tai80b).
* `neighbors.py`: 2-exchange neighbours of the best-known permutation (data only).
* `state_cuts.py`: violations on a saved state, no solve.
* `results/`: JSON lines of every node studied; `logs/`: the runs' printed lines.
