# Branching rules: the experimental record and the history

Read-only survey of `/home/user/cognac` (branch `claude/solver-paper`, identical to `main`, one commit 851e1122,
Dec 4 2026). Written Dec 5 2026. All paths are relative to `/home/user/cognac` unless absolute.
`[m]` = measured, `[e]` = estimated, as the sources mark them; where a source does not mark a number I say
"unmarked". Numbers are quoted as the sources give them.

Two things to know before using any of it:

1. **A large part of the Nov 22 - Dec 1 evidence is not in this repository.** The documents cite
   `experiments/branching_lab/{root,port,grid,ucheap,budget}`, `experiments/sb_lab`, `experiments/sb_early`,
   `experiments/wil50_sb`, `experiments/wil50_night`, `experiments/line_truth` and `experiments/bound_lab/tai60b`
   "on `claude/cool-babbage-ilnogj`", and the whole rule 12 / `sb.exp` / `sb.screen` record "on branch
   `cheap-branch`". Neither branch exists in this checkout (`git branch -a`: `main`, `claude/solver-paper`,
   `origin/main` only), and the history is one squashed commit. Every number sourced there is quoted second-hand
   from `RUNNING.md`, recipe comments or `docs/strong_branching_findings.md` and could not be checked against a log.
2. **Only three comparisons are same-commit, side-by-side whole runs**: tai50b rule 12 vs 9 (Dec 1-2), sko42
   rule 12 vs 9 (Dec 2-3), and the paired-sample tuning rounds (tho40-tune-261119, wil50-tune-261125), which are
   paired subtrees, not whole trees. Everything else is a laptop run, a subtree, a line study, or two whole runs at
   different commits.

---

## 1. The 2000 branching rules (thesis, `docs/sources/nb_thesis.txt`)

Page numbers are the thesis's own (they appear as right-justified lines in the text file).

### 1.1 Setting and notation (section 3.5.3, "Branching Rules for QAP", pp. 97-106)

- Polytomic branching only (p. 97): choose a facility (row) or a location (column) and create one child per
  remaining location (facility). Child `S_ij` is the size n-1 QAP with facility i at location j.
- At a node: lower bound `z` (QPB), incumbent `v`. QPB yields a dual matrix `U` with the property that if
  `z + u_ij > v` the assignment i -> j cannot lead to a solution better than `v` (p. 99). `U` both eliminates
  children and predicts which children are easy.
- **Rule 1** (p. 99, Figure 3.6): the row or column maximising the row/column sum of `U`. With a weighting:
  gap reduction factor `grf = min(1, u_ij / (v - z))`, weight `w(u_ij) = [(1 - W) grf + W] u_ij` (eq. 3.2, p. 100).
  `W = 0.5` is used in all experiments (p. 113: "not very sensitive").
- **Rule 2** (pp. 100-101): minimise the number of children created. `N_i' = { j | z + u_ij < v }` is the set of
  children that cannot be eliminated; ties broken by the row/column sum of the remaining children. Analogue of
  Lawler et al.'s TSP rule, "quite similar to the branching rule used in [67]".
- **The general form `weak(U, f)`** (Figure 3.7, p. 102): `r_i = sum_j f(u_ij)`, `c_j = sum_i f(u_ij)`, branch
  on the arg max row if `max r > max c`, else the arg max column. Rule 1 = `weak(U, w)`. Rule 2 = `weak(F, i)`
  with the identity function and `f_ij = M` if `z + u_ij >= v`, `u_ij` otherwise (eq. 3.3, p. 101).
- **Prospective bounds ("strong branching", pp. 101-104)**: set `x_ij = 1` and compute a bound `z_ij` on `S_ij`;
  the matrix `Z` is used as `U` was. Cost control: (a) compute `z_ij` only when row i or column j is among the
  `NBEST` highest row/column sums of `U` (sets `I_S`, `J_S`; Figure 3.8, p. 103); (b) fewer Frank-Wolfe iterations
  for the prospective bounds ("usually ... between 25 and 50", p. 104).
- **`strong(Z, U, w)`** (Figure 3.9, p. 104): steps 1-2 of `weak(U, w)`; `I`, `J` the `nbest` best rows and
  columns; `zbar_ij = z_ij` if `i in I` or `j in J`, 0 otherwise; then `weak(Zbar, i)`.
- **Rule 3** (p. 104): `strong(Z, U, w)` with `z_ij = QPB(S_ij, FW3)`, FW3 the iteration cap.
- **Rule 4**, the "look-ahead" rule (p. 105, Figure 3.10): each prospective bound has its own dual matrix
  `U^ij`; `z_ij + U^ij_kl` bounds the grandchild. `zhat_ij = (|N| - 1) z_ij + v^ij`, `v^ij` the maximal row sum
  of `U^ij`; Rule 4 = `strong(Zhat, U, w)`.
- **Table 3.1** (p. 106): Rule 1 `weak(U, w)`; Rule 2 `weak(F, i)`; Rule 3 `strong(Z, U, w)`; Rule 4
  `strong(Zhat, U, w)`.
- Symmetry (section 3.6, pp. 106-108): sets `J1`, `J2`, `J3` restrict which locations/lines are branched.
- GLB as the prospective bound "did not improve the performance" (p. 104; section 6.5.1, pp. 185-186: nug20 with
  the third strategy on GLB, "the time used by the third strategy was cut nearly in half, the overall time
  increased by over 30%").

### 1.2 The parametric strategy (section 3.7, "Specifying a Complete Branching Strategy", pp. 108-111)

- Parameters per level: `NFW1` (max FW iterations), `NFW2` (max FW iterations if the node cannot be fathomed),
  `NFW3` (FW iterations for prospective bounds), `NBEST`, `NUPDATE` (FW iterations between dual-matrix updates).
- Rule selection by **depth** and **relative gap** `g(z) = (v - z) / (v - z0)`, `z0` the root bound (eq. 3.4,
  p. 110). "the relative gap is a more accurate predictor of the difficulty of a subproblem than the depth."
- The table is scanned top to bottom. The thesis words the test as: "to find a rule where the relative gap is
  less than or equal to the 'Gap' entry, and the depth of the node is less than or equal to the 'Depth' entry. If
  no such rule is found, the last rule is used by default" (p. 111), and says Strategy B uses Rule 4 "on all
  nodes on levels 0-2 that have a relative gap **less than** 0.5". NOTE: that direction contradicts the thesis's
  own data. In the nug30 run, level 3 has mean relative gap 0.427808 (sd 0.110772, Table 5.14) and strategy I
  (Gap 0.34) was used at 78.94% of its nodes (Table 5.13), which fits "gap at least 0.34", not "at most"; and
  today's params format reads "use this level when the relative gap ... is worse than" (`RUNNING.md`, "Params
  file format"). So the expensive rules go to the large-gap nodes and the sentence on p. 111 is inverted. The
  code agent should confirm against `pick_param`.
- Depth caps exist because "A small change in a relative gap may cause an expensive branching rule to be used
  many more times" (p. 111).
- Examples: Strategy A (Table 3.2, p. 110): `0.0 50 2 150 100 - - 30`. Strategy B (Table 3.3): `0.5 2 4 150 100
  50 10 30` then `0.0 50 2 150 100 - - 30`. Strategy C (depth only) and D (gap and depth), Tables 3.8-3.9, p. 119.

### 1.3 The 2000 measurements behind the rules (section 3.8, pp. 111-120)

| claim | numbers | source |
|---|---|---|
| Rule 4 at the top beats Rule 2 everywhere (scr15) | Strategy A 210,346 nodes, 705.55 s; Strategy B 3,710 nodes, 25.04 s ("a factor of over 56" nodes, "about 28" time) | Table 3.4, p. 114 |
| Rule 4 at all nodes: far fewer nodes, more time | nug18: Rule 2 2067.78 s / 387,434 nodes; Rule 4 10342.30 s / 49,426 nodes (six instances) | Table 3.5, p. 114 |
| Rules 1 and 2 similar; Rule 2 slightly better as n grows | nug18: Rule 1 2096.01 s / 401,373; Rule 2 2067.78 s / 387,434 | Table 3.6, p. 116 |
| Rule 4 slightly better than Rule 3 (top three levels, Rule 2 below) | nug18: Rule 3 11342.11 s / 51,528; Rule 4 10342.30 s / 49,426 | Table 3.7, p. 117 |
| NBEST near n at the top is worthwhile | nug20, all prospective bounds at the first two levels: the top-ranked row/column by U was chosen "over 200 times" but the distribution of chosen ranks is "much flatter than one might expect" | Figure 3.15, pp. 117-118 |
| gap-and-depth beats depth-only (nug24) | Strategy C 31,865,440 nodes, 349,794.00 s; Strategy D 20,287,796 nodes, 274,894.72 s | Table 3.10, p. 120 |

### 1.4 The strategy used for nug30 in 2000

Chapter 4 tunes it with the estimator: strategy 1 (Table 4.4, p. 135) estimated 15,520,941,757 nodes and
3.34525e8 s (Table 4.5); strategy 2 (Table 4.8, p. 137) 13,913,619,194 nodes and 1.91134e8 s (Table 4.9),
"decreased by over 42%" (p. 139; chapter 5, p. 153, calls it "a 50% improvement in the estimated time").

**Table 5.11, "Nug30 branching strategy" (p. 161), the run's:**

| Gap | Depth | Rule | NFW1 | NFW2 | NFW3 | NBEST | NUPDATE |
|---|---|---|---|---|---|---|---|
| 0.34 | 3 | 4 | 150 | 150 | 100 | 30 | 30 |
| 0.24 | 6 | 4 | 150 | 150 | 50 | 30 | 30 |
| 0.12 | 7 | 4 | 150 | 100 | 25 | 5 | 30 |
| 0.06 | 8 | 2 | 150 | 100 | - | - | 30 |
| 0.03 | 10 | 2 | 100 | 75 | - | - | 30 |
| 0.00 | 50 | 2 | 75 | 50 | - | - | 30 |

- Consistent with Table 5.3 (the six basic rules I-VI, p. 153) and Table 5.4's nug30 row `3/0.34 6/0.24 7/0.12
  8/0.06 10/0.03 rest` (p. 154).
- Table 4.8 (strategy 2, the one the estimate recommended) has **0.22** in the second row where Table 5.11 has
  **0.24**; every other entry is the same. The thesis does not comment on the change (see section 5 below).
- Outcome (Table 5.12, p. 162): 11,892,208,412 nodes, 3.46e8 s total; 218,823,577 equivalent CPU s on an
  HP-C3000 (p. 159-160 statistics). Table 5.13 (p. 163): nodes by strategy I-VI 5.07e3 / 2.26e6 / 3.18e7 / 3.17e8
  / 2.89e9 / 8.65e9, time 3.78e5 / 4.59e7 / 1.05e8 / 2.01e7 / 7.57e7 / 9.83e7; "around 43.8% of the time was
  spent using more expensive branching rules that compute prospective bounds" (p. 165). Strategy I was used at
  every node of levels 0-2 and 78.94% of level 3.
- Alternatives the thesis tried and rejected (section 6.5, pp. 185-189): GLB/PB for prospective bounds; GLB as
  the bound near fathoming (nug20: 4132.1 s to 10448.1 s, nodes x30); single-assignment (binary) branching; a
  two-way split of a row's locations balanced by U ("not as effective as a polytomic strategy").

---

## 2. Chronological account of every new rule and mechanism (Oct 27 - Dec 4 2026)

Rule numbering today (`RUNNING.md`, "Params file format"): 1 U-sum, 2 U-fathom, 3 strong, 4 lookahead,
5 learned (2023, removed Dec 3), 6 eccentric, 7 eccentric lookahead, 8 DNN marginals, 9 lookahead between the two
marginal lines, 10 lookahead with the size score, 11 rule 9's lines with the size score, 12 hybrid lookahead
(`BRANCH_HYBRID_LA`). DNN strong branching is `sb.*`, not a rule number.

### Oct 27-28: restricted lookahead, rules 6 and 7 (QPB era)

- **Motivation**: lookahead at depths 3-4 bounded 5 rows + 5 columns by U; could a smaller or differently chosen
  candidate set do as well. A lookahead bug ("score essentially arbitrary lines") was fixed first: "10-12% on
  nug20 and nug21" (`experiments/nug30_solve/SUMMARY.md`, lines 140-142).
- **Measured** (`experiments/restricted_lookahead/README.md`, "Large instances"; whole solves, ub = optimum,
  `default.par` at 2c1e399, one run each; unmarked): geometric mean of time ratios 0.92 for 2 + 2 by U and 0.84
  for 3 eccentric columns + 2 rows; "Columns only is a disaster on esc16a" (stopped after 2,268 s, > 3.5x).
- **Rule 6** (eccentric location): `RUNNING.md`: "nug20 2.1x, nug21 1.7x, tai17a 2.0x, standard suite 1.3x" faster,
  "chr15a 1.4x slower, esc16a more than 2.9x slower", so not the default.
- **Rule 7** (lookahead on the `use_best` most eccentric columns and `use_best`-1 rows by U): "standard suite
  time 0.938, nug24 0.937, large set about 0.84 (esc16a 0.69, chr15a 1.13 slower)" (`RUNNING.md`; `bench/LOG.csv`
  rows of 2026-10-28). **Used now**: `PARAM/default.par` (the bench reference) only; no production recipe.

### Oct 30: region branching (negative)

- **Idea**: fix a facility to a block of the grid rather than one location.
- **Measured** (`experiments/region_branching/README.md`; one nug30 depth-2 node `0:13,6:14`, facility 21, 2x3
  blocks; unmarked): the region bound is "within about 10 of the lowest cell bound, and equal to it where it
  converges"; "region branching would cost about 530 CPU s at this node against 440 s for cell branching".
  **One node.** Never built into the solver.

### Oct 31: DNN marginals ("xbar") and rule 8

- **Motivation** (`experiments/wil50_feasibility/tuning/lines/README.md`): at wil50's depth-3 "clear misses"
  (about 95% of the estimated tree below them), which line leaves the smallest subtree.
- **Line study** (`experiments/wil50_feasibility/tuning/README.md`, "Branching lines at wil50 clear misses"):
  3 parents, 10 lines each, 1,410 child bounds at 300 iterations, cost = `sum 47^(gap/130)` (a model, not solved
  subtrees). The xbar line (largest `sum x_ij^2`) was the best line at all three parents; eccentric 1.96x-4.68x
  the best; lookahead 1.00x-1.58x. Spearman of `sum x^2` with line cost +0.93 / +0.73 / +0.84. nug30 check (one
  node, 11 lines): the marginal row best (cost 111), the marginal column worst (429).
- **Rule 8** (commit 622af94, `BRANCH_DNN_XBAR`), whole solves, laptop, 8 workers, one run each (same file, "Rule
  8 in the solver"): nug30 `nug_deep.par` 4,529 nodes / 4,904 s against rule 8 3,946 / 4,133 s (-16% CPU;
  depth-3 misses 85 to 59). **nug28: rule 8 loses**, DNN nodes 1,674 to 2,928, CPU 1,130 s to 1,546 s (+37%).
- Later (Nov 5, same README): with DNN from depth 1 and the Nov 4 recipe, nug24/25/27 win 1.1x/1.6x/2.0x and
  nug28 "+8% in nodes and reversed in CPU" (547 s against 651 s) - but those arms change the DNN depths and the
  rule together.
- **Used now**: rule 8 is in no production recipe (`docs/review_dec3/search.md`, section 3: PARAM files and one
  finished experiment). The marginal score survives as the shortlist of rules 9/11 and of `sb.shortlist = xbar`.

### Nov 1 and Nov 8: rule 9

- **Motivation**: rule 8's variance (nug30 -16%, nug28 +37%); "use the marginals to shortlist ... and let
  lookahead's child QPB bounds choose".
- **Definition as measured**: lookahead restricted to rule 8's two lines (the marginal row and the marginal
  column), chosen by the children's QPB bounds (commit ae5595f).
- **Nov 1** (`experiments/wil50_feasibility/tuning/README.md`, "Rule 9 A/B"; whole solves, one run each): nug28
  1,190 s (+8% against rules 4/7/6's 1,105 s); nug30 4,450 s (-13% against 5,088 s). "it beats the default rules
  on neither instance decisively."
- **Nov 7** (`tuning/lines/README.md`, "Results (Nov 7)"): 5 deep wil50 parents (levels 4-5), line-cost model:
  rule 9 geometric mean 1.05x the best line (worst 1.25x); QPB lookahead 1.34x; eccentric 2.61x; Fujii et al.'s
  M 1.12x, G 1.15x, D (certificate child bounds) 2.80x; random 2.91x. Verdict then: "**Branching is closed for
  wil50.**"
- **Nov 8, as the production rule on the record recipe** (whole solves, laptop, 8 workers, one run each):
  - nug30: 3,705 nodes, 1,270 s, "0.94x the rule-8 tree", CPU 0.93x (`experiments/nug30_solve/README.md`,
    "Record: 3 min 0 s").
  - tho30: 18,410 to 14,822 nodes, 6,401 s to 4,733 s (0.74x): "19% off the nodes and 26% off the CPU"
    (`experiments/tho30_solve/README.md`, "Rule 9 and the cut phase").
  - kra30b: 3,446 to 1,686 nodes (0.49x), 1,261 s to 651 s (0.52x); kra32: 10,852 to 10,807 nodes (1.00x), 7,406 s
    to 5,603 s (0.76x; "a repeat would settle how much is the machine") (`experiments/kra30_solve/README.md`,
    "Rule 9").
- **Used now**: the base rule of every recipe except sko42 (tai50b, tai60b, tho40c, sko49, wil50, ste36*).

### Nov 7-9: the root and depth-1 lines; line truth (the marginal score is not a ranking)

- **wil50 root** (`tuning/lines/README.md`, "Root summary (Nov 7)"; 6 facilities, 90 cold children, 1,500
  iterations, line-cost model): rule 8's root pick (facility 25) costs 5.3x the best (facility 45, rule 8's
  2nd); highest-flow facility 31.5x. 300 cold iterations give the same order (Nov 8 calibration). Depth 1, one
  node: rule 8's top line 2.4x the best of its own top 4.
- **wil50 root on real depth-2 bounds** (`experiments/wil50_feasibility/sampling/results/root_lines.md`): a
  200-node depth-2 sample per root line: fathomed fraction f21 0.510, f25 0.185, f45 0.565; expected frontier
  14,491 +- 876, 24,206 +- 694, 12,814 +- 866; lines cost 6.42e6 / 6.79e6 / 6.32e6 with overlapping 95%
  intervals. So f25 is clearly worse by frontier size; f45 vs f21 not separated.
- **wil50 depth 1** (`sampling/results/depth1_lines.md`, Nov 9): two nodes, 4 lines each, 490 child first
  solves: "no clear winner at either node" under a 1.5x rule set in advance (row 45 1.98x and 1.83x better on
  lines cost, but 1.85x (95% 1.08-2.62) / 1.17x (1.08-1.40) on expected subtree and loses the fathomed count).
- **Line truth, solved subtrees** (the only studies where each candidate line's subtree was solved to the end):
  - tho30, 3 depth-1 nodes, 8 lines, 696 children (`experiments/tho30_solve/line_truth/README.md`): Spearman of
    the marginal score with truth nodes -0.21 / -0.55 / -0.22; of the children's cold first-solve shortfall
    0.71 / 0.71 / 0.93. Rule 9's line ranked 5, 5, 1 of 8; best / rule 9 nodes 0.68x, 0.81x, 1.00x; CPU 0.90x,
    0.91x, 1.00x.
  - tho40, 3 depth-3 nodes, 8 lines, 888 children (`experiments/tho40_line_truth/README.md`): shortfall vs
    nodes 0.92 / 0.77 / 0.76; marginal score 0.60 / -0.23 / 0.55; rule 9 ranked 3, 4, 2 of 8; best / rule 9
    nodes 0.60x, 0.60x, 0.70x (CPU 0.97x, 1.08x, 0.86x, "not a fair measure in this design"). Caveat in the
    source: two of the three nodes are symmetric images at 1 line.

### Nov 9: `branch.xbar_lines` (rule 9 with k rows and k columns)

- **What**: since 6335dea rule 9 admits the top-k rows and top-k columns by marginal score as lookahead
  candidates; QPB child bounds pick. Motivated by the line-truth studies (rule 9's line 2nd-5th of 8 at five of
  six nodes).
- **Whole solves** (`experiments/xbar_lines_sweep/README.md`; laptop, 8 workers, one run each; unmarked):

  | instance, k | nodes | FW iterations | CPU s |
  |---|---|---|---|
  | tho30, 1 | 14,256 | 1,572,943 | 4,980 |
  | tho30, 2 | 11,912 | 1,768,538 | 4,283 |
  | tho30, 4 | 11,915 | 2,539,257 | 4,223 |
  | tho30, 8 | 11,205 | 3,646,040 | 3,942 |
  | nug30, 1 | 3,716 | 382,572 | 1,283 |
  | nug30, 4 | 4,334 | 905,278 | 1,426 |
  | nug30, 8 | 4,602 | 1,535,190 | 1,518 |

  tho30 k = 8: "21% fewer nodes and 21% less CPU than 1 line" (the k = 1 CPU "a little high": a video call).
  nug30: "worse at every k > 1" (+17% nodes / +11% CPU at 4; +24% / +18% at 8). nug30 at k = 2 was not run.
- **tho40, three depth-3 subtrees, 1 vs 2 lines** (`experiments/xbar_lines_sweep/tho40_ab/README.md`): 723 to
  581 nodes (-20%), 884 to 808 CPU s (-9%); subtrees 0.60x, 1.00x, 0.80x. Source's own caveats: "a small
  sample, and the 0.60x case is one node", "not enough to size the gain", and two of the three are symmetric
  images.
- **tho40, 4 vs 2 lines, paired sample** (`experiments/estimates_nov19/README.md`, "The arms' result (Nov 20)";
  tho40-tune-261119, same commit, side by side, 137 sampled open nodes: 48 at depth 3, 89 at depth 4): xbar4
  CPU 1.04x (5-95% 0.98-1.09), nodes 0.96x: "**xbar4 is neutral**".
- **wil50, 2 vs 1 lines, paired sample** (wil50-tune-261125; `infra/phase1/specs/wil50-tune.spec`,
  `sko49-tune.spec` header, and recomputed here with
  `python3 -I experiments/estimates_nov19/paired.py infra/phase1/runs/wil50-tune-261125-{both,noxl2,nogap,neither}`):
  133 depth-4 nodes solved to the end under each of four arms (2 x 2 with the cut-phase pair). Weighted: both
  1,791.7 CPU h / 219,108 nodes; without `xbar_lines = 2` 1.07x CPU (5-95% 1.02-1.14), nodes 1.07x; without the
  cut-phase pair 1.16x (1.13-1.18), nodes 1.12x; without both 1.25x (1.20-1.32), nodes 1.22x. Raw totals
  (run readouts): 21,270 nodes / 172.5 h; 23,267 / 188.0 h; 23,876 / 202.2 h; 26,409 / 220.5 h. Screening before
  it (off-branch `wil50_night`, quoted in `infra/phase1/recipes/wil50_d2r10_g150xl2_sb.par`): "631 nodes for 767
  on the five subtrees (two shrank, none grew; four line choices)".
- **Used now**: 2 in tho40c, wil50's recipe, and (as rule 12's candidate count) sko42's; 1 in tai50b, tai60b and
  sko49's current recipe (`sko49-tune.spec` has an `xl2` arm; no `sko49-tune` run directory exists as of Dec 5).

### Nov 16-18: rule 2 at the bottom of a DNN tree ("rule9_bottom")

- **Motivation** (Nathan): every recipe used rule 9 through depth 6 and rule 2 below; should rule 2 go.
- **tho40 subtrees** (`experiments/bound_lab/rule2_ab/README.md`, Nov 16, [m]): two depth-5 subtrees of 404
  nodes: same trees, DNN iterations 10,636 vs 10,583 and 11,127 vs 10,925 ("0.5% and 1.8% fewer iterations with
  rule 9"); CPU 748 vs 745, 774 vs 762 s. Depth 8 and below is 1.9% of that subtree's CPU.
- **Why it matters on tai-b** (`experiments/rule9_bottom/README.md`, "What the two tai-b trees show [m]"): QPB
  is 18-27% below the cutoff at every branched tai60b node, so rule 2's count is 0 and its tie-break (largest U
  column sum) decides: location 54 at all 97 depth-7 branchings of tai60b. Depth 7 and below: tai60b 81% of
  merged nodes / 75% of CPU; tai50b 66% / 35%.
- **Whole-tree A/B on tai50b** (same file, "Result (Nov 18)"): base `tai50b-261116` (rule 2 below depth 6) 8,216
  nodes, 477,579 s (132.7 core-h); `tai50b-r9` 6,629 nodes, 419,520 s (116.5 core-h): **-19.3% nodes, -12.2%
  CPU**. Same tree node for node through depth 8 (2,811 + 914 nodes); depths 9-13: 3,286 to 1,214 nodes, 29.6 to
  8.9 CPU h; bottom block CPU -42% (46.4 to 27.0 core-h). Deeper levels have more nodes under rule 9 (14-20:
  841 to 1,126; 21-47: 364 to 564).
  - Design: **not side by side** (base Nov 16-17, arm Nov 18; `latest/` changed "only in the estimator").
    The node count is robust (tree identical above, laptop repeat agrees to 0.1% in nodes; the Dec 2 rerun of
    the rule 9 arm gave 6,629 again). The CPU figure is inside what the project itself calls the noise of two
    non-simultaneous runs: "the same nodes cost 13-20% less CPU in one run than in the other"
    (`experiments/estimates_nov19/README.md`, line 72); the top's CPU on identical nodes differed 3.8% here.
- **nug30**: neutral (nothing branches at depth 7): 3,688 vs 3,705 nodes.
- **tai60b postmortem** (`experiments/tai60b_postmortem/README.md`, [m]): the depth-7 chain branching (first
  rule 2 depth, c54) leaves 18 off-chain branching children holding 34.6% of the nodes and 24.3% of the CPU;
  the depth-3 rule 9 branching (r6) 25.1% / 44.1%. "Two branchings decide two thirds of the cost." tai60b was
  run with rule 2 at the bottom (331,149 nodes, 3,597 m7a core-hours) and has not been rerun with rule 9.
- **Decision / used now**: rule 9 replaced rule 2 in the bottom block of every DNN recipe on Nov 18.

### Nov 17-18: tai60b line study and line signals (the prototype of DNN strong branching)

- **tai60b 43:58** (`experiments/tai60b_lines/README.md`): four lines forced at the heaviest depth-2 node, all
  58 children of each bounded with production settings. Branching children: r1 6, r45 10, r8 12, c26 20. Rough
  subtree (a slope fit to five subtrees): r1 19,600 (1.0x), r45 22,900 (1.2x), c26 38,800 (2.0x), r8 67,100
  (3.4x). Marginal score order is the reverse (c26 0.145, r45 0.142, r8 0.139, r1 0.100, 13th). Rule 9's choice
  depends on the parent's state: r1 from production's warm state, c26 from the study's colder one. **One node;
  sizes are a model.**
- **Cheap signals vs truth** (`experiments/line_signals/README.md`, section 1; 7 nodes: tho30 x 3, tho40 x 3,
  tai60b 43:58):

  | signal | mean Spearman | best line 1st | its top line / best, mean (worst) |
  |---|---|---|---|
  | marginal score (rules 8, 9) | -0.07 | 1/7 | 1.52x (1.99x) |
  | rule 2 / U sum | +0.06 | 1/7 | 2.44x (4.71x) |
  | QPB lookahead over every line (rule 4) | +0.34 | 1/7 | 1.67x (3.42x) |
  | marginals near zero | -0.25 | 1/7 | 2.63x (8.01x) |
  | children's first DNN solve | +0.80 | 5/6 | 1.00x (1.00x) |

  Rule 2's fathom count is 0 at every one of these nodes. Rule 9 (K = 1, QPB arbiter) leaves 1.41x on the 6
  truth nodes; its own two lines judged by the DNN 1.24x; K = 3: 1.10x; K = 4: 1.00x (section 2).
- **Short warm solves** (section 3; tho30's 3 nodes): 30 warm iterations pick within 3% of the best line; 100
  match the cold 300.
- **Whole trees with a DNN lookahead prototype** (`QAP_LA`, experiment build; sections 4 and 6; coordinator local
  mode, 2 slots, one run per arm plus one repeat of production):
  - tai35b: production 1,017 nodes, 6,931 s (repeat 1,017 / 7,390 s); 4 rows + 4 columns at depths 0-2: **780
    nodes** (-23%), 8,900 s total, 6,097 s net of the lookahead ("12-17% less CPU net", "+20-28% CPU in all");
    rule 9's own two lines judged by the DNN: 1,046 nodes (nothing); depth 2 only: 946 nodes, within noise.
  - tai40b: production 731 nodes, 7,379 s; lookahead (30 iterations) 829 nodes, 17,461 s: "+13% nodes, +64% CPU
    net of the lookahead, +137% in all" - the wrong root line, because at m = 39 every child was still open after
    30 iterations.
- **Iteration cap** (sections 7-8): at tai40b's root 150 iterations rank production's r23 first and the
  30-iteration choice 5th; at tai60b 43:58 150 iterations give Spearman +0.8 (30 iterations gave the wrong
  order), 16,576 CPU s for four lines.
- **Verdict that became the design** (Verdict 4): lookahead at the top depths only; 4-6 lines a side; about 150
  iterations; shortfall sum as the score; children reuse the lookahead state. These are `sb.k = 4`,
  `sb.iters = 150` and the plain-sum score below the root.

### Nov 22: DNN strong branching (`sb.depths`, `sb.k`, `sb.all`, `sb.iters`, `sb.power`, `sb.gap`)

- **Definition** in `RUNNING.md`, "DNN strong branching (sb.*)". Measurements cited there are off-branch
  (`experiments/branching_lab/root`, `port`): the sum's root choice "was the worst tree run at nug30 and at
  tho30; the 8th power's is the best root row run at nug30, production's at tho30, and at tho40 row 2 for every
  power from 2 to 12"; "on nug30 the 8th power at depths 1 and 2 gave 3,374 nodes where the sum gave 3,020".
  Hence the default `sb.power = 0:8,1:1`. Not checkable here.
- **sko42 depth-1 probe** (`experiments/sb_depth1/README.md`, "Results (Nov 23 ...) [m]"; 12 firings, each node
  bounded and its line chosen, no subtree solved): strong branching takes rule 9's line at **11 of 12** nodes;
  the one change is at 36:0, the smallest subtree (242 nodes, 1.6 of 539 CPU h). 3,084 child solves, 8 retried
  without the pool, 0 failed; 66,300 CPU s (18.4 CPU h, about 22 s a child). "For sko49 ... depth 1 is unlikely
  to pay; the root may" [e].
- **tho40-261122** (run of record, `docs/next_runs.md`, "tho40: solved (Nov 23)"): tho40c + SB at the root and
  depth 1: 2,720,424 nodes, 24,460,549 CPU s = 6,795 c7a CPU h; SB 13 nodes, 3,216 child solves, 70,421 CPU s
  (0.3%). Root row r2 instead of rule 9's r26. "No tree under r26 with these settings was run, so what strong
  branching at the root and depth 1 did is not measured." It took 0.99 of est3's CPU (6,844 h under r26) and
  0.74 of its nodes; the off-branch root study had predicted 0.71 of r26's CPU - "the run does not show that".
- **sko42-261124** (`docs/next_runs.md`, "sko42 again ... (Nov 24)"): SB at depths 0-1 + rule 10 at depth 2
  against sko42-261120b (`sko42.par`): CPU 326.9 h vs 539.3 h (**0.61**), nodes 68,312 vs 128,431 (**0.53**);
  SB 13 nodes, 3,590 child solves, 110,891 CPU s (9.4% of the run). **"The three changes are not separated"**
  (root row r22 vs r36, SB at depth 1, rule 10 at depth 2), different commits, not side by side.
- **wil50-261126** (run of record; `infra/phase1/runs/wil50-261126/readout.md`, `results.txt`): SB at depth 1
  only: 15 nodes, 4,080 child solves, 548,621 iterations, 365,728.87 s (101.6 CPU h of 30,117.7, 0.34%). Changed
  the line at 21:10 and 21:1 (r45 for c0; `experiments/estimates/README.md`). Recipe comment: "a hunch ... Not
  measured on wil50: no subtree has been solved under a changed line"; a size model put the gain at "7 to 11% of
  the tree [e], inside the model's and the estimate's errors". Not at the root: r45 vs r21 "a coin flip" (661.6
  vs 670.0) for 750 child solves and 14.7 CPU h.
- **Used now**: `sb.depths = 0:1`, `sb.all = 0` in tho40c_sb, sko42 and sko49 recipes; `sb.depths = 1:1` in
  wil50's; none in tai50b/tai60b recipes.

### Nov 23: rules 10 and 11 (the exponential "size score" on QPB child bounds)

- **Definition** (`RUNNING.md`): rule 10 = rule 4's lookahead scoring a line by `sum exp(L s / G)` over the
  children QPB does not drop (s = child's QPB shortfall, G = node's QPB gap, `L = branch.la_exp`, 32 in every
  run measured); rule 11 = rule 9's shortlist with that score.
- **Measurements** (all quoted in `RUNNING.md` from off-branch `branching_lab/ucheap`; whole solves under the
  nug30 recipe, one run each): rule 10 with every line: nug30 3,420 nodes / 2,392 CPU s (rule 9: 4,285-4,365
  nodes, 3,314-3,421 s), tho30 8,581 / 6,350 (14,815 / 9,375); tho40 three depth-3 subtrees: rule 10 1,862 nodes
  vs rule 9 1,818 ("one subtree 38% larger"), rule 11 with 2 lines 1,607. nug30: rule 11 3,261. tho30: rule 11
  14,303 (one line a side).
- **sko42 depth 2** (recipe comment in `infra/phase1/recipes/sko42_d2r10_sb.par`; off-branch): "Over five
  depth-2 subtrees of sko42-261120b, cold starts: 0.51 of rule 9's nodes, 0.70 of its CPU; from depth 3 down
  rule 9 was the best of rules 9, 10 and 11, so it stays there."
- **nug30 record recipe g5e** (`experiments/nug30_record/README.md`; whole solves from the optimum, one tree per
  arm): cloud container, 4 jobs: g5e 1,302 nodes / 1,385 s; rule 11 993 / 1,166; rule 10 965 / 1,227; **rule 11
  with `xbar_lines = 2` 909 / 1,066** (3, 4, 8 lines: 991, 1,019, 1,047 nodes; `la_exp` 16, 64: 979, 1,041).
  Laptop with `dnn.retry = 1`: g5e 1,302 nodes / 721 s / 106.4 s wall; `g5e_r11x2_gu83_rt` 856 / 587 s / **82.8 s**
  (record; "0.80"). The source: "part of its lead is the luck of one tree: expect 0.77 to 0.85".
- **wil50 depth 2** (`experiments/wil50_pair/README.md`, Nov 24): a paired test of rule 10 vs 9 was **set up
  only**. Of four depth-2 nodes probed, the two rules pick different lines at two (`lines.txt`); the subtree
  runs' `summary.txt` and `r9/subtrees`, `r10/subtrees` are not in the repository. Rule 10 at depth 2 went into
  wil50's and sko49's recipes "Not measured on wil50".
- **Used now**: rule 10 at depth 2 only in sko42, sko49 and wil50 recipes; rule 11 only in the finished
  `nug30_record` experiment.

### Nov 27: `sb.early`

- **What**: a candidate line is abandoned once its partial score passes the best complete line's (exact: same
  line chosen); 1 orders a line's children by x_ij, 2 by increasing QPB bound.
- **Evidence**: replay of wil50's saved firings (off-branch `experiments/sb_early`, quoted in
  `infra/phase1/recipes/sko49_d2r10_sb.par` and `sko42_d2r10_sb_early.par`): the root "194 child solves of 750,
  a depth-1 node 213 of 376 (226 with sb.early = 1)". "Not run on sko42" at the time. In the Dec 2 A/B base arm
  "the root took 7,386 CPU s against Nov 24's 17,523" (`experiments/sko42_ab/README.md`) - different commits.
  `docs/next_runs.md` uses "sb.early about 0.95" of a run's CPU [e].
- **Used now**: `sb.early = 2` in sko42 and sko49 recipes; not in wil50-261126 (it had already started).

### Dec 1: `sb.exp` (exponential / Bellman characteristic root), `sb.shortlist`, `sb.screen`, `sb.reuse`

All from `docs/strong_branching_findings.md` (branch `cheap-branch`, laptop M2 Pro, 8 workers) and `RUNNING.md`.

- **`sb.exp = auto[:eps]`**: offline 31 frontier nodes: geometric-mean regret 1.019x (worst 1.22x, Spearman
  +0.915) against power P=1 1.095x and expm1 L=5 1.034x, L=8 1.023x (`[m]`, section 1). Full tho30: `auto150`
  **7,935 nodes** vs fixed `sb.exp = 5` 8,436, rule 15 (=12) 10,196, rule 9 14,822. But total CPU 4,490 s vs rule
  12's 3,953 s (+13.6%, section 4 table). `RUNNING.md` adds a wil50 result: at four depth-2 nodes of wil50-261126
  (31-44 CPU h each) with `sb.early = 2` and `sb.reuse = 1`, "the node cost 0.56 to 0.89 of the same node under
  the run's recipe ... (0.72 over the four; the firing is 18% of that)" - four nodes, one binary on one machine.
- **`sb.shortlist = hybrid`**: wil50 root replay: 336 solves vs 344 (xbar) vs 356 (exp5 + hybrid), same line.
  The "28% loose-QPB gate" is credited with tai35b "1,669 -> 857" nodes (-48.7%).
- **`sb.screen = I:K`** (two-stage): tho30 `-F 5:1`: single-stage 50 iterations 1,806 nodes / 2,294.9 s (worse
  than rule 12's 1,794 / 2,030.0 s); `40:2` 1,515 nodes. Saves 11.5%-18.2% SB CPU on top of `sb.early = 2` (wil50
  d2 26,983 to 22,933 iterations, 3,555.5 to 3,147.5 s; tho30 non-symmetric nodes 60,131 to 44,874 iterations).
  Projected with stage 1-to-2 continuation: -32% to -45% iterations `[e]`.
- **Where SB pays** (section 4, `[m]` table): tho30 full +13.6% total CPU (nodes -22.2%); tho40 d2 `26:10,8:0`
  **+11.9% nodes, +33.6% CPU** ("Honest negative: 0.06% tie (r2 vs c39) went the wrong way"); sko42 d1 36:0 -13.4%
  nodes, +41.5% CPU. Break-even rule of thumb `[e]`: the subtree must cost >= 6-8x a firing.
- **Used now**: none of `sb.exp`, `sb.shortlist`, `sb.screen`, `sb.reuse`, `sb.gap` is set by any recipe; only
  `tests/sb_test.py` selects them (`docs/review_dec3/search.md`, F12; `docs/review_dec3.md`, E3). `sb.reuse = 2`
  was removed Dec 3.

### Dec 1-3: rule 12 (`BRANCH_HYBRID_LA`; "rule 15" on `cheap-branch`)

- **Definition** (`RUNNING.md`): shortlist = rank-interleaved union of the full-Y covariance energy and an
  exponential parent-U score (`U_dB`), `branch.xbar_lines` per side; scored by rule 10's exponential QPB
  lookahead with a self-set exponent `k = ln(m) / median(dQPB)`. When the cheap bound's relative gap exceeds 28%
  and DNN marginals exist, falls back to rule 9 with one line a side.
- **Laptop validation** (`docs/strong_branching_findings.md`, section 5, "7-for-7 validation summary [m]"):
  tho30 -31.2% nodes / -16.5% CPU; nug30 -19.9% / -13.3%; kra30b -2.4% / -9.8%; tai35b 857 nodes; tai50b -12.7% /
  -17.4% CPU; tho40 d2 -7.8% / -13.4%; sko42 d1 -16.5% nodes. Whole solves except the last two (one subtree each);
  one run each; logs on `cheap-branch`.
- **tai50b, whole runs, same commit, side by side** (`experiments/tai50b_ab/README.md`; b2b4c85a; one run each):
  rule 9 6,629 nodes / 374,220 s; rule 12 7,135 / 409,952 s: **+7.6% nodes, +9.5% CPU**. The laptop's tai50b gain
  had been against a rule 9 / rule 2 solve. The trees differ at 13 nodes (depths 5-6, QPB gaps 0.259-0.275, just
  under the gate); rule 12 worse at 10, better at 3 (sign test p = 0.09); one node carries +17,448 s of the
  +30,728 s. Identical nodes timed 1.4% apart.
- **sko42, whole runs, same commit, side by side** (`experiments/sko42_ab/README.md`; 13a65628; one run each):
  base (rule 9 from depth 3) 67,641 nodes / 1,117,319 s (310.4 h); r12 57,451 / 1,003,329 s (278.7 h): **-15.1%
  nodes, -10.2% CPU**. Same node set through depth 3; of the same 20,514 depth-4 nodes, 333 branch vs 421 (-21%);
  depths 5-8 CPU 69.2 vs 92.3 h (-25%). 447 topmost divergences; rule 12 better at 305, worse at 142 (sign test
  p = 9e-15); without the largest gain -6.6%, without the ten largest -3.8%. Identical nodes timed 0.8% apart, so
  "the rule's own share is about -9.5%" `[e]`; base found the optimum earlier (5,733 vs 304 nodes left).
  - **Confound in both A/Bs**: the r12 arm also sets `branch.xbar_lines = 2`; the rule 9 base has the default 1
    (diff of the params files: the rule number in two blocks and that key). So what is measured is "rule 12 with
    2 candidates a side" against "rule 9 with 1", not rule 12's scoring alone. On wil50, rule 9 at 2 vs 1 lines
    was itself worth 1.07x.
- **Used now**: sko42's default recipe from depth 3 down (Dec 2, "Nathan's choice"). tai50b stays on rule 9.
  sko49: an `r12` arm is planned in `infra/phase1/specs/sko49-tune.spec` (base / xl2 / r12 / r12g; this would
  separate the confound from depth 4 down); not run as of Dec 5. Path checks for the four recipes pass.

### Dec 3: removals

- Rule 5 (2023 learned branching, `lgb_train.C`, `boost.C`, `learn.py`; the OP23 talk in `op23.md`) removed: its
  coefficient file was never in the repository and `boost()` had no caller (`docs/review_dec3.md`, B1).
- `STORE_J_MATRIX`/`disallowed()`, `binary_branch` declaration, weighted-branching `#else` sides removed (B5).
- Review items still open: collapse `select()`'s seven lookahead cases into a table (C4); three copies of the
  U_dB/ycov shortlist (search F7); decide the fate of the test-only `sb.*` options (E3).

---

## 3. Claims a paper could make, with the evidence behind each

"Design": WR-AB = whole runs, same commit, side by side; WR = whole runs, not side by side / different commits /
one run each; PS = paired sample of subtrees, same commit, side by side; ST = a few subtrees; LS = line study
(children bounded, subtree modelled or solved per line); OFF = source logs on a branch not in this repository.

| # | claim | exact numbers | sample | design | file | strength |
|---|---|---|---|---|---|---|
| 1 | Rule 9 at the bottom instead of rule 2 shrinks tai50b | 8,216 -> 6,629 nodes (-19.3%); 477,579 -> 419,520 s (-12.2%); depths 9-13 3,286 -> 1,214 nodes | 1 run each | WR (two days apart, estimator-only code change) | `experiments/rule9_bottom/README.md` | nodes solid (tree identical through depth 8; 6,629 reproduced Dec 2). CPU -12% is within the project's own 13-20% run-to-run CPU spread |
| 2 | Rule 2 vs 9 at the bottom makes no difference on tho40 | same 404-node trees; 0.5% and 1.8% fewer DNN iterations with rule 9 | 2 depth-5 subtrees | ST [m] | `experiments/bound_lab/rule2_ab/README.md` | thin (bottom is 1.9% of that subtree) |
| 3 | Rule 12 (2 lines) beats rule 9 (1 line) on sko42 | 67,641 -> 57,451 nodes (-15.1%); 1,117,319 -> 1,003,329 s (-10.2%); 305 of 447 divergent subtrees better, p = 9e-15 | 1 run each; 447 paired choices | WR-AB | `experiments/sko42_ab/README.md` | the strongest result in the record; confounded with `xbar_lines` 1 -> 2 |
| 4 | Rule 12 loses to rule 9 on tai50b | 6,629 -> 7,135 nodes (+7.6%); 374,220 -> 409,952 s (+9.5%); worse at 10 of 13 nodes, p = 0.09 | 1 run each; 13 choices, one dominates | WR-AB | `experiments/tai50b_ab/README.md` | sign rests on one node (+17,448 s of +30,728 s) |
| 5 | Rule 12 vs rule 9 on small instances | tho30 -31.2% nodes / -16.5% CPU; nug30 -19.9% / -13.3%; kra30b -2.4% / -9.8%; tho40 d2 subtree -7.8% / -13.4%; sko42 d1 subtree 242 -> 202 nodes | 1 run each | WR / ST, laptop, OFF | `docs/strong_branching_findings.md` section 5 | logs not in repo |
| 6 | SB at depths 0-1 + rule 10 at depth 2 on sko42 | 128,431 -> 68,312 nodes (0.53); 539.3 -> 326.9 CPU h (0.61); SB 9.4% of the run | 1 run each | WR, different commits, three changes at once | `docs/next_runs.md` ("sko42 again") | effect large vs noise but not attributable to any one change |
| 7 | DNN strong branching agrees with rule 9 at sko42 depth 1 | same line at 11 of 12 nodes; 3,084 child solves, 8 retried, 0 failed; 18.4 CPU h | 12 firings, no subtrees solved | LS [m] | `experiments/sb_depth1/README.md` | solid as a description; says SB at depth 1 changes little there |
| 8 | SB cost is negligible in the large runs | tho40-261122: 70,421 of 24,460,549 s (0.3%); wil50-261126: 365,729 of 108,423,880 s (0.34%); sko42-261124: 9.4% | 3 runs | WR [m] | `docs/next_runs.md`; `infra/phase1/runs/wil50-261126/results.txt` | solid (cost only; benefit unmeasured on tho40 and wil50) |
| 9 | `branch.xbar_lines` 2 vs 1 under rule 9, wil50 | 1.07x CPU without it (5-95% 1.02-1.14), nodes 1.07x | 133 depth-4 nodes, each arm to the end | PS | `infra/phase1/runs/wil50-tune-261125-*`; `specs/sko49-tune.spec` header | good; acts from depth 4 down only |
| 10 | `xbar_lines` 2 vs 1, tho40 | 723 -> 581 nodes (-20%); 884 -> 808 s (-9%) | 3 depth-3 subtrees (2 symmetric images) | ST | `experiments/xbar_lines_sweep/tho40_ab/README.md` | thin, by the source's own account |
| 11 | `xbar_lines` 4 vs 2, tho40 | CPU 1.04x (0.98-1.09), nodes 0.96x: neutral | 137 sampled nodes | PS | `experiments/estimates_nov19/README.md` | good |
| 12 | `xbar_lines` k, tho30 and nug30 | tho30 14,256 / 11,912 / 11,915 / 11,205 nodes at k = 1/2/4/8; nug30 3,716 / 4,334 / 4,602 at k = 1/4/8 | 1 run each | WR laptop | `experiments/xbar_lines_sweep/README.md` | single runs; opposite signs on the two instances |
| 13 | Rule 9 vs rule 8 as the production rule | nug30 0.94x nodes / 0.93x CPU; tho30 0.81x / 0.74x; kra30b 0.49x / 0.52x; kra32 1.00x / 0.76x | 1 run each | WR laptop | `experiments/nug30_solve/README.md`, `tho30_solve/README.md`, `kra30_solve/README.md` | single runs; kra32's CPU gain at equal nodes is unexplained |
| 14 | Rule 8 vs the 2000-style rules (4/7/6) | nug30 4,904 -> 4,133 s (-16%); nug28 1,130 -> 1,546 s (+37%) | 1 run each | WR laptop | `experiments/wil50_feasibility/tuning/README.md` | shows the variance, not a gain |
| 15 | The marginal score does not rank lines; children's DNN bounds do | mean Spearman -0.07 vs +0.80 over 7 (6) nodes; rule 9's line 1.41x the best on 6 truth nodes | 7 nodes x 4-8 lines, 1,584 solved child subtrees | LS with solved subtrees | `experiments/line_signals/README.md`; `tho30_solve/line_truth`; `tho40_line_truth` | good for the qualitative claim; 3 instances |
| 16 | A DNN lookahead over 4+4 lines at depths 0-2, tai35b | 1,017 -> 780 nodes (-23%); net CPU -12 to -17%; total CPU +20-28% | 1 run per arm (+1 repeat of base) | WR, experiment build | `experiments/line_signals/README.md` section 4 | one instance; loses on total CPU |
| 17 | Rule 10 at depth 2, sko42 | 0.51 of rule 9's nodes, 0.70 of its CPU | 5 depth-2 subtrees | ST, OFF | `infra/phase1/recipes/sko42_d2r10_sb.par` comment | thin and unverifiable here |
| 18 | Rules 10/11 on nug30/tho30/tho40 | nug30 3,420 (r10), 3,261 (r11) vs 4,285-4,365 (r9) nodes; tho30 8,581 vs 14,815; tho40 3 subtrees 1,862 (r10), 1,607 (r11) vs 1,818 | 1 run each / 3 subtrees | WR / ST, OFF | `RUNNING.md` | unverifiable here |
| 19 | Rule 11 + 2 lines: nug30 record | 1,302 -> 856 nodes; 106.4 -> 82.8 s wall (0.78 of the same round's g5e); CPU 721 -> 587 s | 2 rounds, same trees | WR laptop, optimum given | `experiments/nug30_record/README.md` | neighbours 9-17% slower: "the luck of one tree" in part |
| 20 | `sb.early = 2` cuts child solves without changing the line | 194 of 750 (wil50 root), 213 of 376 (a depth-1 node) | 2 firings replayed | replay, OFF | recipe comments | thin; exactness is by construction |
| 21 | `sb.exp = auto` vs power/fixed exponent | tho30 7,935 vs 8,436 nodes; 31-node offline regret 1.019x vs 1.095x | 1 run; 31 nodes | WR / LS, OFF | `docs/strong_branching_findings.md` section 1 | unverifiable here; not in any recipe |
| 22 | SB at depth 2 with `sb.exp`, `sb.early`, `sb.reuse`, wil50 | node cost 0.56-0.89 (0.72 over four) | 4 depth-2 nodes | ST | `RUNNING.md` ("The exponential score ...") | thin |
| 23 | Rule 7 / restricted lookahead (QPB era) | standard suite 0.938, nug24 0.937, large set about 0.84 | bench suites | bench | `RUNNING.md`; `bench/LOG.csv`; `experiments/restricted_lookahead/README.md` | bench-level; QPB-only solver |

---

## 4. Negative results worth a sentence

1. **Region (block) branching**: a region node's DNN bound is about its weakest cell's ("within about 10");
   530 vs 440 CPU s at the one nug30 node tried (`experiments/region_branching/README.md`).
2. **The DNN certificate's own child bounds ("rule D", a DNN form of rule 2)**: flat at convergence; 2.4-3.3x
   the best line, as bad as random (2.80x vs 2.91x geometric mean, 5 wil50 parents)
   (`experiments/wil50_feasibility/tuning/lines/README.md`; `experiments/line_signals/README.md`, Verdict 1).
3. **Rule 2 under a DNN bound**: its fathom count is 0 wherever QPB is 13-29% under the cutoff, so it degenerates
   to one location per depth (location 54 at all 97 depth-7 branchings of tai60b); replacing it took 19.3% of
   tai50b's nodes (`experiments/rule9_bottom/README.md`).
4. **Eccentric location (rule 6)** on wil50: 1.96x-4.68x the best line at depth 3; 2.61x in the tail.
5. **Pure marginal rule (rule 8)**: +37% CPU on nug28; at wil50's root its pick cost 5.3x its own runner-up.
6. **Fujii et al.'s M and G rules**: 1.12x and 1.15x the best line against rule 9's 1.05x (5 wil50 parents,
   line-cost model).
7. **Wider QPB-arbitrated shortlists are instance-dependent**: nug30 +17% nodes at k = 4, +24% at k = 8;
   tho40 4 vs 2 neutral (1.04x CPU, 0.98-1.09).
8. **Rule 10 with every line on tho40**: 1,862 vs 1,818 nodes, one subtree 38% larger (`RUNNING.md`, OFF).
9. **Rule 12 on tai50b**: +9.5% CPU, +7.6% nodes (gate closed above depth 5; 13 choices at the gate's edge).
10. **DNN lookahead with too few iterations**: tai40b +13% nodes, +137% CPU (30 iterations at m = 39 fathom
    nothing, so the score ranks unconverged solves); 150 iterations rank correctly but cost 54% of that whole tree.
11. **DNN lookahead judging only rule 9's own two lines**: tai35b 1,046 vs 1,017 nodes - the gain is in the
    shortlist width, not the arbiter.
12. **Strong branching on medium subtrees**: tho40 d2 +11.9% nodes / +33.6% CPU; tho30 full -22.2% nodes but
    +13.6% CPU; single-stage SB at 50 iterations flips a close race (1,806 vs 1,515 nodes)
    (`docs/strong_branching_findings.md`, sections 3-4).
13. **Strong branching at sko42's depth 1**: changes 1 line in 12, at the smallest subtree, for about 3% of the
    tree's CPU (`experiments/sb_depth1/README.md`).
14. **2023 learned branching (rule 5)**: could not run as checked in (missing coefficients, dead `boost()`);
    removed Dec 3 (`docs/review_dec3.md`, B1).
15. From 2000 (thesis section 6.5): GLB for prospective bounds (+30% time on nug20), binary and balanced
    two-way branching.

---

## 5. Open questions and contradictions between documents

1. **Thesis, nug30's second strategy row**: Table 4.8 (p. 137) has gap 0.22; Table 5.11 (p. 161) and Table 5.4
   (p. 154) have 0.24. The thesis gives no reason. Also "over 42%" (p. 139) vs "a 50% improvement" (p. 153) for
   the same strategy change, and p. 111's "relative gap less than 0.5" for Strategy B vs the way the tables are
   used (expensive rules on large gaps).
2. **Rule 12 "7 for 7"** (`docs/strong_branching_findings.md`, Executive Summary) vs its own Dec 2 update and
   `experiments/tai50b_ab`: on tai50b against rule 9 at every depth it lost. The summary row was amended in a
   parenthesis but still reads "7 for 7"; the -17.4% CPU tai50b figure in section 5 is against a rule 9 / rule 2
   solve.
3. **Both rule 12 A/Bs change two things** (rule 12 and `branch.xbar_lines` 1 -> 2). No document states the
   size of each. sko49-tune's `xl2` and `r12` arms would separate them below depth 3; not run yet.
4. **"From depth 3 down rule 9 was the best of rules 9, 10 and 11" on sko42** (recipe comment, Nov 23) vs rule
   12, which uses rule 10's score family, beating rule 9 from depth 3 on sko42 by 10% (Dec 3). Different
   shortlist and a self-set exponent; the reason is not analysed anywhere.
5. **`sb.screen` stage 2**: `docs/strong_branching_findings.md` section 3 says stage 2 "currently restarts
   surviving cells from iteration 0" and reports 11.5-18.2% savings; `RUNNING.md` says stage 2 "continues each
   unfathomed child ... from its stage-1 ADMM state" (and `docs/review_dec3/search.md` F12 lists `SBStateStore`).
   So continuation was implemented after the findings were written; the only measured savings are the restart
   version's, and the continuation figures (-32% to -45%) are `[e]`.
6. **`sb.exp = auto`: "strictly dominates ... ready now"** (findings) vs "An experiment: no recipe sets it"
   (`RUNNING.md`) and E3 of the Dec 3 review (candidate for deletion).
7. **The marginal score**: best line at all three wil50 depth-3 parents with Spearman +0.73 to +0.93 against a
   modelled line cost (Oct 31), "Branching is closed for wil50" (Nov 7); vs mean Spearman -0.07 against solved
   subtrees on tho30/tho40/tai60b (Nov 18), and later wil50 gains from a wider shortlist (1.07x) and changed
   depth-1 lines. The wil50 studies used a cost model (`47^(gap/130)`), never solved subtrees per line.
8. **wil50-tune ratios quoted two ways**: `docs/next_runs.md` says the arm without `xbar_lines = 2` "took 1.09
   of the CPU ... the arm without the cut-phase pair 1.17" (these are the raw totals: 188.0 / 172.5 and 202.2 /
   172.5 h); `specs/sko49-tune.spec` says 1.07x and 1.16x (the weighted paired estimate, which I reproduced).
   `defaults.txt`'s "0.80 of wil50_d2r10's CPU" is 1 / 1.25. A paper should cite the weighted figures with their
   intervals.
9. **Rule 9 on nug30, three figures**: -13% CPU (Nov 1, against rules 4/7/6); 0.93x CPU (Nov 8, against rule
   8); `tho30_solve/README.md` says "7%". And `experiments/nug30_solve/SUMMARY.md` line 228 still lists rule 9 as
   "Not adopted for nug30: rule 8 does better there" while line 144 and the README record the Nov 8 record with
   rule 9.
10. **tho40 `xbar_lines`**: -20% nodes on three subtrees (1 -> 2, Nov 9) vs neutral on 137 sampled nodes (2 -> 4,
    Nov 20). Not contradictory, but 1 vs 2 has never been measured on tho40 beyond those three subtrees, and
    tho40c carries 2.
11. **Strong branching at the root and depth 1 was adopted without a measured benefit on any open instance**:
    tho40 ("not measured"; the predicted 0.71 "the run does not show"), wil50 ("a hunch"), sko42 (unseparated
    0.61; the depth-1 probe says it changes 1 line in 12), sko49 ("depth 1 is unlikely to pay" in
    `sb_depth1`, yet `sko49_d2r10_sb.par` has `sb.depths = 0:1`).
12. **Rule 10 at depth 2 in wil50's and sko49's recipes** rests on five sko42 subtrees (off-branch).
    `experiments/wil50_pair` was built to test it on wil50; no result is recorded in the repository.
13. **tai60b**: solved with rule 2 at the bottom (331,149 nodes); the postmortem attributes 24.3% of the CPU to
    the first rule 2 branching and 44.1% to one rule 9 branching at depth 3. Neither rule 9 at the bottom nor
    strong branching has been run on tai60b; the `tai60b_lines` 2x figure is a slope model on one node.
14. **`sb.early` and tree identity**: the recipe says with `sb.early = 2` "the tree is that run's"
    (sko42-261124's, 68,312 nodes), but sko42-261202-base has 67,641 nodes (1.0% fewer), attributed to "the code
    since f801ef08" and the incumbent's timing; the line-for-line identity of the 13 SB choices across the two
    runs is not shown in a document.
15. **CPU comparisons across non-simultaneous runs**: `experiments/estimates_nov19/README.md` puts two runs of
    one tree 13-20% apart in CPU; claims 1, 6 and 13 in the table are of that kind and should be stated in nodes
    first.
16. **Rule 12's gate value (28%)** is credited with tai35b 1,669 -> 857 nodes (off-branch); on tai50b the 13
    harmful choices sit at gaps 0.259-0.275, just inside it. Whether the gate should be lower was not tested.
