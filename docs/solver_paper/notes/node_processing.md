# Node processing and search organisation in the QAP solver (for the solver paper)

Source tree: `/home/user/cognac` at 851e1122 (main). All paths below are relative to it unless they
start with `thesis` (`/home/user/qap/docs/sources/nb_thesis.txt`, line numbers of the text file) or
`2000:` (`git -C /home/user/qap show origin/master:latest/FILE`; the 2000 code is under `latest/` on
that branch, not `src/`, which holds only MESCHACH).

Marks: **[code]** read in the source at the line given; **[doc]** stated by a document, not re-derived;
**[inferred]** my deduction from code plus recipes; **[m]** measured, **[e]** estimated, as the source
marks them. Nothing was built or run for this report (no `latest/bnbdrv` binary exists in the checkout;
the settings table quoted is RUNNING.md's copy, which `make test` checks against the binary [doc
RUNNING.md:154-155]).

---

## 1. What happens at a node

### 1.1 Pseudo-code [code, `latest/bnb.C:1222-1961` unless another file is named]

```
loop while the stack is not empty:
  (a) between nodes: stop request / -t limit -> write state, stop (1226-1237);
      -k checkpoint (1238-1250); -U incumbent file re-read every 50 nodes or on SIGUSR2 (1252-1258)
  (b) node = pop(stack)                       LIFO: list_head_insert / list_head_remove (2049-2071)
      if depth > max_depth (-d): set aside, continue (1264-1269)
  (c) if max(node.bound, node.predicted_bound) > inc - DELTA:           outcome P ("popped") (1277-1283)
          discard, continue
  (d) level = pick_param(node, root QPB bound, inc)                     (1287; 1071-1104)
          rel_gap = relative gap of max(inherited bound, predicted bound) against (inc, root bound);
          skip levels while rel_gap <= level.gap; then skip levels while depth > level.depth;
          the root always takes level 0
  (e) if all assigned: evaluate, s->update, continue                    (1329-1335)
      if n - nfix <= 3: enumerate the <= 6 completions, s->update, continue   outcome E (1339-1344)
  (f) reduce the QAP to the m = n - nfix free facilities/locations      (1351-1355)
  (g) QPB (the level's bound type; every record recipe uses 1 = parametric):
          X0 = parent's Frank-Wolfe point with the fixed row and column removed, else uniform
               (init_X_warm, 1118-1126)
          FW with cutoff inc - DELTA: at most NFW1 iterations; S,T (the dual basis) updated every
          NUPDATE iterations; the last 5 iterations ("accurate") give the bound and U;
          stops as FATHOM as soon as the lower bound passes the cutoff, as NO_FATHOM once the FW
          upper bound is below the cutoff and NFW2 iterations are done
          (qpbnd.C:526-644, accurate_ier = 5 at qpbnd.C:18; fw.C:367-397)
          the bound returned is the best (bound, U) pair over all iterations (qpbnd.C:620-644)
      node.bound = max(QPB, inherited bound, predicted bound)           (1404)
  (h) DNN first solve, if  node.bound <= inc - DELTA  and m >= 2  and a real incumbent exists
          and depth >= dmin and (depth <= dmax or the parent's dnn_ext counter > 0)       (1436-1437)
          and (inc - node.bound)/(inc - root QPB bound) <= dnn.maxgap                     (1439-1440):
        start = parent's ADMM state mapped to the child (Z; with dnn.warm_y > 0 also Y) if dnn.warm
                and the node differs from that parent by one assignment          (1487-1497)
        pool  = parent's cut pool remapped to the node, if pool.on               (1519-1522)
        r = pooled solve (pool frozen into the objective) if a pool was inherited and >= 1 cut
            survives the remap, else the plain solve; cutoff inc - DELTA         (1524-1532)
        [dnn.retry] if r is unfathomed and r.lb < node.bound - 0.01 max(1,|inc|):
              pooled -> solve again without the pool (same warm start);            (1546-1555)
              still so, with a warm start -> solve cold                            (1559-1570)
        node.bound = max(node.bound, r.lb); fathomed -> outcome D                 (1579-1580)
  (i) cut phase, if not fathomed and cut.zone > 0 and depth <= cut.maxdepth and r.lb finite and
          (inc - DELTA) - r.lb <= cut.zone * max(1, |inc|)                         (1581-1582):
        one CP-ADMM solve from the first solve's state (dnn_cut_cp, dnncut.C:1019-1155)
        node.bound = max(node.bound, phase best); fathomed -> outcome C           (1686-1687)
        if pool.on and not fathomed and the phase exports a pool: the children get that pool AND
        start from the phase's final state instead of the first solve's          (1680-1683, 1712)
      else if a pool was inherited and no phase ran: hand the remapped inherited pool on (1710-1711)
  (j) if node.bound <= inc - DELTA and not DNN/cut fathomed:                      (1750)
        [strong branching, sb.*, may choose the line: other agent's subject]     (1766-1769)
        warm = {parent assignment, FW point X, DNN state, dnn_ext counter, pool}  (1775-1788)
        branch(): choose the line; for each cell (i,j) of it (restricted to the symmetry set J3
          when a row is chosen) create child (i,j) only if
                QPB bound + U_ij < inc - DELTA_BRANCH                              (branch.C:2077, 2099)
          child.bound = node.bound (all bounds so far), child.predicted_bound = QPB + U_ij
        [sb.reuse: drop children strong branching already fathomed]               (1800-1821)
        push the children in creation order                                       (1921-1923)
        outcome B
      else outcome Q (QPB or inherited/predicted bound), D or C                   (1929)
```

Notes on the pseudo-code:

- **U and child elimination use the QPB value only.** `branch()` is given `bound + qpbp->lapU`, the raw QPB
  bound of this node (not `node.bound`), because `bound + U_ij` is valid only with the QPB value and its
  own U (comment at bnb.C:1408-1415; call at 1794). `compute_lapU` is false in `bnb()` (bnb.C:1208-1209),
  so the added term is 0 [code]. The DNN bound therefore fathoms nodes and raises inherited bounds, but
  never eliminates an individual child [code]. `DNNParams::child_bounds` (certified per-child bounds from
  the DNN certificate, dnn.h:197-198, 236-241) and `DNNParams::elim` (telling the DNN which assignments U
  eliminated, dnn.h:186-191) exist but are referenced nowhere in bnb.C or estimate.C (grep) [code].
- **pick_param sees the DNN bound of the parent**: a child's inherited `bound` is the parent's best bound
  (QPB, DNN, cut), so the level that fixes NFW1/NFW2/NFW3 and the branching rule is chosen from a stronger
  number than in 2000 (comment bnb.C:1412-1414) [code].
- **The fathom tests are all `> inc - DELTA`** (popped test 1277, FW cutoff via `cutoff_slack = DELTA`
  1361, DNN/cut cutoff `inc - DELTA` 1528/1532/1678, final test 1750) [code].
- The DNN bound is skipped until a real incumbent exists (`inc < 1e99`, 1436) [code].
- `m >= 2` is the code's condition, and recipe comments say "the DNN bound at every depth with two
  facilities left"; but nodes with 3 or fewer free facilities are enumerated at step (e) before any bound,
  so the DNN bound actually runs only for m >= 4 [code 1339-1344 vs 1436; inferred].

### 1.2 QPB at a node: iterations and the strategy by gap and depth

- The params file's positional blocks are the 2000 "branching strategy" (thesis §3.7, lines 5488-5531):
  per level a gap threshold, a depth, the rule, NFW1 (`maxier_bnd`), NFW2 (`maxier_nofathom`), NFW3
  (`maxier_br`, FW iterations for prospective child bounds), the bound type, NUPDATE (`param_step`) and
  NBEST (RUNNING.md:434-453; struct at util.h:95-112) [code/doc].
- Level choice: bnb.C:1082-1083. A level is used when the node's relative gap is *worse than* (greater
  than) its threshold and the depth is at most its depth; the last level takes the rest [code]. The second
  loop does not re-test the gap [code].
- Termination of FW (fw.C:367-420): FATHOM when the running lower bound passes the cutoff; NO_FATHOM when
  the FW upper bound (the QP objective at the iterate) is below the cutoff and at least NFW2 iterations are
  done; also when the bounds meet or the step is zero [code]. This is thesis §3.7's rule "terminate on
  iteration k if z_k > v, or v_k < v and k >= NFW2, or k = NFW1" (thesis 5515-5531).
- Record recipes: every level is bound type 1 (parametric QPB), NUPDATE 30; NFW1/NFW2 are 150/100 for
  the levels with gap above 0.12 (depth <= 2 or <= 4) and 100/50 elsewhere; NFW3 25 or 12
  (`infra/phase1/recipes/*.par`, positional blocks) [code]. The gap/depth thresholds (0.20 through depth
  2 or 1, 0.12 through depth 4, the rest through depth 6, then the bottom block) are in the table of
  section 3.
- Differences from 2000 in QPB's use [code]: (i) the FW start is the parent's X, not the uniform matrix
  (bnb.C:1118-1126, 1376; 2000: `init_X(X,m)` at 2000:bnb.C QP_BND_PARAM case); the X travels with the node
  and in state files (assign.h:36-48); (ii) the bound returned is the best over all S,T phases
  (qpbnd.C:626-638); (iii) FW may stop at `inc - DELTA` instead of `inc` (qpbnd.h:33-34); (iv) several
  validity fixes: the bound is paired with the U of its own iteration (fw.C:390-394), the FW upper bound
  formula with a linear term (fw.C:344-349).

### 1.3 When the DNN bound is computed

- `dnn.depths = dmin:dmax` (unset: no DNN bound), `dnn.maxgap` (relative gap at most this; 1 in every
  recipe, i.e. no gate), `dnn.ext` (RUNNING.md:160-165; bnb.C:1425-1440) [code].
- `dnn.ext = k`: below dmax, a node whose parent's DNN bound ran and did not fathom still gets the DNN
  bound, k levels down from a miss at dmax, one fewer per level (bnb.C:1785-1787); the counter travels in
  the warm start and in state files (assign.h:60-63). Reason: without it a last-level miss hands its whole
  subtree to QPB alone: 580,000 QPB-only nodes under two depth-7 misses in the laptop nug30 run [m]
  (bnb.C:1425-1430; RUNNING.md:614-618).
- In every record recipe `dnn.depths` covers every depth down to n - 2 (since Nov 14), so `dnn.ext = 20`
  is set but never acts [inferred from bnb.C:1437 and the recipes; the recipes' own comments say the
  old ranges with ext 20 "reached the same nodes down to" 20 levels below dmax, e.g.
  `infra/phase1/recipes/tho40c_sb.par` comment before `dnn.depths`].
- Every node first gets QPB; only nodes that `node.bound` does not already fathom get the DNN bound
  (bnb.C:1434-1436) [code].

### 1.4 The first solve and its give-up rule

- ADMM limits: `max_iter = 4000`, certificate every `check_every = 10` iterations, convergence tolerance
  1e-5 (DNNParams defaults dnn.C:227-254; bnb.C does not override them) [code].
- Outcomes (dnn.C:2074-2114): FATHOMED (certified best > cutoff, tested at every check), CONVERGED,
  HOPELESS (give-up), ITER_LIMIT [code].
- **Give-up rule** (`dnn.giveup = H`, 0 = never; dnn.C:2079-2114) [code]. At each regular check at
  iteration >= H, with b(t) the running best certified bound (under `dnn.lazycert` the polyhedral estimate
  of checks that skipped the rigorous test), W = 50 iterations (5 checks):
  `d1 = b(t) - b(t-50)`, `d2 = b(t-50) - b(t-100)`, `r = min(d1/d2, 0.95)` (0.95 if d2 <= 0 < d1, 0 if
  d1 <= 0); the node is HOPELESS when `b(t) + 5 d1 r/(1-r) < cutoff`: five times the geometric tail of the
  recent gains does not reach the cutoff. It needs 100 iterations of history plus the current check, so
  the earliest give-up is at iteration 110 whatever H <= 110 says [code: `h > 2*win`; doc
  `experiments/bound_lab/tho40_search/README.md:581-583`].
- `dnn.giveup_warm = Hw`: a warm-started solve uses Hw in place of H (dnn.C:1693-1696); only when a
  give-up rule is active, and never in the cut phase (which sets `hopeless_after = 0`,
  dnncut.C:1090) [code]. "Early entry" in the experiments = `dnn.giveup_warm = 100` with `dnn.gu_zone = 0`.
- `dnn.gu_zone = z`: a give-up decided while the running best is within `z * max(1,|cutoff|)` of the
  cutoff is deferred once: 100 more iterations (`hopeless_delay`), during which the rule is not consulted,
  and the node gives up only if the rule fires again (dnn.C:2099-2108; dnn.h:170-176) [code]. From J.-P.
  Goux's nug30 solver ("D6") [doc RUNNING.md:698-702].
- `dnn.gap_ratio` (alternative rule: gap to the cutoff shrank by less than this factor over 50
  iterations; dnn.C:2087-2092): in the code, set by no record recipe [code; inferred].
- `dnn.cross = n` (dnn.C:1636-1649, 2037-2071): between two regular checks, when the running best is below
  the cutoff and rising, predict the crossing iteration from the last gain per iteration, decayed by the
  ratio of the last two gains (clamped to [0.3, 1]; 0.5 with two points only), and certify once more there
  if that is before the next regular check; at most n extra certificates per interval. An extra check
  tests the fathom only: the give-up rule sees the regular checks alone, so with it "a node can only fathom
  earlier, never decide anything else differently" (dnn.C:1641-1642) [code]. `dnn.cross_first = k`: one
  more certificate at iteration k of a warm call (wil50 only).
- A pooled first solve (step h) is the same solve with the inherited cuts frozen into the objective at
  their multipliers (`L_add`, dnncut.C:971-1002); same iteration limit and give-up rule [code].

### 1.5 The cut phase: every rule that starts and stops it

**Start** (bnb.C:1581-1582) [code]: the first solve did not fathom; `cut.zone > 0`; depth <=
`cut.maxdepth` (default 2^30, i.e. no limit); the first solve left a state of the node's size and a finite
certified value; and the first solve's bound is within the zone:
`(inc - DELTA) - first_lb <= cut.zone x max(1, |inc|)`. The test uses the first solve's own value (after
a retry, the retried solve's), not `node.bound`.
The phase then separates `cut.k` (default 1000) regional triangles on the first solve's Y, adds them to the
remapped inherited pool, and if there is no cut at all does no solve (dnncut.C:1047-1071).

**The solve** (dnncut.C:1019-1155) [code]: one CP-ADMM run (cuts projected in the Y-step by Dykstra,
`cut.cp_sweeps = S:P` sweeps and passes per iteration), `cut.cp = k:K`: K new triangles separated every k
iterations on its own iterate; warm from the first solve's Z, and from its Y too with `cut.warmy = 1`
("same-node continuation"); inherited cuts start at their inherited multipliers. Certified at every
check, so it stops as FATHOMED as soon as the certified value passes the cutoff.

**Stop**, in the order the code tests them at each regular check (dnn.C:2074-2075; `CutProjector::stop`,
dnncut.C:862-894) [code]:

1. fathomed (certified best > cutoff);
2. `cut.giveup = T:G,...` (only at depth >= `cut.giveup_depth`, bnb.C:1624): from iteration T the phase
   stops when its gap to the cutoff is still above G (objective units). `T:0` is in effect an iteration
   limit T for every phase that has not fathomed;
3. `cut.handover` if set (it *replaces* the stall rule: the function returns before the stall test,
   dnncut.C:870-888);
4. otherwise the stall rule, `cut.stall = S` (0 = off): after W = S x `cut.iters` iterations, stop when
   `cutoff - best > 3 x (best(t) - best(t - W))`; the factor 3 is not a setting (dnncut.C:22, 889-892);
5. ADMM convergence (tolerance 1e-5), and the iteration limit `cut.cp_iters`, or when that is 0
   `cut.rounds x cut.iters + cut.freeze` (dnncut.C:1089). The phase never uses the first solve's give-up
   rule (dnncut.C:1090).

`cut.rounds`, `cut.iters` and `cut.freeze` are names kept from the phase's earlier form (rounds of solves
with a Polyak step, removed Dec 3 2026); in the CP form they only make the iteration limit and the stall
window (bnb.C:1610-1616; RUNNING.md:187-191, 712-717) [code/doc]. So `cut.freeze = 1000` with 12 x 200
gives a limit of 3,400 iterations (the "3,400 limit" of `experiments/bound_lab/tho40_search/README.md:27`).

**`cut.handover = N0:A:B[:PHI[:W[:P[:KAPPA]]]]`** (parse and defaults bnb.C:1636-1646: PHI 1.5, W 200, P 2,
KAPPA 0; rule dnncut.C:870-888; `ho_kids = m`, `ho_unit = 0.001 max(1,|cutoff|)` at dnncut.C:1085) [code]:

- `gap` = cutoff - running best (never below the first solve's bound); `g = gap / (0.1% of |cutoff|)`;
- `rate` = gain of the running best over the last W iterations, per iteration;
- `C(g) = m x (N0 + A g + B g^P)`: the modelled cost, in ADMM iterations, of handing the node over to its
  m children when the parent stops g units short (N0 = iterations per child when the parent ends at the
  cutoff; A, B, P the growth with the gap left);
- the phase stops when (i) `PHI x gap / rate > C(g)`: finishing at the present rate, inflated by PHI for
  the rate's decay, costs more iterations than the children would; and, if KAPPA > 0, also
  (ii) `rate x dC/dgap < KAPPA`: one more phase iteration no longer saves KAPPA child iterations;
- guards: never before iteration max(W, 200); never before the running best has been moving for W
  iterations (a phase at a new penalty starts flat); a phase whose best has not moved at all by iteration
  400 is handed over.
- Origin of the form: `experiments/bound_lab/tho40_search/README.md` "The stop rule" (502-587) and "With
  the faster phase" (740-826). N0 = 20 is measured (19.1, 20.5, 20.6 iterations per child when the parent
  ends at the cutoff [m], ibid. 520-523); the cubic `20 + 0.22 g^3` is a refit on 29 hand-overs, "within
  16% of every hand-over run under the second study's settings" [m], and condition (ii) was added because
  "with an honest C, condition (i) alone is too impatient far from the cutoff" (ibid. 770-822).

**Which ADMM penalty the phase runs at** (`dnn.beta_sched`, dnn.C:1499-1561, 1703-1712) [code]: base
penalty `dnn.beta x m/3`. `two,f=F,t=T`: cold solves run at F x base until the first full
eigendecomposition at or after iteration T. `w=FW`: warm-started first solves run at FW x base throughout.
`wc=FC`: the cut phase's solve runs at FC x base (unset: w). A pooled child's first solve is a child and
takes w. `cut.cp_wc_gap = G`: a phase that starts within G objective units of the cutoff keeps w instead
of wc, because the change of penalty costs the first 30-150 iterations, most of a near miss's phase
(dnncut.C:1093-1096). `cut.cp_wc_deficit` (wc only when the first solve's primal value is at least this
fraction of |cutoff| below its bound; dnncut.C:1097-1102): in the code, in no recipe.

**`cut.cp_extrap = E:GAMMA[:GUARD[:MODE]]`** (dnn.h:199-204): every E iterations the state is extrapolated
along its own trajectory by GAMMA times its change over the last E/2 (MODE 1 cut multipliers, 2 with Z,
3 with Z and Y); if the certified value GUARD iterations later is below the value before the jump, the
state is restored and GAMMA halved. Any nonnegative multiplier certifies, so this moves the iteration,
not validity [code comment dnn.h:118-121]. wil50 only.

**`cut.equip`** is not a current setting: it was a key of the removed rounds form and is now an error
(`latest/settings.C:164`; RUNNING.md:712-714) [code]. The idea it named ("a phase that cannot fathom still
equips the subtree with a pool") lives on in `cut.giveup_depth` ("so that the phases above D run on to
equip their subtrees", bnb.C:1623) and in the hand-over rule's condition (ii).

**`dnn.retry = 1`** (bnb.C:1533-1570) [code]: a first solve that ends unfathomed more than 1% of
|incumbent| below the bound the node inherited has failed (a frozen pool, or a parent state, that no longer
fits the child: certified values of -3e11 or no certificate at all). It is solved again without the pool,
and if that fails too (or there was no pool) cold. The failed solves' iterations and CPU stay in the
counts; the DNN trace records `retry S rlb X`. Why it matters: such a node is outside the zone, gets no
phase and hands the failed state and pool to its children (`experiments/bound_lab/tai_solves/README.md`
section 5).

### 1.6 Warm starts

- QPB: the parent's FW point (section 1.2).
- DNN first solve (`dnn.warm = 1`): the parent's final multiplier Z mapped to the child
  (`dnn_warm_child`, dnn.h:254-262), rescaled to the child's objective scale (dnn.C:1667-1676).
  `dnn.warm_y`: 0 Z only; 1 also the parent's final Y restricted to the child's indices; 2 (every recipe)
  that Y conditioned on the new assignment x_ij = 1 (row 0 from the parent's row (ij) over x_ij,
  off-diagonals rescaled so that diag(Y) = row 0) (dnn.h:258-262; bnb.C:1483-1497) [code].
- The parent state a child starts from is the cut phase's final state when the parent handed on a pool,
  else the first solve's (bnb.C:1680-1683, 1712) [code].
- The warm start changes only where the ADMM starts; certificates are computed as usual (dnn.h:256-257).
- Penalty for warm solves: `w` of `dnn.beta_sched` (0.36 in the nug30/tho40/tai recipes on base 0.21;
  0.25 in the sko/wil recipes on base 0.3).
- Cut phase: from the first solve's Z; with `cut.warmy = 1` also its Y (bnb.C:1618-1620).

### 1.7 Pool inheritance (`pool.on = 1`)

[code: bnb.C:1498-1532, 1649-1653, 1680-1684, 1710-1712; dnncut.C:171-209, 971-1002, 1122-1145]

- What is handed on: the cuts with a positive multiplier in the solve the children start from, at those
  multipliers, in original indices, with that solve's state. A phase that did not itself inherit hands on a
  pool only if its solve beat the uncut bound (dnncut.C:1126). A fathomed node hands on nothing.
- At the child (`remap_pool`): each region is restricted to the child's free elements; a region that
  becomes empty or full is dropped with its cuts; a triangle with a newly fixed member is dropped; a cut
  with multiplier 0 is dropped. The DNN trace records `kept` and `dropped` per node (bnb.C:1718-1720).
  Validity: a regional triangle is valid for any region and members, so a remap can weaken a cut, never
  invalidate it [doc `experiments/wil50_feasibility/pool_search/README.md`, "Implementation"].
- The child's first solve runs with the kept cuts frozen in the objective (`dnn_pool_bound`); if none is
  kept it is a plain solve. If the child's phase runs it starts from the pool at its multipliers plus the
  newly separated cuts and hands on its own pool; without a phase the child hands the remapped inherited
  pool on.
- The pool travels in state files always (version 5); the DNN state only with `ship.bits` (assign.h:65-71).

### 1.8 What is stored with a node for its children

`WarmStart` (assign.h:36-78), one reference-counted object shared by the children [code]:
the parent's assignment; its FW point X (m x m); its final DNN state (`DNNWarm`: m, scale, Z and Y, each
(m^2+1)^2 doubles; dnn.h:245-252) when the DNN bound ran and missed; the `dnn_ext` counter; the cut pool
(one text token); and `dnn_ref`, the state's file in a parent-state store. Each child itself carries
depth, the inherited bound, the predicted bound, p, and the order of its fixes (state.h node line).

- `ship.bits` (RUNNING.md:180, 268-278): whether the DNN state goes into state files: 0 no (a restored
  node starts its ADMM cold, "which costs iterations but nothing else"), 16 bf16, 32 fp32 upper triangles,
  64 the exact doubles of the whole matrices (a stopped and resumed search is then the same search node
  for node, `make shipcheck`). Record recipes: 64 for nug30, 32 for the others.
- **Parent-state store** (`docs/parent_state_store.md`; RUNNING.md:280-290; state version 9): at m = 40 a
  shipped state is about 10 MB of text and every file that mentions the parent would carry it; with
  `QAP_DNN_WARM_DIR=DIR` each parent's state is written once to `DIR/<FNV-1a 64 of the token>.dnn` and the
  state file holds `@path`. A missing file is an error for the solver, never a silent cold start; in the
  coordinator a parent the store has lost costs those nodes a cold start, not the unit
  (`docs/parent_state_store.md:22-24`). The coordinator's store (`coord/warm.py`) dates from Nov 14, after
  tho40-a (ship.bits = 64, 55 MB per parent token) filled a 32 GB disk in 30 minutes (ibid. 15-18) [doc].

### 1.9 Bottom of the tree

A node with at most three free facilities is not bounded: its (at most six) completions are evaluated in
lexicographic order of the locations and the first minimum kept (`solveSmallQAP`, bnb.C:1002-1022,
1339-1344); a full permutation is evaluated directly (1329-1335). Same rule as 2000's `solveSize3QAP`
(thesis 5683-5685; `docs/review_dec3.md` B8: "the same six permutations in the same order, the first
minimum kept by a strict <"). There is no primal heuristic anywhere in the search (thesis §3.4, lines
4798-4810: "we have chosen not to implement a heuristic step"; the `-h` heuristic flag was removed Dec 3,
RUNNING.md:75-77): an incumbent improves only at an enumerated leaf or through `-U`.

---

## 2. Search order, incumbent, symmetry, tolerance, state

**Order** [code]. Depth-first on a LIFO linked list (bnb.C:2049-2071), as in 2000 (thesis §3.3, lines
4747-4757: LIFO "minimize[s] the size of the queue ... efficient and very simply coded"). Children are
created in increasing index of the branching line's cells (locations for a row, facilities for a column;
branch.C:2062-2110) and pushed in that order (bnb.C:1921-1923), so they are *explored in decreasing index*.
They are not sorted by bound [code]. In a distributed run the order across workers is the coordinator's
(a frontier pass, then units that are state files; `coord/README.md`); with a fixed incumbent "the totals
equal a serial run's exactly" (`coord/README.md:226`) [doc].

**Incumbent** [code unless marked].
- Start: `-u X`, rounded up to an attainable value (even, or integer) when it is not one
  (driver.C:578-591), because the tolerance assumes the incumbent is attained.
- The record runs start from the best known value plus one step of the objective grid: + 2 where every
  objective value is even (tho40, sko42, sko49, wil50, nug30), + 1 otherwise (tai50b, tai60b), decided by
  the solver's own test (`infra/phase1/objstep.py`; `/home/user/qap/CLAUDE.md`) [doc]. Cutoff = best known
  + 0.05. The run therefore has to find the best known solution itself and prove nothing is better; the
  2000 nug30 solve was given the optimum + 2 in the same way
  (`experiments/tho40b_analysis/path_check/README.md:3-9`). The extra tree this costs was put at about
  0.1% for tho40 [e] (ibid., "The bound along the path").
- Adoption: `QAPSolution::update` takes any strictly smaller value from an enumerated leaf
  (solution.C:46-58). Open nodes are not swept; each is tested when popped, against the incumbent of that
  moment, with both its inherited and its predicted bound (bnb.C:1271-1283; outcome P, counted separately
  in "Fathoms by cause", RUNNING.md:397-411).
- `-U FILE` (bnb.C:27-68, 1252-1258): an incumbent published elsewhere, `obj [perm]`, re-read every 50
  nodes and on SIGUSR2, adopted when lower; a value without a permutation is accepted ("any attained
  objective is a safe cutoff at any time"), a partial or invalid permutation makes the file ignored. The
  coordinator's workers pass a better published incumbent this way (`coord/README.md:105-112`), and the
  coordinator recomputes an incumbent's objective from the original data before publishing it
  (`coord/README.md:136-140`) [doc].
- On a resume an explicit `-u` below the saved incumbent wins (driver.C:627-629).

**Symmetry** [code branch.C:160-248, 1800-1865; thesis §3.6, lines 5407-5486]. The 2000 scheme, unchanged:
a file gives J1 (the locations to consider at the root) and pairs (J2, J3) ("if all assigned locations are
in J2, only children for locations in J3 are needed"); `determine_J3` applies J1 at depth 0, else the
first pair with `nfix <= |J2|` whose J2 contains every assigned location, else all locations. It applies
to row branching only; while symmetry remains the node branches on a row (thesis 5475-5483). New since
2000: the reader validates every count and entry and stops the run on a malformed file (a wrong
`nug22.sym` had made "a wrong proof", branch.C:179-185). The grid instances are run on transposed data
files (`tho40t.dat`, `sko42t.dat`, `sko49t.dat`, `wil50t.dat`) with `SYM/<name>t.sym`, so that the grid is
the second matrix and its symmetry is a symmetry of locations
(`experiments/tho40b_analysis/path_check/README.md`; `infra/phase1/runs/wil50-261126/readout.md`:
"wil50t.dat -s SYM/wil50t.sym") [doc]. tai50b and tai60b have no symmetry file
(`infra/phase1/recipes/tai50b.par` comment).

**Fathoming tolerance** [code qap.C:143-170; util.h:25-31]. A node is fathomed when its bound exceeds
`inc - DELTA`. DELTA = 1.95 when every objective value is provably an even integer (integer data, A and B
symmetric, every a_ii b_kk even, C and the shift even), 0.95 for other integer data, 0 otherwise; computed
from the original data before symmetrising, and only when sums stay below 2^53. `DELTA_BRANCH` (child
elimination) is the same value. In 2000 it was a compile-time 1.95 (`SOLUTION_IS_EVEN`, 2000:util.h:31-38;
thesis 5671-5679: Delta = 2 - eps for even values), "which cut off optima on instances with odd objective
values, e.g. the tai..b family" (util.h:27-29).

**State files and resumption** [code state.h:1-66; doc RUNNING.md:250-290]. A plain-text state
(`QAP-STATE` 9, or 10 once strong branching has chosen a line) holds the open nodes in stack order, the
incumbent with its permutation, the root bound, every statistic (including the per-level DNN, cut-phase and
fathom-cause counts), the warm starts, and the settings record. Doubles have 17 digits, "so a resumed
search makes the same decisions bit for bit" for QPB (`tests/resume_test.py`), and for the DNN search with
`ship.bits = 64` (`make shipcheck`). Written at `-k` checkpoints, on `-t` or SIGUSR1 (always between
nodes, "so a saved stack never loses a node", bnb.C:1224-1225) and at the end (with `-d D`: the frontier at
depth D). `-r` refuses a file whose settings hash differs (every policy key, defaults included, and the
params file's bytes) unless `--allow-settings-change` (RUNNING.md:139-144). `-F i:j,...` starts at a node;
the root QPB bound is then computed first because the relative gaps are measured against it
(driver.C:636-656).

---

## 3. The zone and the policy constants; values in the record recipes

**"Zone"** has two meanings in the code and documents:

- **The cut zone** (`cut.zone`): the shortfall of the first solve (cutoff less its certified bound), as a
  fraction of |incumbent|, within which a DNN miss gets a cut phase before it branches. In objective units:
  tho40 0.06 x 240,518 = 14,431 ("within 14,400", `experiments/bound_lab/README.md` section 2); sko42
  0.025 = 395; sko49 0.028 = 655; wil50 0.012 = 586; tai50b/tai60b 1 = every miss; nug30 none. A wide zone
  means phases at nodes that cannot be fathomed by them: their purpose is the pool they hand down ("the
  equip phase", `experiments/wil50_feasibility/pipeline_ab/README.md:11`).
- **The give-up zone** (`dnn.gu_zone`): fraction of |cutoff| within which a give-up waits 100 iterations
  for confirmation (section 1.4).

**Meaning of each constant**: sections 1.3-1.7; one-line definitions with defaults and ranges are the
table RUNNING.md:158-248.

**Recipes read**: `infra/phase1/recipes/nug30.par`; `tho40c_sb.par` (run tho40-261122,
`docs/next_runs.md:98-106`); `sko42_d2r10_sb.par` (run sko42-261124, ibid. 70-76);
`sko49_d2r10_sb.par` (no run of record yet: an estimate run and a tuning run are planned,
`docs/next_runs.md:8-68`); `wil50_d2r10_g150xl2_sb.par` (run wil50-261126:
`infra/phase1/runs/wil50-261126/recipe.sh:5` and `readout.md`); `tai50b.par` (tai50b-261116);
`tai60b.par` (tai60b-261117). Values not set in a file are the defaults of RUNNING.md's table.
Note: `infra/phase1/recipes/defaults.txt` names newer next-run files for tho40 (`tho40c.par`) and sko42
(`sko42_d2r10_sb_early_r12.par`); the table below is the files the task named.

| setting | nug30 | tho40c_sb | sko42_d2r10_sb | sko49_d2r10_sb | wil50 (..g150xl2_sb) | tai50b | tai60b |
|---|---|---|---|---|---|---|---|
| QPB levels (gap > , depth <= : NFW1/NFW2/NFW3) | 0.20,2: 150/100/25; 0.12,4: 150/100/12; 0,6: 100/50/25; rest 100/50/25 | as nug30 | 0.20,1: 150/100/25; 0.12,2: 150/100/25; 0,2: 100/50/25; 0,6: 100/50/25; rest 100/50/25 | 8 levels, same budgets (150/100 above gap 0.12 through depth 4, 100/50 below) | as sko49 | as nug30 | as nug30 |
| `dnn.depths` | 1:28 | 0:38 | 0:40 | 0:47 | 1:48 | 0:48 | 0:58 |
| `dnn.maxgap`, `dnn.ext` | 1, 20 | 1, 20 | 1, 20 | 1, 20 | 1, 20 | 1, 20 | 1, 20 |
| `dnn.giveup` | 200 | 200 | 300 | 300 | 300 | 100 | 100 |
| `dnn.giveup_warm` | (0: as cold) | 100 | 100 | 100 | 100 | (0) | 100 |
| `dnn.gu_zone` | 0.003 | 0 | 0 | 0 | 0 | 0.003 | 0 |
| `dnn.beta`, `dnn.refresh` | 0.21, 120 | 0.21, 120 | 0.3, 40 | 0.3, 40 | 0.3, 40 | 0.21, 120 | 0.21, 120 |
| `dnn.beta_sched` | w=0.36 | w=0.36,wc=2.88 | two,f=1.6667,t=60,w=0.25,wc=1.4 | as sko42 | two,f=1.6667,t=60,w=0.25,wc=0.7 | w=0.36,wc=2.88 | w=0.36,wc=2.88 |
| `dnn.cross` / `cross_first` | 2 / 0 | 2 / 0 | 2 / 0 | 2 / 0 | 2 / 5 | 2 / 0 | 2 / 0 |
| `dnn.warm`, `dnn.warm_y` | 1, 2 | 1, 2 | 1, 2 | 1, 2 | 1, 2 | 1, 2 | 1, 2 |
| `dnn.amx` | 0 | 0 | 1 | 1 | 1 | 0 | 0 |
| `ship.bits` | 64 | 32 | 32 | 32 | 32 | 32 | 32 |
| `cut.zone` | off | 0.06 | 0.025 | 0.028 | 0.012 | 1 | 1 |
| regions | - | grid 5:8, side 1 | grid 6:7, side 1 | grid 7:7, side 1 | grid 5:10, side 1 | file (clusters), side 0 | file (86 regions), side 0 |
| `cut.cp`, `cut.k` | - | 100:1000, 1000 | same | same | same | same | same |
| `cut.cp_sweeps` | - | 1:1 | 1:1 | 1:1 | 3:1 | 1:1 | 1:1 |
| `cut.warmy` | - | 1 | 1 | 1 | 1 | 1 | 1 |
| phase iteration limit | - | 12x200+1000 = 3,400 | 3,400 | 3,400 | 3,400 | `cut.cp_iters` 6,000 | 3,000 |
| `cut.stall` | - | 3 (default; superseded by hand-over) | same | same | same | 0 | 0 |
| `cut.handover` | - | 20:0:0.22:1.5:100:3:1.25 | 27:0:5 | 27:0:5 | 32:0:25 | - | - |
| `cut.giveup`, `cut.giveup_depth` | - | - | - | - | - | 2400:0, 1 | 1000:0, 1 |
| `cut.cp_wc_gap` | - | 300 | 0 | 0 | 150 | 0 | 0 |
| `cut.cp_extrap` | - | - | - | - | 100:1:30:2 | - | - |
| `pool.on` | 0 | 1 | 1 | 1 | 1 | 1 | 1 |
| `dnn.retry` | 0 | 1 | 1 | 1 | 1 | 1 | 1 |
| strong branching (`sb.depths`) | - | 0:1 (`sb.all = 0`) | 0:1 (`sb.all = 0`) | 0:1, `sb.early = 2` | 1:1 | - | - |
| fathoming tolerance | 1.95 | 1.95 | 1.95 | 1.95 | 1.95 | 0.95 | 0.95 |

Reading the tai columns [inferred from bnb.C:1624 and dnncut.C:868-869]: the root's phase (depth 0 <
`cut.giveup_depth`) runs to convergence, a fathom or 6,000 (3,000) iterations with no stop rule; every
phase below stops at iteration 2,400 (1,000) unless it has fathomed. The recipe comments say the same
(`tai50b.par`, `tai60b.par`).

Hand-over constants in words: tho40 (cubic, with the marginal condition, window 100) is patient far from
the cutoff; sko's `27:0:5` and wil50's `32:0:25` are quadratics with PHI 1.5, W 200 and no marginal
condition: much larger B, so far phases hand over sooner ("less patient far from the cutoff than tho40's",
`experiments/bound_lab/wil50_policy/README.md:9-11`).

---

## 4. Measured effect of each policy element

Scope column: **whole** = a complete search of the instance; **subtree** = complete subtree(s);
**nodes** = individual nodes; **dives** = Knuth-dive estimate over the tree.

| element | instance, scope | result | source |
|---|---|---|---|
| Give-up: does running on pay? | tho40-b, 48 give-up nodes (16 each at depths 4-6) | 3 of 48 fathom within 4,000 iterations (at 465, 570, 930); a limit instead of the give-up loses CPU at every depth [m] | `experiments/tho40b_analysis/giveup_probe/README.md` |
| Give-up share of the cost | tho40-b part-way export (1.8e6 nodes) | give-up nodes are 3% of nodes, 30% of DNN CPU; their iterations past the 100th are 19% of all CPU [m] | same |
| Earlier give-up (200 -> 100, no gu_zone), no cut phase | tho40, subtree `26:10,8:0`, 22,895 nodes | CPU x0.899, nodes x1.104 (g100 with the zone kept: CPU x0.929, nodes x1.063) [m] | `experiments/tho40b_analysis/giveup_ab/README.md` |
| `dnn.gu_zone = 0` with a cut phase | nug30, whole (arm g2 -> g5) | 2,309 -> 2,197 CPU s [m] | `experiments/bound_lab/nug30_phase/README.md` (Answer) |
| | tho40, subtree `18:32` | first-solve iterations 4,429 -> 3,500 (part of it the better pool) [m] | `experiments/bound_lab/tho40_search/README.md:649-651` |
| Early entry (`dnn.giveup_warm = 100`, gu_zone 0) | tho40, subtree `18:32` (74 nodes, same tree) | 6,231 -> 5,523 iterations (1.13x) [m] | ibid. 600-603, 645-648 |
| | nug30, whole (g5w144 -> g5e) | 1,895 -> 1,667 CPU s [m] | nug30_phase README (Answer) |
| | wil50 node-10 subtree, `giveup_warm = 150`, no hand-over | 1.017x iterations, 1.010x DNN CPU, 132 more nodes: killed (under the 1.02x line) [m] | `experiments/wil50_feasibility/pipeline_ab/README.md:808-822` |
| Zone width | tho40, cold subtrees t1, t2 | 0.003: 1.4-1.9x fewer iterations than no phase; 0.03: 2.7-4.9x [m] | tho40_search README, Findings 2-3 and "The zone" (349-377) |
| | tho40, subtree `18:32`: 0.03 vs 0.06 | same 74 nodes, 13,035 vs 11,565 iterations [m] | ibid. 364-372 |
| | tho40, subtree `26:10,8:0` (laptop, coordinator): zone 0.06 alone vs none | 1,312 nodes / 9,796 CPU s vs 22,895 / 31,594 (3.23x) [m] | `experiments/bound_lab/laptop/README.md` (Results) |
| | tho40, dives over the tree: zone 0.06 vs none | 226 c7a CPU-days (se 39), 1.1e6 nodes vs 1,308 and 3.4e7 [m, dives] | `experiments/bound_lab/README.md` section 2 |
| | sko42, two whole-tree runs stopped part-way, 3,885 paired closed subtrees: 0.010 -> 0.025 | same trees (1.02x nodes), 0.65 of the CPU (0.63-0.67); cut phases at 2.7% of nodes instead of 9.1% [m]; caveat: different machine types | `experiments/estimates/sko42/zone_nov19/README.md` |
| | sko49: 0.010 -> 0.018 | about 0.75x [by the sampling plan, not complete subtrees] | `experiments/estimates/README.md:465` and its table row for sko49 |
| | wil50: 0.005 -> 0.0075 | 1.110x in DNN CPU on the complete subtree of a 325-short node, no fathom lost [m] | `wil50_d2r10_g150xl2_sb.par` comment (review_nov10 section 3.5) |
| | wil50 0.0075 -> 0.012; sko49 0.018 -> 0.028 | not measured on these instances | recipe comments, item 4 / item 3 |
| | nug30, whole: phase run to its end at every give-up in the zone | 0.003: 7% less CPU; 0.01: 39% more; 0.03: 19% more [m] | nug30_phase README (Answer) |
| Hand-over rule (with gu_zone 0), first form `20:2:3` | tho40, subtrees `18:32`, `38:32` (same trees) | 11,565 -> 6,231 and 3,012 -> 1,400 iterations; the rule and gu_zone alone below the old root 11,565 -> 7,813 (1.48x) [m] | tho40_search README 589-648 |
| Offline replay of stop rules | tho40, 37 recorded phases | every impatient rule saves 12-22% of phase iterations near the cutoff and loses it back on far phases; hand-over rule x1.22 near, 3 lost fathoms [m histories, e hand-over cost] | ibid. 514-561 |
| Hand-over refitted + early entry (`hoe2`) | wil50, 2 subtrees (232 and 181 nodes, same trees) | 1.35x and 1.09x fewer iterations [m]; about 1.15-1.2x overall [e]; tho40-style patient constants give 1.19x instead of 1.35x | `experiments/bound_lab/wil50_policy/README.md` (Answer) |
| The same + `wc=1.4` (`hoe2w`) | sko49, 2 subtrees (47 and 271 nodes) | 1.21x and 1.34x fewer iterations [m] | same |
| | sko42, one 116-node subtree, cold | 15,135 -> 9,880 iterations (1.53x), same tree [m] | `experiments/estimates/sko42/zone_nov19/README.md` ("Since") |
| | sko42, whole-run comparison | "the policy block 0.75" of the CPU [doc; I did not find the table behind it] | `docs/next_runs.md:19` |
| Phase penalty `wc` | tho40 far phases, single nodes | 2.4-4.6x shorter (e.g. fathom after 801 phase iterations instead of 3,341) [m] | `experiments/bound_lab/cpfast/README.md` (Answer 2) |
| | tho40, subtree `18:32` under zone 0.03 | 74 nodes / 13,035 iterations -> 38 / 5,891 (2.2x); with `cut.cp_wc_gap = 300`: 5,605 [m] | ibid. (Answer 4) |
| | tho40 path nodes (depths 8-12) | `wc=2.88` is 2-4x *slower* there [m] | ibid. (Answer 5) |
| | nug30, whole (g5 -> g5w144, wc 1.44) | 2,197 -> 1,895 CPU s; 1.0 and 2.88 the same within 1% [m] | nug30_phase README |
| | wil50 | `wc=1.4` made both subtrees worse than `hoe2` [m]; earlier, `w=0.25,wc=0.7` against `w=0.7`: 1.24x fewer DNN iterations, 1.12x less DNN CPU on 232 matched nodes [m] | wil50_policy README; RUNNING.md:744-753 |
| | sko49 | `wc=1.4` alone 1.05x and 1.08x [m] | wil50_policy README |
| All three on tho40 (zone 0.06 + hand-over + wc + early entry) | subtree `26:10,8:0`, laptop | 877 nodes, 3,894 CPU s against 22,895 and 31,594 (8.1x) [m] | `experiments/bound_lab/laptop/README.md` |
| | dives, 34 paired paths | 0.49 of zone 0.06's CPU [m, dives] | `experiments/bound_lab/README.md` section 2 |
| | the run of record | 2,720,424 nodes, 6,795 c7a CPU h; 0.99 of estimate est3's CPU [m] | `docs/next_runs.md:98-112` |
| nug30 with a cut-phase policy (not the record recipe) | nug30, whole, repeated | 3,688 nodes / 3,030 CPU s -> 1,302 / 1,667 (1.82x) [m] | nug30_phase README |
| `cut.cp_wc_gap = 150` + `cut.cp_extrap` | wil50, five subtrees | 0.93 of the DNN iterations (813 nodes for 767) [m] | `wil50_d2r10_g150xl2_sb.par` comment |
| | wil50 tuning run, 150 depth-4 nodes solved to the end | the arm without the pair took 1.17 of the CPU [m] | `docs/next_runs.md:58-61` |
| `cut.cp_sweeps = 3:1` | wil50, node-5 subtree | 1.032x DNN CPU, 1.097x iterations, one fathom gained [m] | pipeline_ab README 854-867 |
| A gap schedule `cut.giveup = 200:35,...` | wil50, node-10 subtree | 1.001x iterations, 223 more nodes: killed; "the stopped phases' pools are the children's warm starts" [m] | ibid. 825-843 |
| Short phases below depth 1 (`cut.giveup = 100:5,300:2`, depth 2) | nug30, whole | -24% CPU [m] | nug30_phase README |
| Pool inheritance | wil50, node-10 subtree (322 nodes, same tree; rounds form, Nov 4) | 32,740 -> 23,905 CPU s (1.37x); all 228 pooled nodes fathomed in their first solve, 13 phases instead of 20+ [m] | `experiments/wil50_feasibility/pool_search/README.md` |
| | nug30, whole: phases at the nine depth-1 nodes only (arm d1) | 3,030 -> 2,434 CPU s; 186 of 225 depth-2 nodes fathom in the first solve against 164 [m] | nug30_phase README |
| Retry (`dnn.retry`) | tai35b, whole | without: 84 depth-7 nodes left 1,539 open children; with both steps: solved in 922 (second route 890) nodes; 6 failures in 894 warm solves, 0 in about 1,300 on tai40b [m] | `experiments/bound_lab/tai_solves/README.md` section 5 |
| | sko42-261120 (run without it) | one failed node grew a 236,000-node, 387 CPU h subtree [doc] | `sko42_d2r10_sb.par` comment |
| Same-node continuation (`cut.warmy`) | 3 nodes, 100 more iterations from one state | certified bound +46.6, +31.6, +17.4 against a Z-only restart [m] | `experiments/same_node_continuation/RESULTS.md` |
| | 2 nodes, full phase (rounds form, 5,500 iterations) | +7.94 (wil50) and +0.86 (sko49), no extra fathom [m] | `experiments/same_node_continuation/FULL_PHASE_AB.md` |
| | wil50, node-10 subtree (rounds form, with 12x200 rounds) | 1.159x on 186 matched nodes; end to end 1.690x, tree 366 -> 232 nodes [m] | pipeline_ab README 173-197 |
| Shipping the parent state (`ship.bits`) | nug30, parallel tasks | 15% less CPU on an identical tree [m] | RUNNING.md:276-278 |
| | wil50, node-10 subtree | 1.66x in DNN iterations [m] | pipeline_ab README 294-320 |
| Warm start of children | nug25 | about 40% fewer iterations per fathomed node, 4% less DNN CPU (Z only) [m] | RUNNING.md:71 |
| `dnn.cross = 2` | wil50, 24 warm children; search | fathoms 4.2 iterations earlier; 1.035x iterations, 1.04x DNN CPU [m] | RUNNING.md:756-761 |
| `dnn.cross_first = 5` | wil50, 94-node subtree | 1.016x DNN CPU [m] | pipeline_ab README 845-852 |
| `dnn.ext` | nug30 laptop run | 580,000 QPB-only nodes under two depth-7 misses without it [m] | RUNNING.md:614-618 |

Caveats the sources state themselves: the tho40 subtree factors rest on one depth-2 subtree of 468; single
subtrees vary by about 1.4x (wil50_policy); the pool and warmy A/Bs of Nov 4-5 ran the removed rounds form
of the phase, so they measure the mechanism, not today's CP phase; the three sko42 changes of the
sko42-261124 run (root row, strong branching, rule 10) "are not separated" (`docs/next_runs.md:85-88`).

---

## 5. 2000 against now

2000 = thesis ch. 3 and `origin/master:latest/` of `/home/user/qap` (which also carries a 2023
learned-branching upload, `docs/review_dec3/search.md` section 1).

| | 2000 | now |
|---|---|---|
| Loop | pop, pick level, enumerate small, QPB, fathom or branch, push (thesis Fig. 3.13, lines 5640-5670; `bnb()` 355 lines) | the same loop with the DNN block inline (`bnb()` 944 lines at review time; `docs/review_dec3.md` headline) |
| Bound at a node | QPB only (or GLB, QP+GLB by level) | QPB, then the DNN bound where QPB does not fathom, then optionally a cut phase |
| QPB start | uniform X at every node (2000:bnb.C `init_X`) | parent's FW point (bnb.C:1118-1126) |
| QPB result | bound of the last accurate iterations | best (bound, U) pair over all iterations (qpbnd.C:626-638) |
| Strategy by gap and depth | params levels: rule, NFW1-3, NBEST, NUPDATE (thesis §3.7) | the same levels; the gap is computed from the parent's best bound, DNN included |
| Child elimination | QPB bound + U_ij against inc - Delta | the same test, same matrix U; the DNN bound eliminates no child |
| Fathom test after the bound | `bound <= inc - DELTA` on the new QPB value (2000:bnb.C:484) | `node.bound` = max(QPB, inherited, predicted, DNN, cut) (bnb.C:1404, 1750) |
| Popped test | inherited bound only (2000:bnb.C:334) | max(inherited, predicted) (bnb.C:1277); counted separately |
| Tolerance | compile-time 1.95 (or 0.95) | per instance from the data: 1.95 / 0.95 / 0 (qap.C:143-170) |
| Give-up | none needed: FW has NFW2 | extrapolation rule on the certified bound (dnn.giveup, giveup_warm, gu_zone) |
| What a node passes to its children | assignment, bound, predicted bound | plus FW point, ADMM state (Z, Y), cut pool, dnn_ext counter |
| Search order | depth-first LIFO, children in line order | the same (bnb.C:2049-2071) |
| Leaves | size 3 enumerated (`solveSize3QAP`) | <= 3 free enumerated (`solveSmallQAP`), same order and tie rule |
| Heuristic | none in B&B (thesis §3.4) | none |
| Incumbent | given at the start (nug30: optimum + 2); improved at leaves | given (best known + grid step, rounded to the grid); improved at leaves or from a `-U` file; verified by the coordinator |
| Symmetry | J1, J2/J3 files, row branching | the same files and logic; the reader validates them |
| Distribution | master-worker (MW/Condor), `max_CPU`/`max_bnds` return of nodes (2000:bnb.C:303-321; thesis ch. 5) | state files as units, a coordinator with a queue and a store; SIGUSR1 returns work (bnb.C:24-26) |
| Resumption | none in the code | state files, checkpoints, settings hash, parent-state store |
| Settings | columns of the `.par` file; compile-time switches | the `.par` levels plus a keyed, hashed settings table (RUNNING.md "Settings") |
| Traces | none | node trace, DNN trace, strong-branching trace |

---

## 6. Validation of the search

- **Path check** (`experiments/tho40b_analysis/path_check/README.md`, `dive.py`). Follows the path from the
  root to the best known solution one node at a time under the run's recipe and incumbent (best known + 2),
  each node bounded and branched by the solver as the run would (warm: from the parent's shipped state, as a
  coordinator unit). PASS = every node on the path branches and keeps the path child, the leaf enumerates
  the solution, and no bound on the path exceeds the optimum. Because the cutoff is only 0.05 above the
  optimum, "a bound 0.05 too high on that path would do it". It checks "the certificate, the fathoming
  tolerance, the branching filters and the symmetry restriction" on the path's nodes, and that the settings
  can reach the solution; "it covers two paths, not every path to every optimal solution". Passed for:
  tho40 under tho40-b's recipe (cold and warm, 38 nodes each) and under tho40c (highest bound 240,516.0000);
  sko42 (40 nodes); wil50 under `wil50_d2r10_g150xl2.par` (48 nodes, highest 48,816.0000); sko49's recipe
  and its three tuning arms (47 nodes each, less the `sb.*` lines); ste36a/b/c. nug30's cut-phase arms were
  checked the same way (`experiments/bound_lab/nug30_phase/README.md`, "Sanity"); tai35b and tai40b by
  solving each twice with different region families and checking that no bound on the optimum's path
  exceeds it (`experiments/bound_lab/tai_solves/README.md` section 4).
  Not covered [inferred]: `tho40c_sb.par` and `wil50_d2r10_g150xl2_sb.par` themselves differ from the
  checked files by strong branching, which "chooses lines and never bounds a node" (path_check README,
  sko49 section); the run's own PASS ("the optimum" found by the search from best known + 2) is the
  end-to-end check for the solved instances.
- **`make test`** (Makefile; RUNNING.md "Correctness checks"):
  - brute force (`tests/brute_force.py`): random instances n = 2..8 in four families, 7 params settings x 3
    incumbents; the root bound never above the optimum, no objective below it, the run ends on it. Guarantees
    validity of QPB, U elimination, tolerance and rules on small cases; it caught two planted bugs (bounds
    raised by 3: 720 failed runs; an off-by-one elimination test: 169) that the regression check on QAPLIB did
    not (RUNNING.md:973-978). It does not exercise the DNN bound unless run with `--solver-args "-x 0:20"`
    (RUNNING.md:688-689).
  - regression (`bench/bench.py check`): objective, node, fathomed, enumerated counts, FW iterations and
    root bound identical to `bench/reference/`: detects any unintended change of the QPB search.
  - resume (`tests/resume_test.py`): stop/resume in slices gives identical totals; parallel
    (`tests/parallel_test.py`): `bench/parallel.py` equals the serial solver with a fixed incumbent;
    coord, node-restart, monitor, settings-doc, estimate, sb, rule10.
- **`make nodetrace`** (`tests/node_trace_test.py`): the node trace has a line per node, consistent with
  the statistics by depth and by cause (Q, D, C, P, E, B); every node once; every non-root node's parent
  is a B line whose children and line match; a fathomed node's bound is above the cutoff and a branched
  node's is not; and the union of the traces of `bench/parallel.py`'s processes, of coordinator units, and
  of killed and resumed workers is the serial run's set of nodes. Guarantees that a distributed run's
  trace is a complete, duplicate-free tree.
- **`make shipcheck`** (`tests/ship_test.py`): nug20 with warm starts, cut phase and pool, solved straight
  and in CPU slices with `ship.bits = 64` (inline and through a parent-state store): every node's DNN trace
  (bound, primal, status, iterations, warm, pool, phase) is identical, so a resumed DNN search is the same
  search. 32 and 16 bits are only reported.
- **`make dnncheck`** (`tests/dnn_test.py`): the DNN bound itself against enumeration on random nodes
  (lb <= optimum, never "fathomed" at cutoff = optimum), against the Python prototype's certificate (1e-6),
  on nug20 nodes with known subproblem optima (bit-for-bit repeatable), with eliminated assignments, and on
  cancellation-prone data with exact integer optima.
- `make continuationcheck` (same-node continuation): reported failing "identically before and after" the
  bound-lab merge (`experiments/bound_lab/README.md`, "The solver changes"); not in `make test`. Current
  status not checked by me.

---

## 7. In the code but unused by the record recipes; doubts; code/doc disagreements

Unused by any of the seven recipes above [inferred from the recipes and the code unless marked]:

- `dnn.gap_ratio` (the alternative give-up rule), `dnn.maxgap` as a gate (1 everywhere), `dnn.ext` as a
  mechanism (set to 20, never acts since the depths cover the tree), `cut.maxdepth`, `cut.cp_wc_deficit`,
  `cut.cp_lazycert`, `cut.xbar`, multi-pair `cut.giveup` schedules (only `T:0` in the tai recipes;
  `docs/review_dec3/search.md` F9 lists `cut.maxdepth` and `cut.xbar` as used only by finished experiments).
- **The stall rule**: the grid recipes set `cut.handover`, which replaces it, and the tai recipes set
  `cut.stall = 0`; so no record recipe stops a phase by the stall rule (`cut.handover` "silently replaces
  `cut.stall`" is one of the bound lab's review findings, `experiments/bound_lab/README.md`).
- `dnn.cross_first`, `cut.cp_extrap`, `cut.cp_sweeps = 3:1`: wil50 only. `dnn.amx`: sko/wil only.
- `DNNParams::child_bounds` and `DNNParams::elim`: not referenced in bnb.C or estimate.C (grep).
  `docs/review_dec3.md` B3 lists `elim` among things "in use"; I could not find its use in the search
  (it may be dnntest's `-E` only): **unsure**.
- Bound types 0 (QP), 2 (QP+GLB), 4 (GLB), 5: selectable in a level, used by none of these recipes (all 1).
- `ship.bits = 16`; `-d` with the too-deep list and the dive mode are used by the coordinator's frontier
  pass and the estimator, not by a plain search.
- The cut-phase policy found for nug30 (1.82x, section 4) is not in `nug30.par`, which has no cut phase.
- `cut.equip` (asked about): retired, an error if set (settings.C:164).

Disagreements and things to state carefully in the paper:

1. **"Every depth with two facilities left (m >= 2)"** (recipe comments; bnb.C:1436) versus enumeration at
   three or fewer free facilities (bnb.C:1339): the DNN bound's last level is m = 4. [code]
2. **`cut.zone` is a fraction of |incumbent|, `dnn.gu_zone` and the hand-over unit are fractions of
   |cutoff|** (bnb.C:1582; dnn.C:2104; dnncut.C:1085). Numerically the same to 1e-5 here, but the
   definitions differ. `cut.cp_wc_gap` and `cut.giveup`'s G are in objective units, so they do not
   transfer between instances.
3. **The task's premise "children can inherit the parent's ADMM state and its cut pool"**: the state the
   children start from is the *cut phase's* final state only when `pool.on` and the phase exported a pool;
   with `pool.on = 0`, or a phase that exported nothing, they start from the first solve's state even
   though a phase ran (bnb.C:1680-1684, 1712). [code]
4. **The `DNNParams` struct's comments and constructor carry old defaults** (dnn.h:129-160 says gamma
   1.618, refresh 20, `hopeless_after` 200; dnn.C:227-254; the search overrides them from the settings
   table, bnb.C:1443-1464, so the values in RUNNING.md's table are the ones that hold in a search).
   `docs/review_dec3.md` C2 notes three hand-copied blocks fill `DNNParams` and "already differ"
   (bnb.C first solve, strong branching, estimate.C). I did not compare the three. [doc]
5. **`list_clean_up`** at the end of `bnb()` removes nodes with `bound >= inc` (no DELTA, inherited bound
   only; bnb.C:1996-2021), a weaker test than the popped test; harmless (those nodes would be discarded
   when popped) but not the same rule. [code]
6. **Order of the stop tests in a phase**: `cut.giveup` is tested before the hand-over rule and applies
   with it; the combination "nobody has run" (`experiments/bound_lab/README.md`, "The solver changes").
7. **The hand-over model's constants are fitted on few nodes** (three nodes for the first quadratic; the
   cubic "low by a fifth to a third" under `wc`, "not refit again", tho40_search README 806-809); wil50's
   and sko49's constants were chosen on two subtrees each. The paper should present the form as principled
   and the constants as tuned.
8. **tai50b.par against the run of record**: `docs/next_runs.md:136-141` says tai50b-261116 ran "cognac
   1e75fe3's recipe"; I did not verify that today's `tai50b.par` is byte-identical to it (the checkout's
   history for the file shows one commit). Same for tai60b (8df9573). **unsure**.
9. **sko49** has no run of record: its column is the planned recipe; `docs/next_runs.md:45-61` says the run
   of record will take the best of four tuning arms.
10. **Strong branching's interaction with node processing** (child solves "with no give-up and no cut
    phase", `sb.reuse`): described in RUNNING.md:810-830, left to the branching agent; note only that
    `dnn.retry` also governs its failed child solves.
11. **Measured factors from Nov 4-5 (pool 1.37x, warmy 1.69x, ship 1.66x) predate the CP form** of the
    phase and several default changes; I found no re-measurement of pool inheritance or `cut.warmy` alone
    under the CP form on wil50/sko (the nug30 arm d1 and the sko42 zone study are the nearest).
12. The "policy block 0.75" on sko42 (`docs/next_runs.md:19`) and sko49's zone "about 0.75x"
    (`experiments/estimates/README.md:465`): quoted, underlying tables not read.
13. Not read in full: `experiments/wil50_feasibility/pipeline_ab/README.md` (867 lines; arms quoted from
    the sections named), `experiments/bound_lab/wil50_policy/README.md` below its Answer,
    `docs/review_dec3/bounds.md`, `docs/settings_plan.md`, `experiments/wil50_feasibility/review_nov10`.
