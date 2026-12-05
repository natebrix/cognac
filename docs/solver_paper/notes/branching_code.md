# Branching rules of the QAP solver: code review for the paper

Reviewed: `/home/user/cognac` at `851e1122` (main, Dec 4 2026), `latest/`. The 2000 code: `origin/master` of
`/home/user/qap`. Thesis: `/home/user/cognac/docs/sources/nb_thesis.txt` (line numbers of the .txt).
Tags: **[code]** read from the source cited; **[doc]** read from a document cited; **[inferred]** my deduction.
Nothing was run: the binary `latest/bnbdrv` is not built here, so the settings table is read from
`latest/settings.C` (the source of `--settings-table`) and RUNNING.md, not from the binary.

Three facts that correct the brief, up front:

1. The 2000 code is in `origin/master:latest/` (there is no `src/` but MESCHACH). It is the Feb/May 2023 upload
   (commits `521e7d10`, `33350217`), i.e. the 2000 code plus Nathan's 2022-23 additions (rule 5, learned branching;
   `BRANCH_FIXED`; a console). It is not a pristine 2000 snapshot. [code]
2. Rule 12's gate is **not** on the root QPB gap. It is on the **node's own** cheap bound:
   `(cutoff - z) > 0.28 * max(|cutoff|, 1)`, z the node's QPB (or GLB) value. [code branch.C:2007-2009]
3. tai50b-261116 and tai60b-261117 ran with **rule 2** in the last block, not the rule 9 the files hold today
   (section 2.3). The nug30 record (Nov 8) likewise. [code: git history]

---

## 0. Notation and the common machinery

- Node: m free facilities (rows) and m free locations (columns), n the instance size, depth d = n - m. Local indices
  are the free rows/columns in increasing original order. [code branch.C:312-336]
- v: incumbent value. δ = `DELTA` = `DELTA_BRANCH`: 1.95 if all objective values are even integers, 0.95 if
  integers, else 0, set per instance. Cutoff c = v - δ. [code qap.C:142-171, util.h:25-31]
- z: the node's cheap bound as computed at the node (QPB, parametric QPB, QP/GLB or GLB by the level's "which
  bound"), and U (m x m) its dual/reduced-cost matrix: z + U_ij is a valid bound for the child i->j. `branch()`
  always receives this z and U, never the DNN bound. [code bnb.C:1368-1395, 1407-1411, 1794]
- b: `node.bound` = max(z, inherited bound, predicted bound, DNN first-solve bound, cut-phase bound). [code
  bnb.C:1404, 1579, 1686]
- z0: the root's cheap bound (`stats->root_bound`). [code bnb.C:1405]
- J: the columns a row's children may take. Root: J1 of the symmetry file. Below: J3 of the first (J2, J3) pair with
  d <= |J2| and every assigned location in J2; otherwise all n columns. Column branching is allowed only when J is
  all columns (`can_branch_on_cols`). Otherwise every rule is rows-only and every sum over a row runs over the free
  columns of J only. [code branch.C:1810-1865, 1892]
- x̄ (m x m): DNN marginals, x̄_ij = Y_{0,(ij)} of the final primal ADMM iterate Y (lifted (m²+1) x (m²+1)).
  Marginal score of a line: σ_r(i) = Σ_j x̄_ij², σ_c(j) = Σ_i x̄_ij², **over all m free columns/rows, not
  restricted to J**. [code bnb.C:1695-1702; branch.C:975-991, 1022-1042]

**Child creation, identical for every rule** [code branch.C:2034-2111]:

- Row i chosen: for each free column j in J, in increasing original index, create child i->j iff
  `z + U_ij < v - δ`. Column j chosen: for each free row i in increasing index, the same test.
- Child fields: `predicted_bound = z + U_ij`; `bound` = the parent's b (copy of the node). [code branch.C:2082-2085]
- Eliminated without being created: (a) columns outside J (symmetry); (b) z + U_ij >= v - δ. For the lookahead
  rules (3, 4, 7, 9, 10, 11, 12) U_ij of every bounded cell has first been replaced by the child's own short QPB
  bound (below), so (b) includes children their own lookahead bound fathoms. (c) only with `sb.reuse = 1` (no
  recipe): a child DNN strong branching fathomed. [code bnb.C:1800-1821]
- Order: children are pushed in creation order on a LIFO stack (`list_head_insert`), so the **highest index is
  explored first**; depth-first. [code bnb.C:1921-1923, 2067-2071]
- A popped child is discarded unbounded if max(bound, predicted_bound) > v - δ (the incumbent may have improved).
  [code bnb.C:1277-1283]
- Nodes with m <= 3 are enumerated, never branched. [code bnb.C:1339-1344]

**Lookahead child bound** (rules 3, 4, 7, 9-12): for a cell (i,j), z_ij = QPB of the child by `qpbnd2` (GLB if the
level's bound is 4) with at most NFW3 = the level's "Frank-Wolfe iterations, for row selection" iterations
(`maxier = maxier_nofathom = maxier_br`), started from the parent's X with row i and column j removed and their
mass redistributed (`init_X_from_parent`: X1 = X[-i,-j] + a b'/(1 - X_ij)), stopping early once its lower bound
exceeds v (cutoff slack 0). It returns the child's dual matrix U^{ij} ((m-1) x (m-1)). [code bnb.C:1755-1760;
branch.C:1444-1462, 1685-1704; fw.C:84-113; qpbnd2.C:89-98]. That `qpbnd2` is the non-parametric QPB with the dual
basis fixed at its start is [inferred] from its arguments (`init_w0`, no step parameter); I did not read qpbnd2.C
in full.

**Weighted U sums** (used by rules 1, 3 and as the candidate ranking / score offset of 4, 7, 10, and of 9/11/12
where they fall back): with W = `branch.weight` (default 0.5), on if `branch.weighted` = 1 (default):

    g_ij = min(1, U_ij / (v - b)),   w_ij = ((1 - W) g_ij + W) g_ij
    r_i = Σ_{j free in J} w_ij,      c_j = Σ_{i free} w_ij

Note v - b uses `node.bound` (which includes the DNN bound when one ran) and v, not the cutoff. With
`branch.weighted = 0`: plain sums of U_ij. [code branch.C:38-39, 504-579, 600-637]

---

## 1. Inventory of rules

Accepted by the params reader: integers 1..12 except 5 (refused with a message). So **1, 2, 3, 4, 6, 7, 8, 9, 10,
11, 12**. -1 (`BRANCH_FIXED`) is internal: DNN strong branching sets it. [code util.C:197-216; util.h:60-88]
There is no region branching and no non-polytomic branching in the code ("regions" are cut regions of the bound).
[code: grep of latest/]

Dispatch: `select()` branch.C:1879-2028.

### Rule 1, U sum (`BRANCH_U_SUM`)
- (a) Compute r_i, c_j (weighted as above). No symmetry: branch on row argmax r if max r >= max c, else column
  argmax c. Symmetry left: row argmax r. First maximum wins ties. [code branch.C:692-761, 1905-1913]
- (c) `branch.weighted` = 1, `branch.weight` = 0.5.
- (e) In 2000: yes, thesis Rule 1 = weak(U, w), w(u) = [(1-W) grf + W] u, grf = min(1, u/(v-z)) (thesis 5097-5121,
  Fig 3.7). The code's weight is ((1-W) g + W) g, i.e. the thesis's divided by (v - b) **and capped at 1 per
  cell** (the thesis's is not capped). Same expression in origin/master (`INCORRECT_WEIGHT`, always defined;
  W = 0.50, weighted = true as constants). [code origin/master:latest/branch.C:31, 772-776; util.h:44-46]
  Thesis says "if max r > max c branch on row"; code uses >=. Change since 2000: the two constants became settings.
- (f) No recipe. Only `PARAM/rule1.par` etc. and the brute-force test. [doc review_dec3/search.md:711]

### Rule 2, U fathom (`BRANCH_U_FATHOM`)
- (a) For each line count f = #{cells with z + U_ij >= v - δ} and s = Σ U_ij over the other cells (unweighted),
  over free cells in J. Per side take the line with the largest f, ties by larger s (first wins). No symmetry: row
  if f_row > f_col, or f_row = f_col and s_row > s_col; else column (a full tie goes to the **column**). Symmetry:
  rows only. [code branch.C:769-809, 1058-1130, 371-386]
- (e) In 2000: yes, thesis Rule 2 = weak(F, identity) with f_ij = M if z + u_ij >= v (thesis 5133-5180); the code's
  lexicographic (count, sum) is that with M large. Unchanged.
- (f) Recipes: only `tho40-ship0.par`, `tho40-ship32.par` (last block). It was the last block of the files
  tai50b-261116, tai60b-261117 and the nug30 record ran (section 2.3).

### Rule 3, strong (`BRANCH_STRONG`)
- (a) Rank lines by r, c (weighted). Candidates: cells whose row rank < NBEST or column rank < NBEST (NBEST = the
  level's "compute B for best _ rows"). For each candidate cell set `U_ij := z_ij - z` (**replaced, no max**). Then
  apply rule 1 to the modified U (weighted again; non-candidate cells keep their U_ij). Rows-only variant: rows of
  rank < NBEST, every free column in J, and the child bound starts from the **uniform** X, not the parent's.
  [code branch.C:1138-1330, 1925-1937]
- (b) As common, with the replaced U.
- (e) In 2000: yes, thesis Rule 3 = strong(Z, U, w) (thesis 5313-5321, Fig 3.9), which sets non-candidate entries
  to 0 and takes plain sums of z_ij; the code keeps U_ij there and re-weights. Changes since: candidate ranking fix
  and the parent-X start (see rule 4).
- (f) No recipe.

### Rule 4, lookahead (`BRANCH_LOOKAHEAD`)
- (a) No symmetry (`select_ind_lookahead`, branch.C:1542-1794): rank by r, c; K_r = K_c = NBEST. For every free
  cell (i,j) with rank_r(i) < K_r or rank_c(j) < K_c:

      U_ij := max(U_ij, z_ij - z)
      J' = the child's column set (symmetry rule applied to the child), |J'| its size
      v_ij = max( max_k Σ_{l in J'} U^{ij}_kl ,  max_l Σ_k U^{ij}_kl )      (unweighted)
      t_ij = |J'| (z + U_ij) + v_ij
      R_i += t_ij,  C_j += t_ij          (R_i, C_j start at r_i, c_j)

  Branch on row argmax R if max R >= max C else column argmax C; the argmax is over **all** m lines (a
  non-candidate line holds only the partial sum of its cells in candidate lines).
  Symmetry (`select_row_lookahead`, branch.C:1349-1530): rows with rank_r < NBEST, every free column of J;
  v_ij = max row sum only; row argmax R.
- (c) NBEST, NFW3 per level; `branch.weighted/weight`.
- (e) In 2000: yes, thesis Rule 4, ẑ_ij = (|N| - 1) z_ij + v^ij, v^ij the maximal row sum of U^ij (thesis
  5357-5377). Differences: the code's multiplier is |J'|, which is `J3_default_dim` = **n, the instance size**,
  when the child has no symmetry (not m - 1) [code branch.C:138, 1465, 1482, 1723]; the code starts R, C from
  the weighted U sums (at most m, negligible). Changed since 2000 [code + commit messages in /home/user/qap]:
  (i) child bounds start from the parent's X (`f5bd6105`, Oct 25 2026; 2000: uniform X,
  origin/master:latest/branch.C:2068); (ii) candidate ranking fixed (`2c1e3997`, Oct 27 2026): in origin/master
  `ins_sort_descending` returned the sort permutation and sorted the sums in place, and callers read it as ranks, so
  with NBEST < m "the lines bounded were effectively arbitrary" and each line's score started from another line's
  sum (origin/master:latest/branch.C:847-851, 2060). With NBEST >= m only the offset was affected.
- (f) No recipe names rule 4, but it is what rules 8, 9, 11 run where no marginals exist, and what rule 9 runs on
  rows wherever symmetry is left (see rule 9).

### Rule 6, eccentric (`BRANCH_ECCENTRIC`), new Oct 27 2026
- (a) No symmetry: always a column. ecc(j) = max over free k != j of B_jk. Choose the column with the largest ecc;
  ties by rule 2's (f, s) of the column. If every free column has the same ecc: rule 2. Symmetry: rule 2 on rows.
  [code branch.C:836-880, 1990-2000]
- (e) Not in 2000. (f) No recipe (PARAM files, 70 experiment files via `nug_deep.par`).

### Rule 7, eccentric lookahead (`BRANCH_LOOKAHEAD_ECC`), new Oct 28 2026
- (a) Rule 4 with another candidate set: columns ranked by ecc (ties: larger c_j, then index), K_c = NBEST; rows by
  r_i with K_r = max(NBEST - 1, 0). Symmetry: rule 4 on rows. [code branch.C:1574-1589, 1976-1988]
- (e) Not in 2000. (f) No recipe; `PARAM/default.par` (the bench reference) uses it at depths 3-4.

### Rule 8, DNN marginals (`BRANCH_DNN_XBAR`), new Oct 31 2026
- (a) i* = argmax σ_r, j* = argmax σ_c (first maximum). No symmetry: row i* if σ_r(i*) >= σ_c(j*) else column j*.
  Symmetry: row i*. No child is bounded. If the node has no marginals (no DNN solve, or fathomed/size mismatch):
  rule 4. [code branch.C:1044-1056, 1939-1943]
- (e) Not in 2000. (f) No recipe.

### Rule 9, marginal lookahead (`BRANCH_XBAR_LOOKAHEAD`), new Oct 31 2026; `branch.xbar_lines` Nov 9
- (a) **No symmetry and marginals present**: rule 4's procedure and score, with the candidate ranks replaced:
  rank_r by σ_r descending, rank_c by σ_c descending (ties by index), K_r = K_c = L = `branch.xbar_lines`. So the
  2L candidate lines' children are bounded (2Lm - L² cells) and the line is argmax of rule 4's two-step score R, C
  (row on ties). [code branch.C:1590-1600, 1683, 1738-1771]
  **No marginals**: rule 4 exactly (NBEST lines by U sum).
  **Symmetry left** (root of every grid instance, and below it on paths inside a J2 set): `select_row_lookahead`
  with default flags, i.e. **rule 4 on rows; the marginals are not used at all**. [code branch.C:1953-1957]
- (c) `branch.xbar_lines` default 1 (range 1..64); NFW3; NBEST only in the fallbacks.
- (e) Not in 2000.
- (f) Every current recipe (all blocks of nug30, tho40*, tai50b, tai60b, ste36*; the non-depth-2 blocks of sko42,
  sko49, wil50). `branch.xbar_lines = 2` in tho40*, wil50 `*xl2*`, sko49 `_xl2`/`_r12*`, sko42 `_r12`; 4 in
  `tho40c_xbar4.par`; default 1 in nug30, tai50b, tai60b, sko42_d2r10_sb(_early), sko49_d2r10_sb.

### Rule 10, size-score lookahead (`BRANCH_SIZE_LOOKAHEAD`), new Nov 23 2026
- (a) Candidates and child bounds as rule 4 (K = NBEST by weighted U sum; NBEST >= m: every line; rows only under
  symmetry). For each bounded cell: shortfall s_ij = max(0, (v - δ) - (z + U_ij)) with U_ij after the max.
  G = max((v - δ) - z, 1e-9) (the node's own cheap-bound gap), L = `branch.la_exp`:

      S(line) = Σ_{cells of the line with s_ij > 0} exp( L s_ij / G )

  (computed as exp(L (s - s_max)/G), a common factor). Branch on the candidate line with the **least** S; ties to
  the larger rule-4 score R/C; a row/column tie on both goes to the row. [code branch.C:42-79, 1638, 1725-1758,
  1960-1974; rows: 1484-1506]
- (c) `branch.la_exp`: no usable default (0 = unset; the run stops at startup if a level names rule 10 or 11
  without it); 32 in every recipe. [code driver.C:598-603; settings.C:83]
- (e) Not in 2000.
- (f) Depth-2 blocks of sko42_d2r10_sb*, sko49_d2r10_sb*, wil50_d2r10*, with NBEST = 99 (every line), NFW3 = 25.

### Rule 11 (`BRANCH_SIZE_XBAR_LOOKAHEAD`), new Nov 23 2026
- (a) Rule 9's candidates (L lines a side by σ; rule 4's where no marginals; rows by U sum under symmetry) with
  rule 10's score. [code branch.C:1961-1973]
- (e) Not in 2000. (f) No recipe; only the finished experiment `experiments/nug30_record` [doc
  review_dec3/search.md:555-561, 721].

### Rule 12, hybrid lookahead (`BRANCH_HYBRID_LA`), new Dec 1 2026
- Quantities. *ycov*: with x = Y_{0,·} (length m²) and Y_p the row of cell p = (i,j) in the m² x m² block,
  e_p = max(0, ||Y_p - x_p x||²); ycov_r(i) = Σ_j e_(ij), ycov_c(j) = Σ_i e_(ij); larger is better.
  [code bnb.C:459-483] *U_dB*: over free cells in J, "open" = z + U_ij < v - δ, u_ij = max(0, U_ij);
  med = max(median of u over open cells, 1e-6) (upper median); k_U = 0.5 ln(max(m,2)) / med;
  D(line) = Σ_{open cells} exp(-k_U u_ij); smaller is better, ties by larger Σ u_ij, then index.
  [code branch.C:923-970]
- Gate: `loose` = marginals present and v < 1e50 and (v - δ) - z > 0.28 max(|v - δ|, 1). [code branch.C:2007-2009]
- (a) **Not loose, no symmetry**: order rows by interleaving the ycov ranking and the U_dB ranking (ycov 1st, U_dB
  1st, ycov 2nd, ..., skipping repeats); the same for columns; K_r = K_c = `branch.xbar_lines`. If the node has no
  ycov (no DNN solve): U_dB ranking alone with K = NBEST. Bound the candidates' children as rule 4, then rule 10's
  score with the exponent set at the node: k = ln(max(m,2)) / max(median over all bounded cells of
  max(0, U_ij), 1e-6), S = Σ_{s>0} exp(k s_ij); least S wins, ties as rule 10. `branch.la_exp` is ignored.
  [code branch.C:1601-1637, 1745, 55-72]
  **Not loose, symmetry**: rows only; the same interleaved order (or U_dB alone without ycov), **K = NBEST** (not
  xbar_lines), same score. [code branch.C:1378-1402, 2016-2018]
  **Loose, no symmetry**: rule 9 with one line a side (K_r = K_c = 1 by σ) and rule 4's two-step score.
  **Loose, symmetry**: rule 4 on rows (U-sum ranking, NBEST). [code branch.C:2010-2019, 1597]
- With the default `branch.xbar_lines = 1` the shortlist is the top ycov line a side only; U_dB enters from 2.
  [inferred from the interleave]
- (c) `branch.xbar_lines` (1), NBEST, NFW3; the 0.28 and 0.5 constants are hard-coded.
- (e) Not in 2000.
- (f) `sko42_d2r10_sb_early_r12.par` (depth >= 3 blocks; **defaults.txt's sko42 recipe since Dec 2**),
  `sko49_d2r10_sb_r12.par`, `_r12g.par`, `tai50b_r12.par` (A/B arms). Measured [doc
  strong_branching_findings.md:8-19]: sko42 -10.2% CPU against rule 9; tai50b +9.5% CPU.

### Rule 5 and -1
- Rule 5 (learned branching, 2023) was removed Dec 3 2026; the reader refuses it. [code util.C:197; util.h:64]
- `BRANCH_FIXED` (-1): the line is given; set only by DNN strong branching. [code branch.C:1898-1903; bnb.C:947]

---

## 2. How a node picks its level (the thesis's gap-dependent strategies)

### 2.1 File layout [code util.C:108-240]
Line 1: symmetry-file flag (and path); line 2: max depth; line 3: number of levels N. Then N blocks; every block but
the last starts with Gap and Depth; each block has Rule, NFW1 (FW iterations for the bound), NFW2 (when the node
cannot fathom), NFW3 (lookahead), bound type, NUPDATE (parametric step), NBEST. The last block gets Gap = -1,
Depth = 1000. An optional `[settings]` section of `key = value` follows (settings.C:300-343). Per-block settings
(`[block k]`) are refused as "not supported yet".

### 2.2 Selection [code bnb.C:1071-1104]

    g = (v - max(node.bound, node.predicted_bound)) / (v - z0)
    i = 0
    while i < N-1 and g <= Gap[i]:    i++        # first block with g > Gap
    while i < N-1 and d > Depth[i]:   i++        # then first block with d <= Depth (Gap not re-tested)
    if d == 0: i = 0

- g is computed **before** the node's own bound, from what it inherited: its parent's b (which includes the
  parent's DNN/cut bound) and the parent's z + U_ij. [code bnb.C:1078, 1287]
- The level sets the node's bound type and FW budgets as well as its rule. [code bnb.C:1363-1395]
- The file comment "use this rule when gap is worse than" matches the code (g > Gap). The thesis's sentence
  (5609-5613) says "relative gap is less than or equal to the Gap entry"; its tables (5.4, 5.11) only make sense
  the code's way. The loops are the same in origin/master (latest/bnb.C:143-154). [code, doc]
- Where DNN strong branching fires it overrides the level's rule (section 3); the level still sets the bound.

### 2.3 The record runs' tables
Columns: Gap, Depth, Rule, NFW1, NFW2, NFW3, bound, NUPDATE, NBEST. Bound 1 = parametric QPB everywhere.
All read from `infra/phase1/recipes/*.par` [code]; which file a run used from `infra/phase1/runs/RUN/recipe.sh`
and `launches.tsv`, and the file at the run's commit from `git -C /home/user/qap show COMMIT:...` [code].

**T-A (four blocks):**

| Gap | Depth | Rule | NFW1 | NFW2 | NFW3 | NUPDATE | NBEST |
|---|---|---|---|---|---|---|---|
| 0.20 | 2 | 9 | 150 | 100 | 25 | 30 | 30 |
| 0.12 | 4 | 9 | 150 | 100 | 12 | 30 | 3 |
| 0.0 | 6 | 9 | 100 | 50 | 25 | 30 | 5 |
| last | | 9 (today) | 100 | 50 | 25 | 30 | 5 |

- **nug30** (`nug30.par`): T-A, `branch.xbar_lines` 1, DNN at depths 1-28, no sb. The **record of Nov 8** used
  `latest/PARAM/nug_deep_xbar9_all.par`: T-A with **rule 2 in the last block** and `dnn.depths = 1:7` (the two
  files differ only there; nug30.par's own comment says it "no longer gives the record's tree"). Runs nug30-a
  (`e0e1bc2c`, Nov 13) and nug30-c7a (`acf08a67`, Nov 14) predate the Nov 18 change. [code, doc nug30.sh]
- **tho40-261122** (`tho40c_sb.par`, identical at its commit `30b82149`): T-A, `branch.xbar_lines = 2`,
  `sb.depths = 0:1`, `sb.all = 0`, DNN at depths 0-38, `-s SYM/tho40t.sym`.
- **tai50b-261116** (`tai50b.par` at `749b36b2`): T-A with **rule 2 in the last block**; xbar_lines 1; no sb;
  `est.xbar = 1`, `est.xbar_mix = 0.3`; no symmetry file. Today's file has rule 9 there.
- **tai60b-261117** (`tai60b.par` at `316361fc`/`8df95737`): the same, **rule 2 in the last block**.

**T-B (sko42-261124, `sko42_d2r10_sb.par`; at its commit `f801ef08` the same but for `cut.damp1`, a bound setting
since retired):**

| Gap | Depth | Rule | NFW1 | NFW2 | NFW3 | NUPDATE | NBEST |
|---|---|---|---|---|---|---|---|
| 0.20 | 1 | 9 | 150 | 100 | 25 | 30 | 30 |
| 0.12 | 2 | 10 | 150 | 100 | 25 | 30 | 99 |
| 0.0 | 2 | 10 | 100 | 50 | 25 | 30 | 99 |
| 0.0 | 6 | 9 | 100 | 50 | 25 | 30 | 5 |
| last | | 9 | 100 | 50 | 25 | 30 | 5 |

`branch.la_exp = 32`, `sb.depths = 0:1`, `sb.all = 0`, xbar_lines 1, `-s SYM/sko42t.sym`. Depths 0-1 are decided by
strong branching, depth 2 by rule 10 on every line.
defaults.txt's sko42 recipe today is `sko42_d2r10_sb_early_r12.par` (run sko42-261202-r12): T-B with **rule 12** in
the last two blocks, `sb.early = 2`, `branch.xbar_lines = 2`.

**T-C (wil50-261126, `wil50_d2r10_g150xl2_sb.par`; sko49's `sko49_d2r10_sb.par` has the same table):**

| Gap | Depth | Rule | NFW1 | NFW2 | NFW3 | NUPDATE | NBEST |
|---|---|---|---|---|---|---|---|
| 0.20 | 1 | 9 | 150 | 100 | 25 | 30 | 30 |
| 0.12 | 1 | 9 | 150 | 100 | 12 | 30 | 3 |
| 0.12 | 2 | 10 | 150 | 100 | 25 | 30 | 99 |
| 0.12 | 4 | 9 | 150 | 100 | 12 | 30 | 3 |
| 0.0 | 1 | 9 | 100 | 50 | 25 | 30 | 5 |
| 0.0 | 2 | 10 | 100 | 50 | 25 | 30 | 99 |
| 0.0 | 6 | 9 | 100 | 50 | 25 | 30 | 5 |
| last | | 9 | 100 | 50 | 25 | 30 | 5 |

- wil50-261126: `branch.la_exp = 32`, `branch.xbar_lines = 2`, `sb.depths = 1:1` (sb.k 4, no `sb.all`, no
  `sb.early`), DNN at depths 1-48 (none at the root), `-s SYM/wil50t.sym`. So its root was branched by rule 9 under
  symmetry = rule 4 on rows with NBEST 30. [code + inferred]
- sko49 (`sko49_d2r10_sb.par`, defaults.txt's; only an estimate run, sko49-est-261204, so far): T-C,
  `branch.la_exp = 32`, `sb.depths = 0:1`, `sb.all = 0`, `sb.early = 2`, xbar_lines 1, DNN at depths 0-47.

Because of the two loops in 2.2, T-C reads: depth 1 -> blocks 1, 2 or 5 by gap (>0.20, 0.12-0.20, <=0.12);
depth 2 -> block 3 or 6; depths 3-4 -> block 4 (g > 0.12) or 7; depths 5-6 -> block 7; deeper -> last. [inferred
from the loops; the file's comments say the same]

---

## 3. DNN strong branching (`sb.*`), new Nov 22 2026; extended Dec 1

All in `dnn_strong_branch`, bnb.C:485-978; call site bnb.C:1762-1772.

**When it fires.** At a node that is about to branch, when all hold: `sb.depths = dmin:dmax` set and dmin <= d <=
dmax; the node's own DNN bound ran, did not fathom, and its state was kept (`dnn.depths` must cover `sb.depths` and
`dnn.warm = 1`, checked at startup); m >= 3; an incumbent exists; marginals of size m² exist; and, if `sb.gap` is
set, (v - β)/(v - z0) >= G for the node's depth, β the node's last DNN bound (the cut phase's best if a phase ran,
else the first solve's). Then it chooses the line **in place of the level's rule**. [code bnb.C:257-276, 491-496,
1766-1769]

**Candidates.** `take` = m if d <= `sb.all`, else min(`sb.k`, m). The first `take` rows, and (only where no
symmetry is left) the first `take` columns, in the order of `sb.shortlist`: `xbar` (default) σ descending; `udb`
the U_dB order of rule 12; `ycov`; `hybrid` (interleaved ycov/U_dB, ycov alone when the node's QPB gap exceeds 28%
of |cutoff|). A row's cells are the columns `branch()` would create children for (J). [code bnb.C:526-615, 762-769]

**Per child (cell (i,j)), computed once and shared by its row and column** [code bnb.C:647-759]:
- If z + U_ij >= v - δ (QPB drops it): shortfall 0, no solve.
- Else one DNN solve of the child's reduced QAP: at most `sb.iters` ADMM iterations, started exactly as the child's
  own first solve would be (from the node's final ADMM state: Z, and Y conditioned on x_ij = 1 with the default
  `dnn.warm_y = 2`), under the node's cut pool if it hands one on (`pool.on`), with the run's `dnn.*` ADMM settings,
  **no give-up rule and no cut phase**, stopping early if it certifies the cutoff.
- With `dnn.retry = 1`: a solve that ends unfathomed below z + U_ij (or with no certificate) is repeated without the
  pool, then cold, each with `sb.iters`; the best certified bound counts.
- Shortfall s_ij = 0 if fathomed, else max(0, (v - δ) - max(β_ij, z + U_ij, β, b)), β_ij the solve's bound.

**Score of a line** (least wins; ties to the larger shortlist priority, i.e. σ, then candidate order)
[code bnb.C:770-776, 793-812, 895-903]:
- default `sb.power = 0:8,1:1`: Σ over the line's cells of s_ij^P with P = 8 at the root and P = 1 at depth >= 1
  (the unit of s does not change the choice);
- `sb.exp = L > 0`: Σ (exp(L s_ij / g) - 1), g = max((v - δ) - max(β, b), 1e-9);
- `sb.exp = auto[:ε]` (ε default 0.10): the root L >= 0 of exp(-L) + Σ_{s_ij > 0} exp(-L (1 - min(s_ij/g, 1) + ε))
  = 1, by safeguarded Newton-bisection (`sb_char_root`, bnb.C:216-240); this is the "predict the smallest tree"
  score (a subtree's work taken as exponential in its root's shortfall). [doc strong_branching_findings.md:32-44]

**`sb.early`** (0 default; 1 or 2) [code bnb.C:814-894, 906-909]: candidates are taken in decreasing shortlist
priority (rows and columns mixed). Within a line, cells already known first, then by decreasing x̄_ij (1) or by
increasing U_ij, i.e. increasing predicted QPB bound (2). A line is abandoned as soon as its partial score strictly
exceeds the best complete line's score (for `auto`: once exp(-L*) + partial sum > 1 + 1e-12 at the best root L*);
its remaining children are not solved. Scores are sums of nonnegative terms, so the chosen line is the one a full
evaluation would choose [doc RUNNING.md:890-898; the code's comment says "exact"]. I did not verify exactness under
ties.

**`sb.screen = I:K`**: stage 1 at I iterations keeps the best K lines, stage 2 continues their unfathomed children
from the stage-1 ADMM state for `sb.iters` - I more. Only when there are >= 2K candidates. [code bnb.C:911-933]

**Reuse afterwards.**
- Default (`sb.reuse = 0`, every recipe): **nothing is reused**. The node branches on the chosen line through
  `branch()` (children created by the U test only); each child later runs its own QPB and its own full DNN first
  solve from the node's state. The 150-iteration states are discarded. [code bnb.C:947-950, 1794; doc
  RUNNING.md:899-904]
- `sb.reuse = 1`: a child of the chosen line that strong branching fathomed is not created; the others start with
  `bound` raised to the bound reached. States are still not handed on. [code bnb.C:935-946, 1800-1821]
- Within a process the child solves are memoised (`sb_done`), and with `QAP_SB_PROGRESS=file` across restarts.
  [code bnb.C:331-359, 671-680]

**Defaults**: `sb.depths` unset (off), `sb.k` 4, `sb.shortlist` xbar, `sb.all` -1, `sb.iters` 150, `sb.screen`
unset, `sb.power` 0:8,1:1, `sb.exp` unset, `sb.early` 0, `sb.reuse` 0, `sb.gap` unset. [code settings.C:84-94]

**Cost.** At most (2 k m - k²) x `sb.iters` iterations at dimension m - 1 a node [doc RUNNING.md:912-914]. Measured
[code: `infra/phase1/runs/*/results.txt`, lines "strong branch" and "Strong branching by level"]:

| run | sb nodes | child solves | iterations | sb CPU s | run CPU s | share |
|---|---|---|---|---|---|---|
| tho40-261122 | 1 + 12 | 480 + 2,736 | 478,570 | 70,421 | 24,460,549 | 0.29% |
| sko42-261124 | 1 + 12 | 504 + 3,086 | 512,764 | 110,891 | 1,176,912 | 9.4% |
| wil50-261126 | 15 (depth 1) | 4,080 | 548,621 | 365,729 | 108,423,880 | 0.34% |
| sko42-261202-r12 (`sb.early = 2`) | 1 + 12 | 213 + 2,133 | 341,213 | 75,279 | 1,003,329 | 7.5% |

The roots: 480 = 40 rows x 12 J1 columns (tho40, 12,266 CPU s), 504 = 42 x 12 (sko42, 17,452 CPU s; 7,314 with
`sb.early = 2`). The shares are my division. [inferred]

---

## 4. How the marginals enter rules 8/9/11/12, and `cut.xbar`, `est.xbar`

- Source: when the level's rule is 8, 9, 11 or 12 (or d is in `sb.depths`), the node's DNN solve keeps its final
  state; if the node is not fathomed and the state has size m, x̄ = Y_{0,1..m²} of the **first solve's final
  iterate** (after a retry: the last solve's). With `cut.xbar = 1` (default 0) and a cut phase that ran, ended
  unfathomed and handed on a pool (needs `pool.on`), x̄ is the **cut phase's** final iterate instead. ycov (rule 12)
  comes from the same Y. [code bnb.C:1480, 1689-1709]. Y is an ADMM iterate, not an optimal solution (dnn.h:243).
- Use: only the line scores σ_r, σ_c (sums of squares) as a shortlist ranking for rules 9/11 (top
  `branch.xbar_lines` a side) and as the whole choice for rule 8; rule 12 uses ycov, and x̄ only for its gate and its
  loose fallback. The marginals never enter a child's bound or the fathoming test.
- No marginals at a node (DNN did not run there: depth outside `dnn.depths` + `dnn.ext`, gap above `dnn.maxgap`, no
  incumbent; or the rule's level differs): the rules fall back as listed in section 1.
- Strong branching keeps its own copy (`sb_xbar`), so `sb.depths` does not change what the rules or the estimator
  see. [code bnb.C:1422, 1702]
- `est.xbar = a` (default 0; `est.xbar_mix` default 0.1) is **the estimator's, not a branching rule**: in a dive, at
  a node with marginals, child (i,j) is sampled with probability (1 - mix) x̄_ij^a / Σ + mix / kids instead of the
  QPB score of its predicted bound. [code bnb.C:1832-1874]. Set (1, 0.3) in tai50b*.par and tai60b.par only.
- `cut.xbar`: no recipe sets it; one experiment file (`experiments/wil50_feasibility/review_nov10/xbar/on.par`).

---

## 5. 2000 vs now, and what is unused

| | 2000 (thesis; origin/master) | now (cognac 851e1122) |
|---|---|---|
| Branching type | polytomic, row or column | the same |
| Rules | 1-4 (thesis Table 3.1) | 1-4, 6-12; DNN strong branching on top |
| Information used | U of QPB; child QPB bounds; U of the children | + B (eccentricity), DNN marginals x̄, DNN Y covariance, children's DNN bounds |
| Rule selection | (Gap, Depth) blocks, `pick_param` | the same code; + `sb.depths`/`sb.gap` override |
| Relative gap | (v - z)/(v - z0) | the same; z now includes inherited DNN/cut bounds |
| Lookahead child start | uniform X | parent's X restricted to the child |
| Lookahead candidates | NBEST by U sum, with the rank defect (rule 4 (e)) | ranks fixed (Oct 27 2026) |
| Line score | sums of bounds (rules 3, 4) | + exponential "size" scores (rules 10-12), shortfall powers / characteristic root (sb) |
| Weights | W = 0.5, constants | settings `branch.weighted`, `branch.weight`, same defaults |
| Child elimination | z + U_ij >= v - δ; symmetry J1/J2/J3 | the same; + optional `sb.reuse` |
| δ | compile-time 1.95 (0.95) | per instance from the data: 1.95 / 0.95 / 0 |
| Pop-time discard | on node.bound | on max(bound, predicted_bound) |
| Child order | index order; sorted by U_ij in the master-worker build (`reorder_children`) | index order only |
| Nug30 strategy | thesis Table 5.11: rule 4 to depth 7 (NBEST 30/30/5, NFW3 100/50/25), rule 2 below | T-A: rule 9 everywhere |

The `reorder_children` row is [code origin/master:latest/bnb.C:277-279, branch.C:2290-2336]; I did not check the
sort direction. The thesis's non-polytomic strategies (6.5.3) have no code (a commented-out `binary_branch` in
origin/master).

**Experimental, dead or unused by current recipes** [code for the recipes: a scan of every
`infra/phase1/recipes/*.par`; doc review_dec3/search.md:707-745 agrees]:
- Rules 1, 3, 6, 7, 8, 11: no recipe. Rule 4: only as a fallback. Rule 2: only `tho40-ship0/32.par`.
- `sb.shortlist` != xbar, `sb.exp`, `sb.screen`, `sb.reuse`, `sb.gap`, `sb.k`/`sb.iters`/`sb.power` away from their
  defaults: no recipe (tests only). RUNNING.md calls `sb.exp` "an experiment: no recipe sets it".
- `branch.weighted`, `branch.weight`: set by nothing. `cut.xbar`: no recipe.
- Rule 12 and `sb.early = 2`: in defaults.txt's sko42 recipe (and sko49's for sb.early) but in none of the runs of
  record of section 2.3; rule 12 lost on tai50b.
- `row_sum_with_sym` (branch.C:430-460) is defined and never called. [code: grep]
- Removed Dec 3 2026: rule 5, `reorder_children`, `use_J`/`STORE_J_MATRIX`. [doc review_dec3/search.md F1, F3, F5]

---

## 6. Not sure, or code and documents disagree

1. **Which rule the tai and nug30 records used.** The recipes today say rule 9 in the last block; the files at the
   runs' commits say rule 2. I compared the files, not the solver code at those commits; rule 9's code dates from
   Oct 31 / Nov 9, before all of them, but I did not diff `branch.C` commit by commit.
2. **origin/master is the 2023 upload**, not a 2000 snapshot. Whether the binary of the 2000 nug30 run had the
   candidate-rank defect is unknown; the thesis describes the intended rule.
3. **Rule selection wording.** Thesis 5609-5613 ("gap less than or equal to the Gap entry") against the code and the
   params files ("gap worse than"). Also the code does not test Gap and Depth jointly (2.2).
4. **Relative gap formula in the docs.** RUNNING.md:444 and util.h:91-94 say (opt - bnd)/opt; the code is
   (opt - bnd)/(opt - root). [code util.h:169-170]
5. **Rule 1 weight.** Thesis (3.2) is uncapped and in units of u; the code's is ((1-W)g + W)g with g capped at 1 and
   the denominator v - node.bound (DNN bound included today).
6. **Rule 4 multiplier.** Thesis |N| - 1; code |J'| = n (instance size) without symmetry.
7. **Rule 3.** The thesis zeroes non-candidate entries and sums z_ij; the code keeps U_ij there, re-weights, and
   replaces U_ij without a max (a candidate's U_ij can go down, which weakens the elimination test for it). The
   rows-only variant still starts children from the uniform X.
8. **Rule 9 under symmetry ignores the marginals** (rule 4 on rows). util.h:70-72 and RUNNING.md:505-507 describe
   rule 9 without that; RUNNING.md:533-535 mentions it for rule 11 "as for rule 9". util.h's rule 9 comment still
   says "the two rule-8 lines only" (true for xbar_lines = 1).
9. **Rule 12 under symmetry.** util.h:82-87 and RUNNING.md:548 say "U_dB use_best under symmetry or without DNN";
   the code under symmetry with ycov present uses the interleaved ycov/U_dB order with NBEST rows. Its "falls back
   to rule 9 (xl = 1)" is, under symmetry, rule 4 on rows.
10. **Rule 12's gate** is the node's own cheap-bound gap over |cutoff| (not the root's, not g of 2.2).
    strong_branching_findings.md:17 reasons from sko42's root gap of 11.5%; that covers every node only if no
    node's own QPB bound falls below the root's, which I did not check.
11. **RUNNING.md:446** (the rule list in the file-format block) omits rule 12. RUNNING.md:501-503 calls
    `nug_deep_xbar_all.par` (rule 8) "the nug30 record setting"; RUNNING.md:602 and nug30.sh name
    `nug_deep_xbar9_all.par` (rule 9).
12. **`branch.weighted`'s description** ("rules 1, 3 and 4") understates it: the weighted sums also rank the
    candidates of rules 7 and 10 and of every fallback to rule 4.
13. **Lookahead argmax over all lines** (rules 3, 4, 7, 9): non-candidate lines compete with partial sums. With
    positive bounds a candidate always wins; if z + U_ij were negative (the ste36 recipes' comment says QPB is
    negative at their roots; they use GLB) a non-candidate line could win. [inferred, not tested]
14. **`qpbnd2`** as "non-parametric QPB with a fixed dual basis": inferred, not read.
15. **`sb.early` exactness** under exact ties and the sb scores' rounding: taken from the docs.
16. **Costs in section 3** are whole-run totals from results.txt; the shares are my arithmetic.
17. The wil50-261126 and sko42-261124 files at their commits also set `cut.damp1 = 0.3` (a cut-phase setting,
    retired Dec 3); today's solver would refuse that key, so today's file is not byte-for-byte what ran.
