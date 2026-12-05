# The tree-size estimator: 2000 design, 2026 design, and its record

Compiled Dec 5 2026 from `/home/user/cognac` (main, 851e1122), read-only. Every number carries its file and
section. **[m]** = measured in the source, **[e]** = an estimate in the source, **[d]** = derived here by
arithmetic from two sourced numbers (not stated in any source). Paths are relative to the repository root.
"Thesis" = `docs/sources/nb_thesis.txt` (line numbers of the pdftotext file given as L…).

Not available: the 2002 *Math. Programming* paper is not in the repository (`docs/sources/README.md`), so
everything about 2000 below is from the thesis, chapters 4 and 5 and appendix B. Nothing here is quoted from
the paper.

---

## 1. The 2000 estimator (thesis ch. 4)

### 1.1 Knuth's procedure (thesis 4.2, L6116-6227)

- Quantity estimated, eq. (4.1): `cost(T) = sum over S in T of f(S)`, T the set of nodes of the search tree.
  f(S) = 1 gives the node count, f(S) = time to process S gives total time. "Any other measurable statistic"
  can be estimated the same way (4.1, L6073).
- Figure 4.3, "An estimation procedure for branch-and-bound" (L6193-6212), verbatim in structure:
  1. `Q = {P}, d_0 <- 1, c_0 <- 0, i = 0`
  2. while Q not empty: `S = next problem(Q)`; `z = lower bound(S)`; if `z <= v`:
     `{C_1..C_k} = subdivide(S)`; `j = random(1,k)`; `Q = Q U {C_j}`;
     `c_{i+1} <- c_i + f(S) d_i`; `d_{i+1} <- k d_i`; `i = i+1`
  3. return `c_i`
  `d_i` "can be interpreted as the estimated number of nodes at level i". One random path is a "dive"; the
  final estimate is the average over dives.
- Theorem 4.2.1 (Knuth's Theorem 1): E[c] = cost(T). Proof (4.2): the term `d_1 d_2 ... d_i f(S)` occurs with
  probability `1/(d_1 d_2 ... d_i)`.
- Knuth's warning, quoted in 4.3 (L6254): "there is clearly a danger that our estimates will almost always be
  low, except for rare occasions when they will be much too high."

### 1.2 Importance sampling by g^q (thesis 4.3, L6334-6385)

- `random(1,k)` is replaced by a draw of child i with probability `p_i`, and `d_{i+1} <- k d_i` by
  `d_{i+1} <- d_i / p_i`. Unbiased for any nonzero `p_i`.
- Relative gap, eq. (3.4) (L5582): `g(z) = (v - z) / (v - z_0)`, v the incumbent value, z the node's lower
  bound, `z_0` the root's lower bound.
- Eq. (4.3): `p_i = g_i^q / sum_j g_j^q`, `g_i` the relative gap of child i. q = 0 is Knuth's uniform draw;
  q = 1 proportional to the gap; larger q weights low-bound (high-gap) children more.
- The child's bound used for `g_i` is an *estimated* lower bound: "combining the lower bound of a parent node
  with dual information, or by prospectively computing a lower bound for branching purposes" (L6358-6362).
  That is, parent bound + U_ij, or the rule-4 lookahead bound. No extra bound is computed for the estimator.

### 1.3 Breadth-first top levels (thesis 4.3, L6387-6417)

- The algorithm is run in "breadth-first mode" for the top NBFS levels; the list of all level-NBFS nodes is
  kept, and every dive starts from a level-NBFS node "chosen according to the rule (4.3)".
- Reason: the top nodes are the expensive ones (strong branching), few, and would be recomputed by each of
  "typically 10,000" dives.
- "NBFS=3 is usually a good choice for larger problems"; larger is limited by storage.

### 1.4 Parameters used (thesis 4.4 and B.2.2)

| what | value | where |
|---|---|---|
| dives | 10,000 | 4.3 (nug20), 4.4 (all) |
| q, nug25 experiment | 0 against 2 | 4.4, Fig. 4.4 |
| q, Table 4.3 (nug12-nug22) | 1.5, NBFS = 3 | 4.4, L6446-6452 |
| q, nug30 estimates | 2, 10,000 dives | 4.4, L6545 |
| `estimate.par` (Figure B.3) | depth 3; total dives 10000; print estimate every 1000; print update every 100; importance sampling exponent 1.5; throw out dives greater than 30 | appendix B, L9918-9954 |
| ignore-depth | "instructs the estimator to ignore any dive reaching beyond a certain depth ... can be used to prevent overestimates" | B.2.2 |

Effect of q on nug25, 10,000 dives (4.4, L6432-6444) [m]: q = 0 average depth 5.25, longest dive level 9;
q = 2 average depth 6.62, longest level 12; with q = 2 "the shape of the tree is estimated accurately through
level 10, past the peak" (Fig. 4.5).

### 1.5 Predicted against actual in 2000 [m, thesis tables]

**Table 4.1, nug20, plain Knuth (q = 0), 10,000 dives:** actual 754,763 nodes, 5010.58 s; estimated 738,066
nodes, 5354.89 s. No dive below level 8 (actual tree reaches level 17). Error "only 2.2%" on nodes (the text
says "number of dives", meaning nodes).

**Table 4.2, nug25, plain Knuth, 10,000 dives:** actual 84,438,059 nodes, 941,111.00 s; estimated 44,474,177
nodes, 526,652.00 s. No dive below level 9 in the table (text: "none were deeper than level 10"); "the error
in both the time and node estimates is nearly 50%". This is the miss that motivated g^q.

**Table 4.3, q = 1.5, NBFS = 3, 10,000 dives** ("generally within 10%"):

| problem | actual nodes | actual time | estimated nodes | estimated time |
|---|---|---|---|---|
| nug12 | 608 | 4.23 | 537 | 4.05 |
| nug15 | 5277 | 23.97 | 5773 | 25.51 |
| nug16b | 6268 | 25.17 | 6580 | 26.50 |
| nug18 | 267233 | 1173.97 | 266302 | 1119.46 |
| nug20 | 754763 | 5010.58 | 738066 | 5354.89 |
| nug21 | 1216444 | 8818.46 | 1137360 | 7903.38 |
| nug22 | 712597 | 5360.95 | 755130 | 5645.64 |

(The nug20 row of Table 4.3 repeats Table 4.1's q = 0 figures exactly; see section 7, item 2.)

**nug30.** Two estimates, q = 2, 10,000 dives (4.4):

| | nodes | time (s) | source |
|---|---|---|---|
| estimate 1 (strategy of Table 4.4) | 15,520,941,757 | 3.34525 x 10^8 | Table 4.5 |
| estimate 2 (strategy of Table 4.8) | 13,913,619,194 | 1.91134 x 10^8 | Table 4.9 |
| actual (strategy of Table 5.11) | 11,892,208,412 | 218,823,577 equivalent HP-C3000 s; 346,640,860 total worker CPU s | 5.4.1, Tables 5.7, 5.12 |

- Ratios [d]: estimate 2 / actual = 1.17 on nodes, 0.87 on time (taking the estimate's seconds as HP-C3000
  seconds, which the thesis implies but does not state: "an estimated CPU time of approximately 2 x 10^8
  seconds corresponds to over 6 years of sequential computation", L6843; the run "required over seven years",
  L1000).
- The thesis itself never sets the nug30 estimate beside the run. It notes the estimate's defects (4.4,
  L6781-6803): no dive below level 12; level 12's 6,221,220,189 nodes "likely a gross overestimate produced by
  a single 'rogue' dive"; level-12 time "almost certainly underestimated".
- Level by level, estimate 2 (Table 4.9) against the run (Table 5.12):

| level | est. 2 nodes | actual nodes | est. 2 time | actual time (unnormalized) |
|---|---|---|---|---|
| 3 | 6147 | 6120 | 203996.00 | 398354.05 |
| 4 | 155942 | 157947 | 1519100.63 | 2934065.38 |
| 5 | 3207917 | 3300091 | 9996550.46 | 19752634.78 |
| 6 | 43459091 | 42497088 | 33074698.16 | 59055117.10 |
| 7 | 291949859 | 286494566 | 52876831.61 | 82612511.42 |
| 8 | 898342396 | 956340170 | 19044520.83 | 31244385.17 |
| 9 | 1872380648 | 1937015498 | 25696088.29 | 41471871.87 |
| 10 | 2483496566 | 2660681036 | 27121079.49 | 45069685.33 |
| 11 | 2099400200 | 2614933119 | 21081742.17 | 32951941.62 |
| 12 | 6221220189 | 1984262473 | 508597.56 | 19435198.26 |
| 13-27 | 0 | 1,406,520,069 [d] | 0 | |

  Levels 3-10 are within 7% on nodes [d]; the run's levels 13-27 (11.8% of its nodes [d]) were never reached
  by a dive, and the level-12 rogue dive over-counts by about 4.2 x 10^9, which more than makes up for them.
  The actual times in Table 5.12 sum to 3.46e8 (unnormalized worker seconds; average machine speed 0.560,
  Table 5.7), so the time columns are not in the same unit.
- **Other 2000 problems.** The thesis gives no estimate for nug24, nug25 (parallel), nug27, nug28 or kra30b;
  only their actuals (Table 5.2: nug27 399,258,758 nodes; nug28 2,547,412,140; kra30b 5,136,036,412; nug30
  11,892,208,412 nodes, 218,366,867 s).

### 1.6 How the estimate was used to choose parameters (thesis 4.4, L6541-6833)

The estimator reports, per level: nodes, time, fraction fathomed, fraction of children eliminated (Table
4.5); the frequency of each of the six branching strategies (Table 4.6); the mean and standard deviation of
the relative gap (Table 4.7). The nug30 case:

1. Estimate 1 under Table 4.4 (gap/depth cutoffs 0.34/3, 0.22/6, 0.1/7, 0.05/8, 0.03/10, 0/50).
2. Reading: level 7 takes about 4 times level 8's time [d: 87,971,649 / 21,120,278; the thesis's sentence
   has the number missing] with far fewer nodes, because strategy 3 (rule 4, expensive) is used on "almost
   13%" of level-7 nodes and not at level 8; "over one third of the estimated time is spent using the third
   strategy" (Table 4.6 time row: 1.14e8 of 3.35e8).
3. Change chosen from Table 4.7's gap mean and standard deviation at level 7 (0.052725, 0.044555), assuming
   a normal upper tail: gap cutoff for strategy 3 raised 0.1 -> 0.12 to halve its use at level 7; strategy 4's
   0.05 -> 0.06; NBEST of strategy 2 15 -> 30; more FW iterations in the last three strategies (Table 4.8).
4. Estimate 2: time "decreased by over 42%" (3.34525e8 -> 1.91134e8); strategy 3 at level 7 down from
   about 13% to about 8.5%.
5. The run's strategy (Table 5.11) differs once more from Table 4.8: strategy 2's gap is 0.24, not 0.22.
   Ch. 5 (L7367): "a small change in branching strategies resulted in a 50% improvement in the estimated time".

Thesis's own caveat (L6823-6833): "for large problems there are inevitably cases where an estimated statistic
makes little sense"; the tree's shape and behaviour on smaller instances must be taken into account.

---

## 2. The estimator now

Code: `latest/estimate.C` (905 lines), the dive branch of `latest/bnb.C`, `coord/dives.py`,
`coord/sample.py`. Settings: `RUNNING.md` (the `-e` row of the flags table, L66; the `est.*` / `QAP_EST_*`
rows, L221-246). Common notation: cutoff/incumbent `inc`; a node's shortfall `s = max(inc - bound, 0)`;
`mix` = `est.xbar_mix` (default 0.1); every probability below is `(1 - mix) w / sum w + mix / count`, so it
is positive and the estimate unbiased.

### 2.1 Variant A: the thesis's estimator, `bnbdrv -e` (`estimate()`, estimate.C L626-819)

- `./estimate.par`: `start_dive_level trials print_every print_everything_every score_exponent ignore_depth`;
  checked-in `2 1000 100 100 1.5 1000`; defaults without the file 10,000 trials, exponent 1.0 (RUNNING.md L66,
  `estimate.h`).
- Step 1: `bnb()` to `start_dive_level - 1` (the thesis's NBFS). Step 2: each frontier node's score
  `((opt - predicted_bound)/(opt - root_bound))^q` (`latest/util.C` `score()`), predicted bound = parent's
  bound + U (QPB dual information). Step 3: draw a frontier node with probability score / sum. Step 4: a
  random walk in `bnb()` with `est_factor = 1/importance`.
- Dives at or beyond `ignore_depth` are thrown out and redrawn.
- Child weights, three options:
  - default: g^q of the *predicted* bound (the thesis's);
  - `QAP_EST_CHILD_QPB=1`: g^q of each child's *own* QPB bound, mixed with `est.xbar_mix` (RUNNING.md L246;
    added after the Nov 15 tho40 miss, 3.2 below);
  - `est.xbar = a` (was `QAP_EST_XBAR`, Nov 7): `p = (1 - mix) x_ij^a / sum + mix/kids`, x the DNN marginals
    (`experiments/knuth_estimator/README.md`, "How children are sampled").
- Variance: `standard_errs()` prints the standard deviation of the per-dive estimates over sqrt(trials).
- `-e -r STATE` dives from a saved state's open nodes; `QAP_EST_SEED` per process for parallel processes.

### 2.2 Variant B: strata and dives, `QAP_EST_SURV` (`estimate_surv()`, estimate.C L59-81 comment, L291-624)

Every node of the start stack (a state file's open nodes) is a **stratum** h.

**Sampling the frontier** (L331-391). With `QAP_EST_SAMPLE=F < 1`, each start node is kept with inclusion
probability `pi = min(1, F n w / sum w)` (capped ones' excess spread over the rest, up to 10 passes),
`w = 1` (`unif`) or `g^2` of the node's own QPB bound mixed with `mix` (`QAP_EST_SAMPLE_W=qpb`; a node its
QPB bound fathoms is always kept, pi = 1). `QAP_EST_SAMPLE_DEPTHS=D:F,...` overrides pi by depth. A kept
stratum's estimate is weighted `1/pi` (Horvitz-Thompson).

**Setup** (L394-470). Each stratum is bounded once with the search's own `bnb()` (`bound_one`); for survivor
dives each of its children is bounded too. Nodes that do not branch are the stratum's **exact part**; the
children that branch are its **survivors**. For Knuth dives only the children's QPB probabilities are
computed.

**Three dive kinds** (`QAP_EST_SURV` value):

| value | name in the records | one step | weight of a candidate |
|---|---|---|---|
| `kQ` (e.g. `k1.5`) | Knuth dives in strata | bound one child; if it branches, draw one of its children | `g^Q`, g = (inc - child's own QPB bound)/(inc - root QPB bound) (`qpb_probs`, L201-219) |
| `b` (e.g. `0.4`) | survivor dives, relative | bound **all** children; count those that do not branch exactly (weight d); go on into one survivor | `exp(min(b x, 50))`, x = s / median shortfall of branched nodes seen at that depth (`draw_survivor`, L173-199) |
| `aBETA` (e.g. `a0.03`, replay's `surv:a0.027`) | survivor dives, absolute ("the law") | the same | `exp(beta (s - s_max))`, s in objective units (same function, `absolute`) |

A dive's estimate: with `d = product of 1/p` along the path, the sum over the nodes it counts of
`d x (nodes, CPU)` by depth (`Est::add`). A survivor dive "ends where the tree does": when no child branches
(L498-532). It is "Purdom's partial backtracking" (L70). Node and CPU figures are the search's own: a node's
CPU is what `bnb()` spent on it.

**Stratum and total** (L601-612; `coord/dives.py` `combine`, L215-295):

    total = solve's merged totals + sum over strata h of (exact_h + mean of h's dives) / pi_h

for nodes and CPU, by depth.

**Allocation and budget** (L534-599). A pilot of `max(2, QAP_EST_MIN_DIVES)` rounds (the first
`QAP_EST_MIN_DIVES` whatever the budget); then, for survivor dives, Neyman at fixed cost: the next dive goes
to the stratum with the largest `sd_h / pi_h / sqrt(cost_h) / n_h`, `sd_h` floored at the stratum's mean;
for Knuth dives equal turns (`QAP_EST_ALLOC=auto`; Neyman read nug15 6% low with Knuth's tails). Stop at
`QAP_EST_BUDGET` wall seconds counted *after* setup (checked between dives), else at `estimate.par`'s trials.

**Warm starts** (L429-451; `experiments/estimates_nov19/README.md`, "Knuth dives from cold strata"). A
stratum's children start from its DNN state and cut pool. Past `QAP_EST_WARM_KEEP` (8) strata a process spills
the state to a file (`QAP_EST_SPILL_MB`, 1,000) and reads it back per dive; until Nov 19 it was dropped,
which biased Knuth dives high (3.3 below).

**Output.** `QAP_EST_DIVES=file`: one JSON line per sample, per stratum (exact part by depth, survivors,
setup CPU, pi, warm mode) and per dive (nodes and CPU by depth, fathoms, deepest node, own cost).

### 2.3 Variant C: weights from a short DNN solve (`QAP_EST_CHILD_DNN=CAP`) - tried and removed

`experiments/estimates_nov19/README.md`, "Predictor-weighted dives". Each child a Knuth dive may take was
solved for CAP ADMM iterations warm from its parent, no give-up, no cut phase; its shortfall gave g and the
weights g^q. Result on tai35b (truth 1,017 nodes), `k1.5`, one hour of dives, two seeds an arm [m]:

| | dives | nodes / truth | CPU / truth | went on past depth 1 | past depth 2 |
|---|---|---|---|---|---|
| by QPB | 116, 131 | 0.16, 0.15 | 0.25, 0.23 | 28 of 247 (11%) | 0 of 28 |
| by a 30-iteration probe | 22, 28 | 0.16, 0.14 | 0.43, 0.28 | 20 of 50 (40%) | 1 of 20 |

A negative result ("the probe finds the branching children one level down and no further"); "removed on Dec
3, 2026" (the code is at 93fe85a1). The absolute-shortfall survivor dive (2.2) replaced it: there the weight
comes from the child's full bound, which the search computes anyway.

### 2.4 The estimate-then-solve flow with a pause (`coord/dives.py`; `infra/phase1/README.md` L237-281; `coord/README.md` L193-205)

`qapctl estimate-flow RUN --solve-wall S --dive-budget T [--decide F]`; a spec's
`ESTIMATE=SOLVE_HOURS:DIVE_SECONDS:B` and `ESTIMATE_ENV`.

1. **Solve** for S seconds of wall (breadth-first top, exact: the thesis's NBFS made by the solve itself).
2. **Pause**: units return their open nodes and merge; `results_partial.txt` records the solve so far.
3. **Dives run** `RUN-dives`: one dives unit per queued unit of the paused run, in a seeded random order in
   one lane; the worker runs `bnbdrv -e -r` on the unit's state with `QAP_EST_SURV`, a per-unit seed
   `crc32(run/uid/attempt)`, and the budget. Workers follow on their own (`worker --follow`).
4. **Estimate** (`qapctl estimate`, `estimate_run`): the formula of 2.2, by depth; `estimate.json`,
   `estimate.txt`, and `results_estimate.txt` in the solver's RESULTS layout "so that an estimate sets level
   by level beside its run's results.txt, as the thesis's estimates did (Table 4.5)".
5. **Decision point** (Nov 19; `decision()`, `DECIDE = 0.15`, pilot = max(ceil(0.10 n), min(10, ceil(n/2)))
   units, fixed in advance): once every pilot unit has merged, if the whole dives run's projected estimator
   CPU exceeds 15% of the rest as the pilot estimates it, the dives stop and the solve resumes on the same
   workers. Replayed (`decide_sim.py`, 400 pilots): tai50b-est decides to solve in every draw after 3.1
   estimator CPU h; tho40-est2 in none (share 4.8-8.4%). `ESTIMATE_DECIDE=off` in the sko42, wil50 and sko49
   estimate specs.
6. The paused solve stays in the store; `qapctl resume` goes on with it. (Whether to resume or throw away is
   contradictory in the record: section 7, item 13.)

A second dives run of the same paused frontier is `DIVES=DIVE_S:B` with `FROM=` (tho40-est3, sko42-est2).

### 2.5 Tuning runs on a fixed set of frontier nodes (`coord/sample.py`; `experiments/estimates_nov19/README.md`, "Tuning on paired subtrees")

`qapctl init RUN --sample-from SRC --sample 3:50,4:100`; a spec's `FROM=`, `SAMPLE=`, `ARMS=`.

- Size measure: each open node's estimate in a dives run of SRC, `est_i` = exact part + dives' mean (CPU).
- Draw at depth d, n_d wanted of N_d strata: `s_i = est_i^power` (power 0.5),
  `q_i = (1 - mix) s_i / sum s + mix / N_d` (mix 0.2), `pi_i = min(1, n_d q_i)` with the capped ones' excess
  spread; Poisson sampling, seeded, in key order.
- Weight: each sampled node stands for `w_i = 1 / (pi_dives_i x pi_i)` of SRC's open nodes at its depth.
- The same SRC, dives run, plan, mix and seed give the same sample in every arm; each arm solves the nodes to
  the end under its own params, side by side on the same instance types.
- `experiments/estimates_nov19/paired.py`: weighted ratio of each arm's subtrees to the first arm's, paired
  bootstrap 5-95%.
- Why sqrt: tho40-est2's depth-3 strata have median subtree 0.03 CPU h, mean 0.40, the largest 1% holding
  35%; with pi ~ sqrt(size), 50 nodes cost 113 CPU h an arm for a ratio's relative se of 3.8% (at 20%
  node-to-node variation), against 297 CPU h and 2.3% for pi ~ size (`sample_design.py` table).
- The weighted total of the base arm is also an unbiased "solved sample" estimate of those depths' open
  nodes (used as a check of the dives: 3.3, 3.5).

### 2.6 Methods used before the coordinator's estimator (Nov 7-16), still in the record

| method | definition | where |
|---|---|---|
| gap fit on a traced prefix | per depth, `log10(subtree size) = a_d + b_d (cutoff - lb)/cutoff` fitted on finished subtrees of a 5-hour production search, applied to open nodes; cross-validated to "a factor of 3" across instances, 1.5x on its own | `experiments/tho40_estimate/README.md`, Method |
| sampling plan (stages A, B, anchors) | A: every node at depths 0-2 bounded, the depth-3 frontier saved; B: a hashed uniform sample of 400 (250) frontier nodes to their give-up, the farthest converged; total = top + frontier x mean subtree, the subtree read off a size curve in the shortfall fitted to a few complete ("anchor") subtrees; bootstrap over the sample | `experiments/wil50_feasibility/sampling/README.md`, "The tree estimate"; `experiments/estimates/README.md`, sko42 and sko49 sections |
| probes | a node's subtree estimated by drawing children level by level (`probe.py`) where the subtree is too large to complete | `experiments/estimates/README.md`, sko49 section |
| part-way projections | "rates" `S(d) = 1 + branched/bounded x kids x S(d+1)` and the gap fit on a prefix | `experiments/tho40b_analysis/estimator_score.py` |

### 2.7 How the variance is assessed

- **Legacy dives**: sd / sqrt(dives). "Read a single run's SE as a lower bound; compare independent seeds"
  (`experiments/knuth_estimator/README.md`, Results). tai50b's 115 dives: Hill tail index 0.37-0.45, below 1,
  so the mean does not converge and the dives give "a floor" (`experiments/estimates/README.md`, tai50b).
- **Dives runs** (`coord/dives.py`): bootstrap, 400 replications, dives resampled within strata and sampled
  strata with replacement, 5-95% band; delete-a-group jackknife over merged units, 20 groups; flags PART-WAY,
  SLOW PENDING, GAP, HEAVY TAIL (10 largest dives over half the rest), FEW DIVES (most strata one dive),
  SETUP-BOUND, DEEP TAIL (over 5% of dives at the deepest depth with at least 20 dives went on), WIDE
  (jackknife se over 25% of the rest); "dives going deeper, by depth (reached, went on)". Part-way, pending
  units' open nodes are imputed depth by depth from the merged units' (`rest_from`).
- What the band cannot see [m]: tho40-est2's 216-261 c7a CPU-day band did not cover the corrected 196 ("the
  bootstrap and the jackknife resample the dives, not the way they were made"); wil50-est-261124's range "is
  a jackknife over units, which cannot see depths no dive reached" (`experiments/estimates/README.md`, "Read
  first").
- **A second draw of the same frontier**: tho40-est3 against est2, sko42-est2 against sko42-est (3.3).
- **Replay on a finished run's tree** (`experiments/estimator_replay/`): `replay.py` takes a design's dives
  on a recorded node trace (or the website's tree shards) instead of solving, paying each node's recorded CPU
  once, 20 replications a row; reports median estimate/truth, 10-90%, the share within 20% and within 2x, and
  CPU spent / truth. `flow.py` replays the whole flow (solve to a share, Poisson sample of open nodes, dives
  under a total budget). `dive_budget.py`: with s_h the sd of a dive's CPU estimate in stratum h and c_h its
  cost, Neyman at fixed cost gives the budget for relative standard error e:
  `B = (sum_h s_h sqrt(c_h))^2 / (e T)^2`, printed for e = 0.25 as a share of the tree, with no memo ("as
  estimate.C runs"). `knuth_sim.py` (`experiments/tho40b_analysis/`): Knuth dives simulated on a complete
  trace, 100 repetitions, rules uniform / gap `10^(0.7 gap%)` / thesis g^q / oracle. `sanity.py` checks
  unbiasedness; `dnn_law.py` fits log(subtree CPU) on the shortfall within siblings.
- **Solved sample** (2.5) as an unbiased check; simulated on sko42 (`sample_sim.py`, 2,000 draws): 40/80/80
  nodes at depths 2/3/4 give 511 (413-626) against a truth of 493 for 173 CPU h.
- **Unit tests**: nug15 reads 0.96-1.01 of the truth on the mean in every mode; nug17 through the whole flow
  0.998 (`experiments/estimator_replay/README.md`, round 4; `tests/estimate_test.py`, `tests/dives_test.py`).

### 2.8 How an estimate run is organized on the cluster [m, specs and run records]

A committed spec (`infra/phase1/specs/*-est.spec`) launched with `infra/phase1/start.sh`; a `c7a.2xlarge`
coordinator on demand, workers in a Spot group that the coordinator starts after the root and stops at the
end; records in `infra/phase1/runs/RUN/` (`estimate.json`, `estimate.txt`, `readout.md`, `dives/`).

| run | spec line | workers | solve done at pause | open nodes sampled | dives | estimator CPU (setup, dives) |
|---|---|---|---|---|---|---|
| tho40-est (Nov 18) | `1:600:k1.5:0.2:qpb` | 128 c7a slots | 17,619 nodes, 114.3 h | 3,479 of 16,889 | 7,165 in 1,108 | 94.6 h (68.3, 26.3) |
| tho40-est2-261119 | `1:900:k1.5`, MIN_DIVES=5, depths 2:1,3:0.6,4:0.2,5+:0.03 | 2 (135 slots) | 18,767 nodes, 117.2 h | 6,307 of 18,578 | 24,106 in 2,575 | 373.2 h (156.4, 216.8) |
| tho40-est3-261119 | `DIVES=900:k1.5` FROM est2 | 2 | (est2's) | 6,240 of 18,578 | 33,655 in 2,574 | 293.0 h (149.9, 143.1) |
| tai50b-est-261119 | `1:600` (survivor, b = 0.4) | 2 | 1,117 nodes, 32.8 h | 282 (all) | 7 in 7 | 37.5 h (28.0, 9.5) |
| sko42-est-261121b | `0.3:900:k1.5`, as est2 | 4 | 7,793 nodes, 46.7 h | 2,246 of 6,701 | 13,949 in 382 | 70.0 h (28.7, 41.2) |
| sko42-est2-261122 | `DIVES=900:k1.5` FROM it | 4 | (the same) | 2,169 of 6,701 | 13,183 in 377 | 69.2 h (28.8, 40.4) |
| wil50-est-261124 | `1.5:900:k1.5`, as est2 | 4 | 17,309 nodes, 298.0 h | 4,525 of 18,597 | 10,264 in 958 | 339.7 h (197.0, 142.7) |
| sko49-est-261204 | `10:900:a0.03`, MIN_DIVES=2, depths 2:1,3:0.15,4:0.1,5+:0.03 | 6 x c7a.12xlarge (295 slots) | launched Dec 4 05:02 UTC; no result in the repository | | | planned 1,000-1,500 h [e] |

(Each row: the run's `estimate.txt`; tho40-est from `infra/phase1/runs/tho40-est-dives/estimate.txt` and
`experiments/tho40_est_diag/README.md`; sko49 from `specs/sko49-est.spec` and `runs/sko49-est-261204/launches.tsv`.)

---

## 3. The record: estimates made, and what the trees cost

### 3.1 Table of estimates against runs

"Actual / estimate" above 1 means the estimate was low. Actual CPU: `infra/phase1/runs/RUN/results.txt`
"Total Time" / 3600. CPU units differ between rows and are named.

| problem | date, estimate (method) | estimate, with its range | run of record: nodes, CPU [m] | actual / estimate | source |
|---|---|---|---|---|---|
| tai50b | Nov 8, Knuth, marginal sampler, 20 dives, nug30 recipe | 1.8e10 +- 1.7e10 nodes, 1.8e11 +- 1.7e11 Xeon CPU-s; 7.6e9 without the largest dive | not comparable: no run under those settings | - | `experiments/tai50b_feasibility/NOTES.md` s.4 |
| tai50b | Nov 8, the same, DNN to depth 9, give-up 600, 10 dives | 5.1e7 +- 2.2e7 nodes, 4.1e9 +- 3.0e9 CPU-s | not comparable | - | ibid. s.5 |
| tai50b | Nov 10-11, the same settings, 115 dives pooled | 7.7e9 +- 4.0e9 nodes, 1.2e11 +- 6.8e10 CPU-s, "a floor" | not comparable | - | `experiments/estimates/README.md`, tai50b |
| tai50b | Nov 16, bound lab E2: 275 Knuth dives + a model, cut-phase recipe | 12,023 nodes (5,786-19,493), 117 cloud-box core-hours (75-164); author's range 60-250; plan "about 140 c7a core-hours (60-350)" | tai50b-261116 (Nov 17): 8,216 nodes, 477,579 CPU s = 133 c7a h | CPU 0.95 against 140 [d]; nodes 0.68 against E2 [d] | `experiments/bound_lab/tai50b_size/README.md`, Answer; `docs/next_runs.md`, tai50b |
| tai60b | Nov 16-17, bound lab E2: path measured, 267-269 Knuth dives off it | 29,357 nodes (21,502-38,340); 279 cloud-box core-hours (202-363; author's 150-600); "about 400 on c7a or m7a (200-850)" | tai60b-261117 (Nov 18): 331,149 nodes, 12,948,961 CPU s = 3,597 m7a h | nodes 11.3 [d]; CPU "11 times" (docs), 12.9 against 279, 9.0 against 400 [d] | `docs/next_runs.md`, tai60b; `experiments/tai60b_postmortem/README.md` |
| tho40 (old recipe) | Nov 8, gap fit on a 5 h trace + depth-2 sweep | 6e5-3e6 nodes, 0.9e6-4e6 laptop CPU s | tho40-b, stopped Nov 16 unfinished: 3,325,118 nodes, 134.7 c7a CPU-days, 61,541 open | above the range's top, tree not closed | `experiments/tho40_estimate/README.md`; `docs/next_runs.md`, For the launcher |
| tho40 (tho40-b's recipe) | Nov 15, Knuth q = 10, 12 strata, 3,322 dives | 3.4e7 nodes (2.5e7-4.5e7), 1,310 c7a CPU-days (1,049-1,614), "read as likely low"; bound lab's 48 dives: 1,036 (se 463) | never run to the end | unverified | `experiments/tho40b_analysis/knuth_tho40/README.md`; `experiments/bound_lab/tho40_dives/README.md` |
| tho40 (tho40c) | Nov 16, bound lab dives, comb arm, 39 dives | 215 c7a CPU-days (se 82), 1.87M nodes (se 0.74M); planned "110-215" | tho40-261122 (Nov 22-23): 2,720,424 nodes, 24,460,549 CPU s = 6,795 c7a h = 283 CPU-days | CPU 1.32 against 215, 2.6 against 110 [d] | `docs/next_runs.md`, "Settled on the subtree", "tho40: solved" |
| tho40 (tho40c) | Nov 18, tho40-est, `k1.5`, 20% by QPB | 4,504.5 CPU h (3,502.0-5,552.9), 1,867,154 nodes (1,247,606-2,604,761); diagnosis: 190 CPU-days (140-250) | the same run | CPU 1.51, nodes 1.46 [d]; above the 95% end | `runs/tho40-est-dives/estimate.txt`; `experiments/tho40_est_diag/README.md` s.4 |
| tho40 (tho40c) | Nov 19, tho40-est2 | 5,727.7 CPU h (5,182.1-6,255.2), 2,072,449 nodes (1,754,138-2,449,668); corrected for cold strata: 196 CPU-days, "about 4,700 CPU h" | the same run | CPU 1.19 as read, 1.45 corrected [d]; above the band | `runs/tho40-est2-261119/estimate.txt`; `experiments/estimates_nov19/README.md` |
| tho40 (tho40c) | Nov 19, tho40-est3 (est2's frontier, estimator fixed) | 6,844.1 CPU h (5,408.9-8,762.9), 3,704,675 nodes (2,217,977-5,681,566) | the same run | CPU 0.99, nodes 0.74 (docs) | `runs/tho40-est3-261119/estimate.txt`; `docs/next_runs.md`, "Against the estimates" |
| sko42 (C, zone 0.010) | Nov 12, sampling plan | 8.0e4-1.2e5 DNN nodes, 506-549 cloud core-hours (370-710 at the 95% ends) | no finished run at 0.010: its tree "about 2,200-2,600 CPU h" [e], or "960-1,000 that 0.010 would take without its failures" [e] | "low by about 1.8-1.9x" (docs); "four to five times" by the other figure | `experiments/estimates/README.md`, sko42; `experiments/estimates/sko42/zone_nov19/README.md` |
| sko42 (sko42.par) | Nov 21, sko42-est-261121b, `k1.5` (after the run: a validation) | 324.1 CPU h (273.1-403.7), 101,840 nodes (82,620-133,639) | sko42-261120b (Nov 20): 128,431 nodes, 1,941,536 CPU s = 539.3 h | CPU 1.66, nodes 1.26 [d] (docs: estimate 0.60 and 0.79 of the truth) | `runs/sko42-est-261121b/estimate.txt`; `experiments/estimates_nov19/README.md` |
| sko42 (sko42.par) | Nov 22, sko42-est2-261122, the same frontier dived again | 3,356.7 CPU h (366.9-8,789.7), 286,036 nodes (113,299-523,320); HEAVY TAIL, WIDE | the same run | CPU 0.16, nodes 0.45 [d] (the estimate 6.2x high) | `runs/sko42-est2-261122/estimate.txt` |
| wil50 | Nov 7, Knuth, marginal sampler, 15 dives | 9.0e5 +- 4.7e5 nodes, 2.1e7 +- 1.0e7 Xeon CPU-s; "this sample is low" | other settings | - | `experiments/knuth_estimator/README.md`, wil50 |
| wil50 | Nov 8, sampling plan, anchors | 4.9e5 DNN nodes (2.8e5-7.5e5), 1.1e7 CPU s = 3,070 core-hours; per-level model 3.0e6 (1.1e6-5.5e6), 6.7e7 CPU s | older settings | - | `experiments/wil50_feasibility/sampling/README.md`, "The tree estimate" |
| wil50 | Nov 10-11, refit with seven measured subtrees | fit 1.2e6 nodes (6.1e5-1.9e6), 7,500 core-hours; fit with scatter 2.1e6 (1.1e6-3.3e6), 13,200; per level 3.0e6 (1.1e6-5.5e6), 18,600 | wil50-261126 (Nov 26-Dec 1): 3,269,588 nodes, 108,423,880 CPU s = 30,117.7 c7a h, 125 h 13 min wall | 4.0 / 2.3 / 1.6 against 7,500 / 13,200 / 18,600 [d]; docs: "low by 2.3-4x at least" | `experiments/estimates/wil50/refit.txt`; `runs/wil50-261126/readout.md`; `docs/next_runs.md` table |
| wil50 | Nov 24, wil50-est-261124, `k1.5`, 1.5 h solve | 10,145.1 CPU h (7,012.6-14,442.8), 1,023,113 nodes (774,324-1,309,296); spec: "1.0 to 1.7 times" the tree | the same run (its recipe plus strong branching at depth 1) | CPU 2.97, nodes 3.20 [d] | `runs/wil50-est-261124/estimate.txt`; `specs/wil50-est.spec` |
| sko49 | Nov 6, 12 random depth-3 nodes scaled | 6.4e8 laptop CPU s = 3.6e5 cloud core-hours | no run yet | - | `experiments/estimates/README.md`, sko49 |
| sko49 | Nov 13, sampling plan, arms C and Cw | C 48,000-56,000 cloud core-hours (23,000-100,000); Cw 37,000-41,000 (17,000-65,000), 4.8e6-6.0e6 DNN nodes | no run yet | - | ibid. |
| sko49 | Dec 4, four readings for the next recipe | about 17,000; about 31,000; 40,000-70,000; 85,000-165,000 CPU h | estimate run sko49-est-261204 launched Dec 4; no result in the repository | - | `docs/next_runs.md`, "How long sko49 would take" |
| tai50b (known tree) | Nov 19, tai50b-est-261119, survivor b = 0.4 (validation) | 4,076 nodes, 77.2 CPU h; band collapsed to a point; jackknife se 13.7 h | tai50b-r9: 6,629 nodes, 419,520 CPU s = 116.5 h | estimate 0.61 of the nodes, 0.66 of the CPU (docs) | `experiments/estimates_nov19/README.md` |

Small-instance checks of the legacy estimator [m] (`experiments/knuth_estimator/README.md`, Results): QPB
only, 2,000 dives from level 2: nug12 597 +- 12 against 592; nug15 4,610 +- 189 against 4,786; nug18 219,331
+- 18,172 against 240,357; nug20 586,210 +- 32,378 against 656,094. DNN recipe, 200 dives: nug30 QPB score
2,755 +- 796 against 3,820 (one dive in 200 reached level 4); marginals a = 1, mix 0.1: 3,665 +- 1,037.

### 3.2 The misses and their documented reasons

**tai60b, 11 times low** (`experiments/tai60b_postmortem/README.md`, "Why the estimate missed" [m]).
1. No dive went more than three levels below its start; the subtrees that hold the cost are 12 (depth 3) and
   17 (depth 7) levels deep. A dive reaches the bottom only by taking a surviving child at every level (1 in
   6 to 8 of the chain node's children, 1-7% of nodes below), "and nothing in the dives biased them toward
   the survivors".
2. "It estimated another tree": another line at depth 2 (r12 against the run's r1), the bound lab's build and
   `kidW.par`, not `recipes/tai60b.par`.
3. The tree is two chains (44:45 and its mirror 44:58, 99.95% of the tree); two branchings (depth 3, r6: 44%
   of the CPU; depth 7, c54: 24%) decide two thirds of the cost.
Level table in the layout of thesis Table 4.1: `experiments/tai60b_postmortem/actual_vs_estimated.txt` (the
run's levels 9-14 hold 65% of its time; the estimate put 65% at levels 0-8). Replay: the 2000 design gives
5-9% of tai60b's CPU "at any number of dives" (`experiments/estimator_replay/README.md`, Results).

**tho40.**
1. Nov 8 (6e5-3e6 nodes): made from a 5-hour prefix of a depth-first search; "both estimators read low until
   the run is about half done, by 2 to 5 times early on: the subtrees that finish first are the small ones"
   (`experiments/tho40b_analysis/README.md`, "Estimating part-way": prefix 5% reads 0.06-0.20, 50% 0.59-0.73).
2. Nov 15 Knuth (1,310 CPU-days): on a subtree of known size "the same estimator read 0.53 of the nodes and
   about 0.47 of the CPU after 173 dives"; probable cause "how a dive weights children: by a predicted bound
   (the parent's bound plus the parent's QPB increment U_ij), not by each child's own bound"
   (`knuth_tho40/README.md`). Hence `QAP_EST_CHILD_QPB`.
3. tho40-est (4,505 h, 1.51x low [d]): setup took 68.3 of 94.6 estimator CPU h; 828 of 1,108 dived strata
   got one dive; seven dives carry 52% of the nodes; depth-6 se 40% (`experiments/tho40_est_diag/README.md`
   s.3). The diagnosis concluded "4,504 CPU h is not a floor" and gave 140-250 CPU-days; the run took 283.
4. tho40-est2 (5,728 h): read **high** by about a fifth through a bug: 2,795 of 6,307 strata (44%) had their
   Knuth dives' first step bounded cold (first child's CPU 2.07x, 3.45x, 4.55x the warm strata's at depths
   2, 3, 4; branching 12.8% against 8.2% at depth 3). Corrected: 196 c7a CPU-days, which is 1.45x low [d].
5. tho40-est3 (6,844 h, 0.99): the fixed estimator on the same frontier; HEAVY TAIL (10 largest dives 52% of
   the rest's nodes, 35% of its CPU). Against the solved sample (tho40-tune base): depth-3 open nodes 4,481
   by the dives against 5,534 (3,882-7,308) solved (0.81); depth 4, 803 against 275 (205-354), "2.9x the
   solved sample's, outside it". And the run branched on another root row (r2 by strong branching; the
   estimates r26; the root study put r2's tree at 0.71 of r26's): "No tree under r26 with these settings was
   run, so what strong branching at the root and depth 1 did is not measured" (`docs/next_runs.md`).

**sko42.**
1. Sampling plan (506-549 core-hours for zone 0.010): low by 1.8-1.9x (or 4-5x); no specific cause is
   written; `zone_nov19/README.md` notes that part-way imputations run low because "closed subtrees are the
   small ones" and that failed pooled solves grew tails in the 0.010 run.
2. sko42-est-261121b (0.60), `est_vs_solve.py` on 2,246 sampled open nodes [m]: the sample of open nodes is
   not the problem (their true subtrees weighted give 514 against 493, +4%); the dives miss the large
   subtrees (from depth-2 open nodes 0.42 of the CPU, depth 3 0.63, depth 4 0.80; no dive below depth 6, the
   tree reaches 9 and more); and a node bounded by the estimator costs 0.79 of the same node in the solve.

**wil50, 2.97x low on CPU, 3.20x on nodes [d]** (`experiments/estimates/README.md`, "Read first", written Nov
29 at 1.74x with the run unfinished).
1. "The top of the tree was right and the tail was missed": depths 2-5 within 10% in nodes; at depth 7 the
   run already had 424,836 nodes against the estimate's 63,164 (6.73), and 179,551 at depths 8-12 against 0.
2. "The importance sampling did not bias the dives deep": dives went on at depth 5 in 62 of 3,363 (1.8%)
   where the tree branches at 3.06%; g comes from QPB bounds, which "barely differ between children".
3. "The tail rests on two dives": 153 dives reached depth 6, 2 went on, none passed depth 7.
4. The DEEP TAIL flag did not fire (2 of 153 is 1.3%, under its 5%): "A fraction says nothing when the count
   is 2."
5. The mechanism, quantified (`experiments/estimator_replay/README.md`, round 5): a `k1.5` dive steps into a
   child that branches about as often as uniform choice (sko42 depth 5: 0.017 against the ideal 0.16; wil50
   depth 7: 0.017 against 0.22). On the finished wil50 tree `k1.5` is unbiased (mean 1.02) but needs 4.7
   times the tree (19,329 dives) for a 25% standard error (round 6): "k1.5's miss was its spread".
6. Recipe difference: the run added strong branching at depth 1 (depth 1's CPU 103 h against 6), "which ...
   may shift the shares of depths 2-3, but not a tail six times deeper than estimated".
7. Earlier sampling-plan figures (7,500-18,600): the anchors' size curve; "no sampled node is beyond 343
   short" (the far tail unobserved); `docs/next_runs.md` adds that the run was "on a better recipe".

**The design's record as the repository states it** (`experiments/estimates/README.md`, "Read first"): all
`k1.5` from a partial solve's frontier: tho40 0.99, sko42 0.60, wil50 "at most 0.57" (final 0.34 [d]).

---

## 4. What the replay studies conclude about accuracy at a budget

All from `experiments/estimator_replay/README.md` (rounds 1-6) and `out/*.md`; 20 replications a row;
"budget" = CPU spent as a share of the tree's CPU; ratios are estimate / truth for CPU [m, on recorded trees].

**The 2000 design (y2000, g^q of the child's own QPB bound, k = 3) on a DNN tree.**
- tai60b-261117 (331,149 nodes, 3,597 CPU h): 20,000 dives (2.6% of the tree): median 0.09 (0.06-0.12), 0%
  within 2x; deepest level reached 7 of 57. "Today's estimator is not fit for these trees, at any number of
  dives."
- tai50b-261116: 0.26-0.51 at 10-30%; a median of 0.68 "even after 200,000 dives" (round 4).
- tho40ab-0 (shallow, bushy, 22,439 nodes): 0.99-1.03 at 20-30% of the subtree, 77-100% within 20%. "A
  shallow, bushy tree is the case Knuth's dives were made for."

**Survivor dives, relative weights, on tai60b (rounds 1-2).**

| design | budget | median | 10-90% | within 20% | within 2x |
|---|---|---|---|---|---|
| surv (uniform) | 10% | 0.32 | 0.23-0.69 | 5% | 15% |
| survq, q = 1 | 30% | 0.87 | 0.74-1.31 | 60% | 100% |
| split-short-s90, q = 1 | 30% | 0.90 | 0.79-1.03 | 75% | 100% |
| split-short-s90, exp(0.4 x) | 30% | 0.92 | 0.85-0.99 | 90% | 100% |
| split-short-s80, oracle weights | 10% | 1.01 | 0.84-1.11 | 95% | 100% |

"A trustworthy estimate of a tai60b-like tree costs 20-30% of the tree", so "the estimate run should be the
start of the solve".

**The flow as built (round 3, `dive_cost.py`)**: every open node bounded and 2 pilot dives each costs 71-94%
of the tree on tai50b and tai60b; hence sampling the open nodes (round 4): tho40ab-0, solve 2%, sample 20% by
QPB, Knuth, 10% budget: 0.98 (0.85-1.22), 85% within 20%; tai60b, solve 10%, sample 10%, survivor, 20%
budget: 0.84-0.88, 70% within 20%; tai50b: "no design within 20% more than 25% of the time".

**The law and absolute weights (round 5, Nov 29).** Within siblings, log(subtree CPU) is linear in the
shortfall s, slope beta steady across depths in objective units: 0.027-0.031 on nug30, sko42, sko49 and
wil50 (doubling every 23-26 units; within-parent R^2 0.78-0.84 pooled), about 0.001 on tho40, no steady
value on tai60b (R^2 0.21). Dive CPU for a 25% relative standard error, share of the tree (`dive_budget.py`):

| tree, strata | k1.5 | survivor exp(0.4 s/median) | survivor exp(beta s) | oracle |
|---|---|---|---|---|
| sko42-261120b, 12 at depth 1 | 0.95 | 0.13 | 0.023 | 0.002 |
| sko42-261124, 12 at depth 1 | 2.20 (mean 0.80: tail unseen) | 0.098 | 0.019 | 0.002 |
| tho40ab-0, 31 at depth 3 | 0.12 | 0.029 | 0.021 | 0.001 |
| nug30-c7a, 9 at depth 1 | 21 | 0.026 | 0.015 | |
| tai60b-261117, 12 at depth 3 | (tail unseen) | 1.8 | 1.2 | |

sko42-261120b, k = 1, beta from the other run: at 10% of the tree 0.94 (0.84-1.24), 80% within 20%, all
within 2x, where k1.5 read 0.78 (20% within 20%); at 20%, 0.98, all within 20%. A survivor dive costs "about
2.7 CPU h" on wil50's levels against "well under a minute" for a k1.5 dive.

**wil50-261126 whole (round 6, Dec 3; `out/wil50_261126_law.md`)**: the tree `k1.5` missed.
- `dive_budget.py`, k = 1: `surv:a0.027` mean est/true 1.00, 25% rel. SE for 0.9% of the tree (47 dives of
  5.617 CPU h); `knuth:1.5` mean 1.02, 4.686 times the tree (19,329 dives).
- `replay.py`, `surv:a0.027`:

| k | budget | median est/true CPU | 10-90% | within 20% | within 2x |
|---|---|---|---|---|---|
| 1 | 3% | 0.95 | 0.86-1.19 | 90% | 100% |
| 2 | 3% (3.8% spent) | 1.01 | 0.83-1.27 | 75% | 100% |
| 1 | 10% | 1.02 | 0.96-1.05 | 100% | 100% |
| 2 | 10% | 0.99 | 0.96-1.05 | 100% | 100% |

  This is the "at 3% of the tree 75-90% of 20 replications within 20%, all within 2x; at 10% all within 20%".
- `flow.py --grid law`, dives `a0.03` (sko49's beta, not this tree's), open nodes sampled uniformly: every
  row 0.99-1.04 at the median, widest 0.88-1.18, all within 20%, at 0.098-0.673 of the tree spent; `k1.5` in
  the same flow "0.88-1.05" at the median (README, over both sampling rules; 0.90-1.05 on the uniform rows of
  `out/wil50_261126_law.md`), 70-100% within 20%, one row 90% within 2x (0.86-2.14).

**Limits the sources state.** The replay "can only follow the recorded tree, so it says nothing about
settings"; it pays each node once where estimate.C has no memo across dives (`dive_budget.py` prices that);
"What the replay cannot see: the dives as estimate.C runs them on workers (`QAP_EST_SURV`, its first run at
scale), and sko49's tree under its own recipe"; tai-b chain trees are not helped by the law.

**Simulation on tho40 subtrees** (`experiments/tho40b_analysis/README.md`, `knuth_sim.py`, 100 reps): CPU
est/true on tho40ab-32 with 1,000 dives: uniform 0.82 (0.62-1.06); thesis q = 2 0.86 (0.71-1.68); q = 10
0.96 (0.83-1.26); gap rule 0.98 (0.89-1.16). On 26 complete depth-2 subtrees of tho40-b: gap rule or q = 10,
"about 1,000 dives for +-15% in CPU; q = 2 needs about three times the dives".

---

## 5. Estimates used for tuning in 2026 (the parallel to thesis 4.4)

| decision | how it was decided | figures | source |
|---|---|---|---|
| tai50b: DNN through depth 9, give-up 600 (Nov 8) | two Knuth estimates, as the thesis compared strategies | 1.8e11 -> 4.1e9 CPU-s ("45x"); levels 5-8 hold 9x-3,500x fewer nodes; **revised Nov 11**: with 115 dives the tuned settings give 1.2e11, "the same order as the base. Whether the tuning helps is not settled by these dives" | `experiments/tai50b_feasibility/NOTES.md` s.5; `experiments/estimates/README.md` |
| tho40: the cut-phase block (zone 0.06, then comb) | Knuth dives per arm on the same strata and seeds, same-path pairs | zone 0.06 226 c7a CPU-days (se 39) against base 1,308 / 1,036: "5.8x less CPU"; comb/zone 0.49 on 34 same-path pairs; **then confirmed by solving one subtree**: 3.2x and 8.1x less CPU | `experiments/bound_lab/tho40_dives/README.md`; `docs/next_runs.md`, "Settled on the subtree" |
| the estimator's own exponent | simulation on a finished subtree, "q chosen on the subtree, as the thesis chose it on nug25" | q = 10 (laptop study, bound lab dives); later beta = 0.03 from finished trees' law | `experiments/tho40b_analysis/README.md`; `estimator_replay` round 5 |
| sko42: arm C (`cut.zone = 0.010`) over A, B (Nov 12) | matched complete subtrees and the sampling plan under B and C | C 506-549 against B 603-668 core-hours; C beat B by 21-39% on five nodes | `experiments/estimates/README.md`, sko42 |
| sko49: arm Cw (`cut.zone = 0.018`) (Nov 13) | 11 anchor nodes probed under both arms, paired resampling | Cw / C 0.74-0.77 (0.50-1.18); cheaper in 88-95% of draws | ibid., sko49 |
| tho40: keep tho40c (Nov 20) | **tuning run** tho40-tune-261119, 137 sampled nodes (48 at depth 3, 89 at depth 4), four arms | base 5,808 CPU h weighted; xbar4 1.04x (0.98-1.09); cross5 1.61x (1.57-1.67); z03 1.05x (1.03-1.08) | `experiments/estimates_nov19/README.md`, "The arms' result" |
| wil50: keep both candidates (`branch.xbar_lines = 2`, the cut-phase pair) (Nov 25-26) | **tuning run** wil50-tune-261125, 133 depth-4 nodes of wil50-est-261124's frontier | both 1,791.7 CPU h weighted; noxl2 1.07x (1.02-1.14); nogap 1.16x (1.13-1.18); neither 1.25x (1.20-1.32) (`paired.py` rerun here on the committed records); `defaults.txt`: "0.80 of wil50_d2r10's CPU on 133 depth-4 subtrees" | `specs/sko49-tune.spec`; `infra/phase1/recipes/defaults.txt` |
| sko49: which of base / xl2 / r12 / r12g (planned) | tuning run sko49-tune-261205 from sko49-est-261204's pause; "The run of record takes the best arm, its size the estimate times that arm's ratio to base" | not run in the repository | `specs/sko49-tune.spec`; `docs/next_runs.md` |

Decided by whole-tree A/Bs or matched runs, *not* by estimate (for contrast): rule 9 replacing rule 2 at the
bottom (`tai50b-r9`: -19% nodes, -12% CPU, `docs/estimates_plan.md` H-rule2); `cut.zone = 0.025` on sko42
(0.65 of the CPU on closed subtrees); strong branching + rule 10 on sko42 (sko42-261124: 0.61 of the CPU);
rule 12 on sko42 (1,003,329 against 1,117,319 CPU s, `defaults.txt`).

Why paired subtrees replaced paired estimates: "Two estimates of a tree, one per setting, cannot separate a
10% effect: each is known to about 7%" (`estimates_nov19`); "A whole-tree estimate's error swamps a 10-20%
settings effect" (`docs/estimates_plan.md`, 2a). In 2000 the estimate itself was the tuning instrument (a 42%
change); in 2026 the estimate supplies the frontier and the size measure, and the comparison is solved.

What the estimator no longer reports that the thesis used for tuning: the per-level strategy frequencies
(Table 4.6) and relative-gap mean/sd (Table 4.7). The dives run's `results_estimate.txt` gives level, nodes,
%fathom, %c.elim and time (Table 4.5's columns) only (`coord/dives.py`, `estimate_results`).

---

## 6. 2000 against now

| | 2000 (thesis ch. 4) | now (`latest/estimate.C`, `coord/dives.py`), as specified for sko49 |
|---|---|---|
| bound that shapes the tree | QPB at every node | DNN bound (with cut phases) on every node QPB does not fathom; 93-99% of a depth's nodes fathomed |
| exact top | breadth-first to NBFS = 3 inside the estimator | a real solve for a wall-clock budget (0.3-10 h), then a pause; its open nodes at several depths are the strata |
| start of a dive | one level-NBFS node drawn by g^q | every sampled open node is its own stratum; open nodes sampled by depth with probability pi, weighted 1/pi |
| step of a dive | one child, drawn by g^q; the child bounded | all children bounded as the search bounds them; non-branching ones counted exactly; one survivor drawn |
| weight | `g_i^q / sum g^q`, g the relative gap of a predicted QPB bound, q = 1.5-2 | `exp(beta s)`, s = cutoff - the child's own DNN bound in objective units, beta 0.03 (grid instances), with a 10% uniform share |
| what the weight costs | nothing extra (dual information) | nothing extra either, but a step costs a whole level of children |
| dives | 10,000 | a few per stratum (2 at least); 47 dives for a 25% se on wil50's tree by replay |
| cost of the estimate | not stated | 2,000-3,000 CPU h planned for sko49 [e], "a few %" of the run; replay rows at 3-10% of the tree |
| allocation | none (one pool of dives) | pilot, then Neyman at fixed cost per stratum; a decision point at 15% |
| error assessment | none printed in the thesis; actual-vs-estimated tables on solved instances (Tables 4.1-4.3) | bootstrap 5-95%, jackknife over units, flags; replay on finished trees with 20 replications; second draws; solved samples |
| guard against rogue dives | `ignore_depth` ("throw out dives greater than") | none of that kind; HEAVY TAIL / WIDE flags |
| per-level output | nodes, fathom, elim, time; strategy use; gap mean and sd | nodes, fathom, elim, CPU by depth; done and rest apart |
| use for tuning | compare two estimates under two parameter sets (42% apart) | the estimate's paused frontier feeds a tuning run: arms solve the same sampled nodes, compared node by node |
| record | nug12-22 within about 10%; nug30 1.17 on nodes, 0.87 on time [d] | `k1.5`: 0.99, 0.60, 0.34 [d] of the truth on tho40, sko42, wil50; `a0.03`: replay only so far |
| parallelism | one process (10,000 dives) | one dives unit per open unit of the paused solve, on the solve's own Spot workers |

---

## 7. Uncertain or contradictory in the record

1. **No 2002 paper in the repository.** The nug30 predicted-vs-actual comparison is assembled here from
   thesis Tables 4.9 and 5.7/5.12; the thesis never states it, and the estimate's time unit is inferred.
   The run's parameters (Table 5.11, gap 0.24 for strategy II) are not those of estimate 2 (Table 4.8, 0.22).
2. **Thesis inconsistencies.** nug30 time 218,823,577 (Table 5.7) against 218,366,867 (Table 5.2). nug20
   754,763 nodes (Tables 4.1, 4.3) against 701,026 (Table 5.2). Table 4.3 is said to use q = 1.5 and NBFS = 3,
   but its nug20 row equals Table 4.1's q = 0 row digit for digit. Text says "parameters of Figure 4.4 ...
   Figures 4.5 - 4.7" for Tables 4.4-4.7, and "approximately times that spent at level 8" lacks its number.
   Table 4.2 shows estimated nodes at level 9 while the text says none deeper than level 10.
3. **wil50's final ratio is nowhere written.** The docs say "1.74 and 1.76 times" (run unfinished), "ran to
   1.7 times its k1.5 estimate" and "missed by 1.7x and more" (`estimator_replay` round 5, `docs/next_runs.md`);
   the finished run gives 2.97 on CPU and 3.20 on nodes [d]. `experiments/estimates/README.md` still says "the
   run is unfinished, so every ratio above is a floor" and "wil50 at most 0.57".
4. **wil50-261126's node count**: 3,269,588 (`results.txt`, readout, replay) against 3,269,975 "the tree the
   coordinator published" (`docs/next_runs.md`). CPU 30,117.7 h (readout), 30,117.2 (replay of shards),
   30,118 (`next_runs.md`).
5. **wil50 tuning ratios**: `docs/next_runs.md` says the arm without `branch.xbar_lines = 2` "took 1.09 of
   the CPU there, the arm without the cut-phase pair 1.17"; `specs/sko49-tune.spec` says 1.07x and 1.16x
   (1.25x without both), and `paired.py` on the committed records reproduces 1.07 / 1.16 / 1.25.
6. **tho40-est3's 0.99 is not clean evidence.** The fixed estimator read *higher* than est2 (6,844 against
   5,728) where the cold-strata correction predicted lower (about 4,700); est3 carries HEAVY TAIL; the solved
   sample puts its depth-4 strata 2.9x high and its depth-3 strata at 0.81; the run branched on another root
   row. The docs record all four facts but still list tho40 as "0.99" in the design's record.
7. **sko42-est2-261122** (the same frontier and settings as sko42-est-261121b) read 3,356.7 CPU h (366.9-
   8,789.7), 6.2x the truth, with one dive 85% of the rest's CPU. No README discusses this reading; only its
   readout. It is the "now and then very high" half of Knuth's warning, and it means the 0.60 of the first
   draw is one draw of a wide distribution.
8. **sko42 under zone 0.010 has no measured truth**: "about 2,200-2,600 CPU h" and "960-1,000 that 0.010 would
   take without its failures" are both [e] in the same README, so the sampling plan's miss is 1.8-1.9x or
   4-5x depending on which is taken. Within `estimates_nov19`, the dives alone are "0.54" (table) and "0.56"
   (text) of the truth.
9. **tai60b**: the estimate's source (`experiments/bound_lab/tai60b`) is on branch `claude/cool-babbage-ilnogj`,
   not on main. Dive counts 284 (`docs/next_runs.md`), 269 and 267 (postmortem, corrected Nov 21); "two
   levels" (`docs/estimates_plan.md`, still) against "three levels" (postmortem). "11 times" holds for nodes;
   for CPU it is 9.0 or 12.9 [d] depending on whether 279 cloud-box or "about 400" m7a core-hours is the base.
10. **CPU units are mixed** across the record: Xeon cloud-box, c7a, m7a, M2 Pro laptop; conversions used are
    1.4 (tai50b, "if this box's 0.70 of a c7a ... carries over"), 1.29 (tho40 dives, "one 40-node
    comparison"), 2.23 (laptop to c7a, tho40 Nov 15). wil50's sampling-plan core-hours assume 22.5 CPU-s per
    DNN node; the run's mean is 33.2 c7a CPU-s per node [d], so the per-level model's 3.0e6 nodes was within
    10% of the run's 3.27e6 while its 18,600 core-hours was 1.6x low [d].
11. **The estimator bounds a node cheaper than the solve does**: 0.79 (sko42), 0.80 (tai50b), 0.81 (tho40
    depth 3) of the same node's CPU, cause not found ("Whether the work or its timing differs, the DNN
    iterations would say"); sko42-est2's DNN trace was collected for this, and no conclusion is recorded.
12. **Run-to-run CPU noise**: "the same nodes cost 13-20% less CPU in one run than in the other" (tai50b)
    against "the same to 1%" (sko42-261120 and 261120b). Bears on every CPU ratio under about 20%.
13. **Is the estimate the start of the solve?** `docs/estimates_plan.md`, `coord/dives.py` and
    `estimator_replay` round 1: "the estimate run should be the start of the solve". `experiments/estimates/
    README.md` (Nov 29): "The estimate stays an estimate: a run of its own, thrown away, not the start of a
    solve"; `sko49-est.spec`: "the solve left paused and not resumed".
14. **The Nov 29 recommendation "count the tail, not its fraction"** (call a depth with fewer than about 30
    continuing dives unmeasured) is not in `coord/dives.py`: `flags()` still tests the 5% fraction at the
    deepest depth with at least 20 dives.
15. **The memo** (a node two dives pass through bounded once, `docs/estimates_plan.md` 2b item 4) is listed
    among the estimator changes but `estimate.C` re-bounds on every dive ("its children, again");
    `replay.py`/`flow.py` pay each node once, `dive_budget.py` does not.
16. **`a0.03` has no run of record behind it.** Its accuracy figures are all replays on recorded trees
    (two sko42 trees, tho40 subtrees, nug30, wil50); sko49-est-261204 is its "first run at scale" and its
    result is not in the repository as of this checkout. beta for sko49 (0.0297) comes from 13 depth-3 anchor
    subtrees under an older recipe (Cw).
17. **tai-type trees have no working design**: the law does not hold on tai60b (R^2 0.21), survivor dives
    need 20-30% of the tree, and for tai50b "the solve is the estimate".
18. **Dates**: `experiments/estimates/README.md` cites the replay as "Nov 17"; the replay README is dated
    Nov 18. tho40-b's Knuth study used q = 10 in `estimate.par`, while `docs/estimates_plan.md` describes
    "today's" estimator as q = 1.5; both are true of different runs.
19. **tai50b's Nov 8 tuning by estimate was withdrawn** (45x became "the same order"), the one case in 2026
    where a pair of whole-tree estimates was used as the thesis used them and then failed a larger sample.
