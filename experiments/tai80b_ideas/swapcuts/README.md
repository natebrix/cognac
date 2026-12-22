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

## Implementation: interchange rows in `CutProjector` (`cut.swap`)

Dec 20, follow-up. [swaprows.patch](swaprows.patch) is the diff against `latest/` at 230d7955,
that is, on top of `cut.hyper` (four files, 515 lines added, 6 changed: `dnncut.C` +470/-6,
`dnncut.h` +30, `bnb.C` +13, `settings.C` +2); `git apply` it from the repository root, then
`python3 tests/settings_doc.py --update` (two new keys in RUNNING.md's table). It was built and
run only in private copies; nothing under `latest/` was touched. The tests below ran on the same
change against `latest/` at 00af3917, before `cut.hyper` (that diff is this file as committed
in 230d7955); "Rebased" under the tests says what was run again. **With the rows separated and
priced by the projector alone, no multiplier search, four of the six depth-one nodes of the
table above fathom inside the tree's own 310 iterations (none does unpriced): tai25b's at 160
and tai35b's three at 93, 148 and 200, each on one to three rows; tai30b's two are unchanged.
The full tai35b tree halves: 5,573 nodes and 10,950 CPU s without rows, 2,614 and 4,869 with
them, both proving 283315445. tai25b loses its one off-path subtree (262 nodes to 215); tai30b
has 27% fewer nodes at level CPU.**

### What was built

* **Keys.** `cut.swap = K` (0, the default: off): at every separation of the cut phase (before
  the solve and every `cut.cp` k iterations) the K most violated rows not yet in the pool are added
  with a zero multiplier. `cut.swap_eff = E` (0.01): only rows violated by more than E times the
  norm of the row's matrix (test c says why). Both are per-block `[dnn]` keys.
* **Row** (`SwapNode::fill`). For an assignment r:a of the node and a free cell (s, b), with p
  the node's assignment plus s:b,

      d = c + sum_{j free, j != s} w(j, p_j),
      w(j, l) = (A_rj - A_sj)(B_bl - B_al) + (A_jr - A_js)(B_lb - B_la),
      c = (A_rr - A_ss)(B_bb - B_aa) + (A_rs - A_sr)(B_ba - B_ab) + C_rb + C_sa - C_ra - C_sb
          + sum_{j assigned, j != r, s} w(j, p_j),

  the cost of the exchange minus the cost, for any A, B (asymmetric, diagonals, a linear term).
  The projector's cuts are `<G, Y> <= h`, so the row is stored negated: a dense vector g of
  m^2 + 1 coefficients on lifted row q = (s, b), g_(jl) = -w(j, l), the constant on the diagonal
  entry (g_q = -c), h = 0, and G = (e_q g' + g e_q') / 2 off the diagonal.
* **Two assignments of the node** (r:a, s:b): the same function with x_sb = 1, linear in x. It is
  the same row kind on lifted row 0 (the first row and column of Y), with h = c. So h is not
  zero for this kind; the certificate's `hsum` takes it with the triangles' rounding.
* **Second row kind.** A row is a `CPCut` with `s = -1` and its multiplier in the same `nu` as the
  triangles', so the change of beta, inherited multipliers, the lazy certificate's snapshots, the
  extrapolation and the stop rules needed no second copy. Per lifted row that holds a row
  ("tracked") the projector keeps `tS` = sum nu g and `tY` = the current y on that row.
* **P-step.** Y = P(X - sum nu G) over both kinds: the triangles' P-step runs as before, then
  `swap_pstep` recomputes the entries of the tracked rows and their mirror columns with the rows'
  correction and moves Y and the regions' block sums by the difference. Every hook is behind
  `if (!swaps.empty())`. Cost: 2 (m^2 + 1) entries per tracked row.
* **Half-space step.** The same update as `hpass` (nu <- max(0, nu + v / ||G||^2)), the value read
  from the tracked row. It is exact among the rows (shared entries included). Against the
  triangles it is a Jacobi step within one pass: a row's step does not move the regions' moments
  and a triangle's does not move `tY`; the next P-step recomputes both from nu.
* **Separation** (`separate_swaps`): every row of every assignment and every pair of assignments on
  the Y-step's output, O(m^4) per assignment, ranked by violation / ||G||.
* **Certificate** (`dense_term`): sum mu g per tracked row in long double, one rounding and one
  addition per entry of L, magnitudes into `abs_add`, h mu into `hsum` rounded up.
* **Pool.** A row travels as a `DNNPoolCut` of type 9 with `mem = {r, a, s, b}` in original
  indices and its multiplier. A child rebuilds it from its own assignment (`remap_swaps`): the
  newly assigned index moves from the quadratic part into the constant by itself; a child that
  assigns s:b gets the linear kind at the same multiplier; one that has s or b elsewhere drops it.
  The pooled first solve assembles the rows into `L_add` (`assemble_swaps`). An unpatched solver
  drops type 9 (its `remap_pool` keeps types 0 to 3).
* **Guard.** `QAP_DNN_POOL_CHECK = K` compares every inherited and exported row with the
  exchange's cost difference by two evaluations of f on K random completions
  (`check_swap_row`). The existing check of the pool's term (not positive at a random permutation)
  runs on the triangles only: it is false for an optimality cut by design.

### Who reads a priced bound (design point 7)

With g = f + sum mu (<G, Y(p)> - h) and g(p*) <= f(p*) at every global optimum p* of the node, a
certified lower bound of g over any subset of the node bounds f(p*) for the optima in that subset
and nothing else. Checked against the code:

| consumer | where | reading with rows | status |
|---|---|---|---|
| fathom by the pooled first solve, by the phase | `bnb.C` after `dnn_pool_bound` / `dnn_cut_cp` | bound of g over the node | safe |
| `node.bound`: handed to the children, fathom at pop, `list_clean_up`, a block's `gap`, `dnn.maxgap`, `dnn.retry`'s test | `bnb.C` | bound of g over a superset; the fathoms are safe, the rest is policy | safe |
| strong branching's child solves, `sb.reuse` | `dnn_strong_branch` | the child's own rows | changed: passes the child's assignment, so the pool's rows are kept as at the child itself |
| RC probes during the phase (`cp_certificate`, `RCBound::direct`, `rc_accept`) | `dnn.C`, `bnb.C` | prunes by pair costs of the priced certificate, evaluates leaves and witnesses with the original QAP | safe for fathoming and incumbents. "Solved" is the minimum over the leaves not pruned, not the node's minimum. `rc_accept` refuses a permutation whose value is below the priced bound: never a global optimum, possibly an improving suboptimal one |
| RC at the phase's exit (`NodeRC::apply`), child screening and retries (`NodeRC::screen`) | `bnb.C` | the same | safe in the same sense |
| frozen RC proof of the pooled first solve (`FrozenRC`) | `dnn_pool_bound`, `dnn.C` | its assembly error covered triangles only | changed: the error bound now adds gamma_(k+2) sum mu sum abs(g) for the rows, k counting them |
| the pool term's check (`check_term`) | `dnncut.C` | false for rows by design | changed: triangles only; rows have `check_swap_row` |
| geo packets (`geo_screen`) | `geo.C` | passes no assignment: the pool's rows are dropped | safe (rows unused there) |
| child bounds from the certificate (`child_lb`) | `dnn.C`; `dnntest` only, refused in a CP solve | not reached from `bnb.C` | not applicable |
| marginals for branching, strong branching's shortlist, `est.xbar` | `bnb.C` | heuristics | safe |
| incumbents | `s->update` | only permutations evaluated by `QAPobjective` | safe |
| root bound, relative gaps | | the root has no assignment, so no rows | safe |
| the estimator's dives | | the same fathoms: it estimates the priced tree | safe |
| state files, shipped pools | `dnn_pool_encode` / `decode` | type 9 entries; decode accepts them without a region | safe |
| **anything that reports a bound as a node's minimum**: the node trace's dnn and cut columns, `QAP_DNN_TRACE`, the RC trace's base and bound, the coordinator's exports, the bound-value analyses, `tests/rcbound_integration.py`'s check (bound <= the node's minimum) | | above the node's minimum at 17% of the traced nodes in the enumeration test | **not valid, not changed**: a run with `cut.swap` on must be read with this in mind, and that test would fail by design |

The RC rows rest on reading `bnb.C` and `rcbound.h` (pruning by the certificate, leaves by the
original QAP) and on the enumeration test below with the RC keys on; no RC recipe was run on a
real instance. Symmetry pruning maps optima to optima and stays valid next to the rows.

### Tests

**a. Off = identical.** `off_identical.sh`: the allkeys recipes of
`experiments/bound_lab/integration` (regions or a grid, the pool, handover, extrapolation, the
penalty rules; incumbent = optimum + 1 or 2) on tai12b, tai15b, nug15 and nug16b, unpatched
`latest/bnbdrv` against the patched solver at the default `cut.swap = 0`: the logs, node traces
(53, 74, 52, 53 lines) and DNN traces (36, 59, 25, 21 lines, 8 to 12 phases and 18 to 44 pooled
solves each) are identical once CPU times, the process id and the registry's two new lines are
removed. (There is no recipe for nug17 or nug18; nug15 and nug16b are what allkeys has.) The
full tai25b tree at small.zip's settings likewise: 278 node lines and 256 DNN lines identical
(run with the 0.001 build, which differs from the final one in that default only).
`tests/rcbound_integration.py` passes with the patched solver (188 solves).

**b. Validity by enumeration.** `valid_enum.py`: n = 7 and 8, six families (grid, ties,
asymmetric B, linear term, clustered tai-b-like, nonzero diagonals with asymmetric B and a linear
term), 30 instances per family and size, each solved from incumbent = optimum + 1 and from no
incumbent, alternating `cut.side`, the DNN bound and a 40-iteration phase at every node,
`cut.swap = 50`, `QAP_DNN_POOL_CHECK = 20`. **720 runs, 0 failures**: every run ends on the
optimum; none of the 4,297 traced nodes that hold a global optimum is bounded above it; every
branched node keeps the child of each optimum within its cutoff. The rows were at work: 9,453
phases, 81,440 rows, 51,033 with a multiplier at the end, and 5,723 of 34,093 nodes with a
traced bound above the node's own minimum, which no valid inequality can give. With the RC keys
on (`--rc`: exit, child, probe and frozen searches; 12 per family and size): 288 runs, 0
failures, 1,634 searches traced, 1,112 of them at nodes whose phase ended with a priced row.
Those are the final build (threshold 0.01). The same two runs passed at 0.001 (105,655 rows) and
in the first form (rows above 1e-5, 129,174 rows; frozen RC gated off then). `logs/rows/b_*`.

**Rebased** (the patch as it is here, on `cut.hyper`; the merge is line for line the earlier
change plus one guard where the phase counts its rows of four or more members). a: identical to
the current `latest/bnbdrv` on the same four recipes. b: 720 runs, 0 failures, with the same
totals to the unit; with the RC keys 288 runs, 0 failures; and with `--hyper 20:6` (both kinds
in the same phases: 27,048 interchange rows and 21,663 rows of four or more members over 3,434
phases) 288 runs, 0 failures. c: seven of the nodes below (18:1, 18:7, 22:22, 22:17, 19:8,
19:12, 19:33) agree to the last digit. d: tai25b's tree with rows has the same node and DNN
traces. tai30b's and tai35b's trees were not run again. `logs/rows/rebased_*`.

**c. The table's nodes, priced by the projector.** `rows_probe` at the tree's budget: a
60-iteration first solve, then the phase. Iterations are the phase's; shortfalls to the cutoff
in units; K = 50. `logs/rows/c_*`.

| node | unpriced | `cut.swap_eff` 0.01 (default) | 0.001 | 1e-5 (first form) |
|---|---|---|---|---|
| tai25b 18:1 | open at 250 (740,297 short) and at 750 (164,435) | **fathomed at 100**, 3 rows | fathomed at 100, 4 rows | fathomed at 150, 18 rows |
| tai30b 22:12 | open at 250 (292,618), fathomed at 260 | no row: as unpriced | fathomed at 250, 5 rows | open at 250 (291,306), fathomed at 260, 38 rows |
| tai30b 22:22 | open at 250 (683,467), fathomed at 340 | open at 250 (664,061), fathomed at 330, 5 rows | open at 250 (833,921), fathomed at 340, 16 rows | open at 250 (765,713), fathomed at 340, 56 rows |
| tai35b 19:8 | open at 250 (2,935,915) and at 750 (1,390,404) | **fathomed at 88**, 1 row | fathomed at 88, 1 row | fathomed at 88, 8 rows |
| tai35b 19:12 | open at 250 (4,709,683) and at 750 (2,653,822) | **fathomed at 140**, 1 row | fathomed at 140, 1 row | fathomed at 140, 9 rows |
| tai35b 19:33 | open at 250 (2,326,457) and at 750 (856,784) | **fathomed at 33**, 1 row | fathomed at 33, 1 row | fathomed at 33, 24 rows |
| on path: tai25b 18:7 | 343,236,084.57 at 250 | the same value, no row | the same value, no row | the same value (1 row, never priced) |
| on path: tai30b 22:6 | 635,672,188 at 250 | the same value, no row | 635,676,164, 3 rows | 635,659,939, 24 rows (optimum 637,117,113) |
| on path: tai35b 19:26 | 278,173,991.59 at 250 | the same value, no row | the same value, no row | the same value, no row |
| tai30b 22:17 (a near miss the tree also meets) | fathomed at 140 | fathomed at 160, 3 rows | open at 250 (18,876 short), 32 rows | open at 250 (955 short), 82 rows |

K = 10, 50 and 200 give the same iteration counts in the first form. On tai35b one row does all of
it: its violation is 0.22 to 0.35 of ||G|| (the near-twin exchange at a cell with x_sb near 1)
and the next is below 0.0006. tai30b has no such row (the largest are 0.004 to 0.03) and many
weak ones, and there the rows cost as often as they pay: 22:17 fathoms at 140 without rows, at
160 with the 3 rows above 0.01, and not within 250 with the 32 above 0.001 (its bound stalls for
150 iterations after the separation at 100). Hence `cut.swap_eff`, and its default: 0.01 keeps
every large gain and nearly all of the harm out. It gives up 22:12's gain at 0.001.

**d. Full trees** (small.zip's settings, incumbent = optimum + 1, `cut.swap = 50`,
`QAP_DNN_POOL_CHECK = 20`; iterations = first solves + phases; CPU seconds on a shared machine,
so read nodes and iterations first). `tree_summary.py`; every run proves the optimum.

| run | proved | nodes | branched | DNN iterations | rows priced / rows, summed over phases | CPU s |
|---|---|---|---|---|---|---|
| tai25b off | 344355646 | 262 | 24 | 5,306 + 6,220 = 11,526 | | 78 |
| tai25b on (0.01, default) | 344355646 | 215 | 22 | 4,455 + 5,600 = 10,055 | 2 / 3 | 64 |
| tai25b on, 0.001 | 344355646 | 215 | 22 | 10,055 | 2 / 4 | 63 |
| tai25b on, 1e-5 | 344355646 | 208 | 22 | 10,136 | 365 / 463 | 64 |
| tai30b off | 637117113 | 849 | 110 | 23,685 + 31,570 = 55,255 | | 505 |
| tai30b on (0.01, default) | 637117113 | 622 | 54 | 17,099 + 16,510 = 33,609 | 314 / 423 | 489 |
| tai30b on, 0.001 | 637117113 | 607 | 51 | 33,855 | 1,101 / 1,194 | 568 |
| tai30b on, 1e-5 | 637117113 | 586 | 50 | 33,090 | 7,463 / 10,714 | 538 |
| tai35b off | 283315445 | 5,573 | 204 | 161,969 + 89,012 = 250,981 | | 10,950 |
| tai35b on (0.01, default) | 283315445 | 2,614 | 102 | 77,281 + 44,074 = 121,355 | 1,066 / 1,125 | 4,869 |

Per subtree (`subtrees.py`, `logs/rows/d_subtrees.txt`; the search is depth-first from the same
incumbent, so subtrees compare one to one):

* **tai35b: the tree halves** (nodes x 0.47, iterations x 0.48, CPU x 0.44), by two effects.
  (1) The table's three depth-one siblings 19:33, 19:12 and 19:8 branch without rows and hold
  132, 1,705 and 289 nodes, 4,335 CPU s, 40% of the tree. With rows each is one node, fathomed
  by one row after 32, 140 and 88 phase iterations (35 CPU s together). The three are the
  optimal subtree over again with the twin locations 18 and 19 exchanged: below 19:26 the tree
  branches on 18:33, 18:12 and 18:8, and each of 19:33, 19:12 and 19:8 branches on 18:26 alone
  (2,024 of their 2,126 nodes). 19:12,18:26 branches on the same six depth-three children as
  the optimal 19:26,18:12 (31:5, 28:5, 27:5, 26:5, 24:5, 23:5), with 94, 125, 33, 679, 33 and
  679 nodes against 125, 125, 33, 1,196, 95 and 998. Without rows the solver proves the hard
  part of the tree once per labelling of the twins. (2) Inside the subtree both arms share
  (19:26, the optimal assignment), 3,419 nodes become 2,583 (-24%, CPU -27%), most of it below
  19:26,18:12 (2,632 to 1,859).
* **tai30b: fewer nodes and iterations (-27%, -39%), CPU level.** Of the 472 nodes in both
  trees, 15 branch without rows and fathom with them, 5 the reverse. The 5 are what the CPU
  goes to: 22:6,7:13 at depth two fathoms by 5,051 units without rows and misses by 12,529
  with them; a depth-four node fathomed by its first solve without rows is 409,000 lower on
  the pool its parent's priced phase leaves. Depths 3 and 5 then hold 56 and 78 nodes against
  28 and 26, and the savings are below depth 8 (577 nodes to 300), where nodes are cheap. At
  0.001 and 1e-5, 22:17 or 22:12 also branch at depth one.
* **tai25b:** 18:1's subtree (48 nodes) becomes one node; the optimal subtree is identical,
  206 nodes in both. With rows the tree is the optimal path alone, one branch per depth.

The off arms are the patched binary at `cut.swap = 0` (test a: identical to the unpatched one).
tai25b and tai30b ran on the earlier builds (1e-5 on the first form; 0.001 and 0.01 on the second
with `cut.swap_eff` set; the final build differs from the second in that default only), tai35b
on the final one. tai35b at 0.001 and 1e-5 was not run to the end.

### Not finished, and what I would do differently

* **Not run:** tai35b's tree at thresholds other than the default; any tree with strong
  branching or the RC keys on a real instance (the enumeration test has the RC keys, small.zip
  has neither); tai40b. One run per arm, one machine: the node and iteration counts are exact
  and repeatable, the CPU seconds are not.
* **The gain is the near-twin image, so far.** All of tai35b's and tai25b's depth-one gain is
  one strongly violated row per node, the exchange of two near-twin locations. Where no such
  row exists (tai30b) the rows trade shallow losses for deep gains and the CPU is level. A
  rule that prices a row only when it is that strong, or only the rows of twin pairs, might keep
  tai35b's result and drop tai30b's losses; `cut.swap_eff = 0.01` is a first cut at it, chosen
  on four nodes.
* **Reported bounds.** Nothing marks a priced bound as such in the traces or the ledger (last
  row of the consumer table). A flag in the node trace and DNN trace would be the minimum before
  a production run.
* **The eliminated-assignment path** (`elim` in the P-step with rows) is written and not
  exercised: no caller passes `elim` to a CP solve today.
* **Weak rows.** Rank and threshold are violation / ||G||. The evidence says the gain is in a
  few strongly violated rows and that weak rows slow the phase; a cap on rows per assignment, or
  dropping a row whose multiplier stays at zero, would be the next things to try. Rows are never
  removed from a phase.
* **Half-space pass.** Jacobi between the two kinds (above). I did not measure whether the cross
  terms matter.
* **First solve.** Rows enter through the cut phase only, so a node without a pool pays its
  60-iteration first solve before any row exists, and a node outside `cut.zone` never gets one.
  tai35b's depth-one rows are violated on the warm start already; separating before the first
  solve is the obvious extension.
* **Memory.** 40 bytes per coefficient per tracked row (g, `tS`, `tY`, the certificate's long
  double sum): 0.25 MB per row at m = 79. Nothing at the row counts above.
* **Strong branching and geo packets**: strong branching keeps the rows (untested: small.zip has
  no strong branching); geo packets drop them.

### What this says for tai80b

The gain is where a node is the near-twin image of a better one, and there it is the whole
subtree. tai80b's root branches on location 6, whose near twins are 9 and 11 (`twins.py`), so
a child 6:a is the image of the nodes with a on 9 or on 11. In order:

1. No solve: `state_cuts.py tai80b STATE.dnn 6:a --rows` on saved depth-one states. Is any row
   above 0.01 of ||G||? tai35b's three nodes had one at 0.22 to 0.35, tai30b's none above 0.03.
2. One phase per hard child of row 6, `cut.swap = 50` against off at the recipe's
   `cut.cp = 100:1000`, same state and budget. Where no row is violated nothing changes (the
   on-path controls agree to the digit), so the cost of asking is the separation.
3. Before a production run: a tai40b tree with the recipe's RC keys (the RC consumers are safe
   by reading and by the enumeration test only), and the flag on reported bounds.

### Reproducing

    W=/some/work; R=/path/to/repository; E=$R/experiments/tai80b_ideas/swapcuts
    mkdir -p $W && cp -r $R/latest $W/latest                                   # a private copy
    (cd $W && patch -p1 < $E/swaprows.patch) && make -C $W/latest
    make -C $W/latest -f $E/swap.mk rows_probe SRC=$E                          # writes $W/rows_probe
    $E/off_identical.sh $W/off $W/latest/bnbdrv                                # a
    python3 $E/valid_enum.py --solver $W/latest/bnbdrv                         # b (add --rc --count 12 --seed 2)
    printf '19:8 19:8 60 250 50\n' | $W/rows_probe $R/qaplib/tai35b.dat n35/root.state 283315445.05 35.par   # c
    python3 $E/tree_summary.py DIR NAME...                                     # d, from NAME.log, .trace, .dnn

`35.par` is small.zip's settings for tai35b and `n35/root.state` the root state its solve saves
(first study, above); the trees of d are `bnbdrv -p 35.par -u 283315446 qaplib/tai35b.dat` with
`QAP_NODE_TRACE` and `QAP_DNN_TRACE` set, and `cut.swap = 50` added to the `[dnn]` block for the
priced arm.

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
* The implementation: `swaprows.patch` (the diff against `latest/`), `rows_probe.C` (test c's
  driver, built by `swap.mk`), `off_identical.sh` (test a), `valid_enum.py` (test b),
  `tree_summary.py` and `subtrees.py` (test d), `logs/rows/` (the tests' printed lines, the
  trees' summaries and node traces).
