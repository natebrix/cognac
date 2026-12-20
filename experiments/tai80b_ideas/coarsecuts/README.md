# Coarse (cluster-level) inequalities and larger-support membership rows at the root (Dec 20, 2026)

Question: where does the root gap of the tai-b instances live, and can exact combinatorics on
cluster membership supply inequalities the DNN + regional triangles lack?

**Short answer.** The gap of tai35b (the one small instance here with a converged root and a real
gap, 0.89%) lives in the membership moments of the production regions, and the rows that close it
are the triangles' own generalisation to more than three facilities:

    (b.z - k)(b.z - k - 1) >= 0,   z = the 0/1 membership of the facilities in one region,
                                   b in {-1, 0, 1}^n with 4 or more nonzeros, k = floor(b.p) at the iterate

(hypermetric rows; three nonzeros give the four triangle types). They need no combinatorial
minimum, they are rows on the same moments (p_i, W_ij) of the same regions, and they go through
`CutProjector` unchanged. Separated by local search, 300 new rows every 100 steps next to the
1,000 triangles, they raise the certified tai35b root bound from 280,963,277 (control) to
282,519,173 after 4,500 more steps: **+1,555,897 = 62% of the root gap**, for 18% more CPU, and
still rising. On tai40b (a root still climbing) the same rows give +543,262 after 1,500 steps at
equal CPU; on tai30b, which has no gap, nothing (-4,441). The exact coarse QAP inequality
(family b) is also violated at the tai35b root (by 50% of the gap) and pricing it gives +464,630
(18% of the gap) at the same 4,500 steps, but the hypermetric rows subsume it: at their iterate it
is no longer violated. Single-cluster crossing flows (a), 3- and 4-facility consistency (e) and
the triangles themselves are not violated.

Everything under "falsification" is a diagnostic on a stored ADMM iterate. The bounds under
"certified" are the solver's certified `lb`. No search was run with the rows, and nothing was run
at n = 80 ([caveats](#caveats)).

## What the relaxation already has (latest/dnncut.C, read Dec 20)

- One family: the four Boolean triangle types on the membership moments of **one** region S of
  locations (`cut.side = 0`) and **three** facilities i < j < k:
  `W_ij + W_ik - W_jk <= p_i` (three apexes) and `p_i + p_j + p_k - W_ij - W_ik - W_jk <= 1`, with
  `p_i = sum_{a in S} Y[ai,ai]`, `W_ij = sum_{a != b in S} Y[ai,bj]`.
- Regions: the file's sets after dropping empty, full, duplicate and complementary ones. For the
  tai-b recipes (`comb`: `line:1,top:K,linegap:4:0.03`) these are nested "line" prefixes of the
  locations, every union of the top K single-linkage clusters, and a few gap sets (tai80b: 138).
- Separation is exhaustive over all triples, types and regions on the Y-step's output, threshold
  1e-4, the 1,000 most violated new rows every 100 iterations (`cut.cp = 100:1000`); multipliers
  are the Dykstra corrections inside the Y-step; a child inherits the active rows.
- Not there: any row on more than three facilities; any row whose right-hand side comes from a
  combinatorial minimum; any row mixing two regions with its own coefficients (moments between two
  different clusters enter only through union regions). The 5-point (pentagonal) rows and the
  triple-consistency rows of the rounds form were a wash on wil50
  (`experiments/wil50_feasibility/stronger_bounds/README.md`, steps 7 and 8) and were removed on
  Dec 3 with the rounds form. Those were rows of at most five facilities found by enumeration on
  an instance without cluster structure; the rows below have supports up to 14, found by local
  search, on instances whose membership is the open question.

## Roots

The tai50b recipe (`infra/phase1/recipes/tai50b.par`) with each instance's `comb` regions, cutoff
optimum + 1, depth 0 (`run_roots.sh`, `par/`).

| instance | CP steps | certified root | gap to optimum | last 500 steps | triangles still violated > 1e-3 at Y |
|---|---:|---:|---:|---:|---:|
| tai30b | 6,000 | 636,919,334 | 197,779 (0.031%) | +7,381 | 0 (max 1.3e-4) |
| tai35b | 6,000 | 280,789,962 | 2,525,483 (0.891%) | +33,655 (1.3% of gap) | 0 (max 9.6e-4) |
| tai40b | 3,000 | 635,055,622 | 2,195,326 (0.344%) | +422,065 (19% of gap) | 660 (max 8.9e-3) |

tai35b's root is the documented one (`experiments/bound_lab/tai_solves/README.md`). tai40b's was
cut to 3,000 steps for time and is **not** flat (the documented root is 0.18% at 6,470 steps); its
rows below are for orientation only. tai50b was not run.

So on the converged roots the triangle family over the existing regions is exhausted: "not
converged" and "the cap of 1,000 rows per round" do not explain tai35b's 0.89%.

## Falsification at the stored root Y (diagnostics)

`analyze.py`; K = the top single-linkage clusters of the locations (tai30b 10/16/4, tai35b
18/2/15, tai40b 9/7/12/12). "min" is the exact minimum where marked, else the best of a local
search (a violation against a heuristic minimum is a lower estimate of the true violation only if
the heuristic found the minimum).

| family | tai30b (gap 0.03%) | tai35b (gap 0.89%) | tai40b (not converged) |
|---|---|---|---|
| triangles, production regions | max 1.3e-4 | max 9.6e-4 | max 8.9e-3 |
| (a) crossing flow of one cluster, flow units | +31 .. +98,692 | +2,709 .. +11,038 | +638 .. +84,622 |
| (a) the same given one facility's cluster, worst | -179 (noise) | -1,523 | -22,366 |
| (b) coarse QAP, Delta = block minimum | +20,397 | **-1,261,078 (exact min; 50% of gap)** | -2,347,029 |
| (b) Delta = block mean | +13,616 | -875,126 (35%) | -2,665,813 |
| (b) Delta = block mean, diagonal 0 | +15,695 | -1,767,364 (exact min, floored Delta; 70%) | -3,620,812 |
| (b) one pair of clusters, or one row of Delta | positive | positive | positive |
| (d) hypermetric on one cluster, most negative | -0.0007 | **-0.17** (support 9); support 4: -0.07 | -0.19 |
| (d) hypermetric on the production regions | -0.08 (8 of 32 regions below -0.01) | **-0.17** (27 of 42 regions) | (Cov of the iterate not PSD) |
| (e) 3-facility coarse consistency LP, Linf misfit | 4e-5 | max 3.9e-3; 1 of 1,688 above 1e-3 | max 5e-3 |
| (e) 4 facilities | | max 3.7e-3; none of 450 above 1e-2 | max 3.6e-3 |
| distance of the coarse moments to the hull of assignments | 0.003 (inside) | 0.48 (outside) | |

- (a) is the earlier `regional_flow` family: one cluster's crossing flow is not violated anywhere,
  conditionally neither beyond noise on the converged roots.
- (b): the root iterate of tai35b sends less distance-weighted flow between its three clusters
  than any assignment of facilities to clusters can. No single cluster pair shows it; only the
  whole K x K matrix does. The exact minima are from `coarse_bb.cpp` (integer branch and bound,
  1.0M nodes for Delta = min, which is also what the optimum's assignment gives: 214,367,820).
- (e): the pair marginals of every tested triple and quadruple of facilities are consistent with a
  joint law to within the iterate's own noise (the 1-marginal inconsistency is 3e-4). There is no
  Farkas row worth adding. Dead.
- Hull (`hull.py`): after cleaning the moments by the affine identities (moved 0.002), fully
  corrective Frank-Wolfe converges at distance 0.477 with 172 assignments, the optimum's with
  weight 0.074. "Outside" is rigorous here only because (b) with an exact minimum proves it.

## Certified experiments (tai35b, continuing the saved root)

`cont.C`: the root's pool and iterate, the production settings, N more steps. Control = the
production cut phase continued. All numbers are certified lower bounds on the original problem;
the differences in brackets are against the control at the same step count.

| arm | +500 | +1,000 | +1,500 | +3,000 | +4,500 | CPU s (1,500 / 4,500) |
|---|---:|---:|---:|---:|---:|---:|
| control | 280,830,524 | 280,854,362 | 280,874,252 | 280,924,277 | 280,963,277 | 171 / 488 |
| **+ hypermetric rows, support >= 4** | 280,953,166 (+122,642) | 281,335,353 (+480,991) | 281,653,196 (+778,944) | 282,228,188 (+1,303,911) | **282,519,173 (+1,555,897)** | 181 / 574 |
| + hypermetric rows, support 4 to 6 | 280,948,288 (+117,764) | 281,313,660 (+459,297) | 281,617,903 (+743,651) | | | 174 |
| + hypermetric rows, support 4 | 280,864,360 (+33,836) | 281,126,702 (+272,340) | 281,280,080 (+405,828) | | | 164 |
| priced coarse QAP, Delta = min, t = 0.1 | 280,942,902 (+112,378) | 280,984,935 (+130,572) | 281,005,603 (+131,352) | | | 174 |
| the same, t = 0.25 | 280,928,085 (+97,561) | 281,108,247 (+253,884) | 281,162,352 (+288,100) | | | 178 |
| the same, t = 0.5 | 280,306,726 (-523,798) | 280,886,866 (+32,504) | 281,095,550 (+221,298) | 281,339,204 (+414,927) | 281,427,907 (+464,630) | 186 / 562 |
| the same, t = 1 | 266,687,472 | 269,791,016 | 270,648,730 (-10,225,522) | | | 189 |
| priced, Delta = mean with zero diagonal, t = 0.5 | 280,263,804 (-566,721) | 280,938,252 (+83,890) | 281,188,849 (+314,597) | | | 188 |
| hypermetric rows + priced (min, t = 0.5) | 280,399,028 (-431,496) | 281,119,563 (+265,201) | 281,429,540 (+555,288) | | | 172 |

Root: 280,789,962; optimum 283,315,445; root gap 2,525,483. `collect.py` prints the table from
`cont_out/`; the priced arms use the exact h (214,367,820 for Delta = min, 251,155,000 for the
floored mean with zero diagonal).

- **Hypermetric rows (d).** `cont` MODE 1: every 100 steps, on each of the 42 production regions,
  40 greedy +-1 local searches for b minimising `b'Cov b - f(1 - f)` (f the fractional part of
  b.p; -0.25 is the least possible value: a count with no variance and a half-integer mean), the 300
  most negative new rows of support >= 4 appended with multiplier 0. Nothing else
  changes. After 4,500 steps: 4,207 such rows, 1,810 active, 14,614 rows in all against the
  control's 2,829. The remaining gap is 796,272 (0.281%) against the control's 2,352,168 (0.830%).
  The bound is still rising 15-20 thousand per 100 steps at the end, the control 2-3 thousand.
- **Validity.** The rows are valid by one line of algebra (b.z is an integer). As a check of the
  encoding, the binary evaluates every row at 25 random permutation lifts through the projector's
  own moment code with zero multipliers: the largest `<G,y> - h` over all 14,614 rows is 0 (2,952
  of the 4,207 hypermetric rows tight per permutation, as they must be when b.z is k or k + 1).
- **Coarse QAP inequality (b), priced.** `A <- A - t Delta[cluster(i)][cluster(j)]`,
  `shift += t h` keeps a Koopmans-Beckmann QAP whose every value is at most the original's when
  h <= min g, so its certified bound bounds the original. The gain exists, is slow to arrive (the
  priced objective knocks the iterate off the warm start) and is best at small t early: t = 1
  never recovers. At 4,500 steps t = 0.5 gives +464,630 (18% of the root gap).
- **They are the same gap.** At the hypermetric run's final iterate the coarse inequality has
  positive slack for every Delta (min +454,855, mean +878,651, mean with zero diagonal +255,123),
  and pricing on top of the hypermetric rows is worse at 1,500 steps than the rows alone
  (281,429,540 against 281,653,196): nothing is left for it to add and its restart cost is not
  repaid.

The other two roots, 1,500 steps each from the saved root (`cont` MODE 0 against MODE 1):

| instance | root | control +1,500 | + hypermetric rows +1,500 | difference | remaining gap, control / rows | CPU s |
|---|---:|---:|---:|---:|---:|---:|
| tai40b (root not converged) | 635,055,622 | 635,776,324 | 636,319,586 | **+543,262** (25% of the root gap) | 0.231% / 0.146% | 342 / 340 |
| tai30b (no gap) | 636,919,334 | 636,943,143 | 636,938,702 | -4,441 | 0.027% / 0.028% | 71 / 76 |

- tai40b: both arms are still climbing fast (the control +168 thousand in its last 500 steps), so
  this is a comparison along the way, not at a converged root. The arm with the rows is, at 4,500
  steps in all, already above the documented 6,470-step root (636,110,765). Of its 1,182 active
  hypermetric rows 934 have support 4 to 6.
- tai30b: rows are found (the root iterate shows -0.08) and 365 are active, but there is nothing
  to gain: -4,441 on a gap of 174 thousand.

## Where the gap lives (step 4)

- **Not in unseparated triangles**: none above 1e-3 on the converged roots.
- **In membership, at the cluster level**: at tai30b's root every facility sits in one cluster
  (mean max_k z = 0.998) and the gap is 0.03%. At tai35b's all 35 facilities have max_k z < 0.99,
  21 have < 0.9 (mean 0.864; mass on the optimum's cluster 0.847), and the gap is 0.89%.
- **Coarse share**: write the cost as a block-constant part `sum B_ab Delta[c_a][c_b]` plus a
  remainder. Of the root iterate's shortfall to the optimum, the block part carries 39% (Delta =
  mean), 56% (min) or 79% (mean, zero diagonal); the exact coarse inequality is violated by 35-70%
  of the gap. More than half of the gap is "which cluster", the rest is placement inside clusters.
- **What closes it** is integrality of counts, not of single facilities: after the hypermetric
  rows the bound has closed 62% of the gap while membership is as spread as before (mean max_k z
  0.870, 19 facilities below 0.9). The iterate was not too ambiguous; it had impossible
  *counts* (the signed count b.z of a set of 4 to 10 facilities in a region sitting between two
  integers with too little variance), which three-facility rows cannot see.

## tai80b

- Clusters at K = 7: sizes 3, 10, 20, 10, 21, 10, 6. Coarse minima (local search; the
  best-known permutation's assignment in brackets): Delta = min 673,244,346 (673,971,676), mean
  with zero diagonal 797,913,417 (the same), mean 841,332,650. `coarse_bb` proves K = 2
  (74,497,836 = 185,318 x 402, matching `regional_flow`) and does not finish K = 3, 4 or 7 in
  1.5e7 to 3e7 nodes: an exact minimum for family (b) on tai80b needs a real solver. Since the
  hypermetric rows subsume (b) on tai35b and need no minimum, that is not the next step.
- `tai80b.sh` runs the falsification on the finished root (reads `root.json` and `warm/` only; no
  DNN iterations; about 1.5 GB, minutes for `analyze.py`; checked on a synthetic n = 80 iterate, a
  mixture of permutation lifts, where every test passes with slack >= 0):

      experiments/tai80b_ideas/coarsecuts/tai80b.sh /home/user/t80/root /home/user/work/coarsecuts/t80

  The line to read first is `[1d]`: the most negative hypermetric value on the 138 production
  regions at the root iterate (tai35b -0.17 on 27 of 42 regions; but tai30b, with no gap, also
  shows -0.08, so a violation is necessary for a gain, not a forecast of it). That line alone, in
  a few minutes:

      python3 -I experiments/tai80b_ideas/coarsecuts/hyper_regions.py tai80b /home/user/t80/root/warm experiments/triangle_slack/tai80b/tai80b.comb7.txt 60
- The certified test (not run here: no DNN iterations on tai80b from this study) is the same pair
  as tai35b's, on the tai80b root, about the root's own memory:

      make -C <private copy of latest> -f experiments/tai80b_ideas/coarsecuts/cont.mk cont CONT_EXE=/path/cont
      cd latest
      /path/cont ../qaplib/tai80b.dat ROOT/root.state 818415044 ../experiments/triangle_slack/tai80b/tai80b.comb7.txt 1500 0 0     # control
      CONT_HYP_MAX=6 /path/cont ../qaplib/tai80b.dat ROOT/root.state 818415044 ../experiments/triangle_slack/tai80b/tai80b.comb7.txt 1500 1 300   # + hypermetric

  Compare the two `checks` lines at equal steps; each run ends with the validity line (its two
  scratch matrices are 0.66 GB at n = 80). `cont` has run at n = 30, 35 and 40 only.

## In the solver

The whole change is a second separator in `CutProjector::separate` and a general row in the pool.

1. Separation: per region, `Cov = W - p p'` (diagonal `p - p^2`), greedy +-1 moves on b from a few
   dozen random sparse starts among the facilities with 0.02 < p < 0.98, value
   `b'Cov b - f(1 - f)`; keep supports >= 4 below a threshold, rank by value, cap per round
   (`Hyper::search` and `Hyper::append` in `cont.C`, 60 lines). Cost: O(m^2) per move, m = the
   facilities; negligible next to a Y-step.
2. Row: `sum_i ((2k + 1) b_i - b_i^2) p_i - 2 sum_{i<j} b_i b_j W_ij <= k (k + 1)` in the existing
   `CPCut`/`CPTerm` form; projection, multipliers and certificate are unchanged.
3. Pool: `Cut {type, a, b, c, s, mu}` holds a triangle. A hypermetric row needs (s, k, the signed
   support, mu). A child that fixes facility i inside (outside) the region keeps the row with
   k - b_i (k) and i dropped: still a hypermetric row, so inheritance works as for triangles.
   The state token and `remap_pool` need the new row kind.
4. Settings: rows per round and the largest support. Supports of at most 6 give 95% of the gain
   at 1,500 steps on tai35b (+743,651 of +778,944), supports of 4 alone 52% (+405,828): the rows
   can stay sparse (6 linear and 15 pair terms), and supports 4 and 5 could be enumerated among
   the ambiguous facilities instead of searched.
5. Not needed: the coarse QAP pricing, its branch and bound, the consistency LPs.

Open: rows per round and starts per region were not tuned; the bound was still rising at 4,500
steps, so the converged gain is larger than 62%; whether the gain holds at depth (children inherit
rows; not tested); the cost at n = 80 with 138 regions (14,614 rows on tai35b cost 18% CPU).

## Caveats

- Two instances carry the certified result, one of them (tai35b) from a converged root over 4,500
  steps, the other (tai40b) over 1,500 steps from a root that was still climbing. tai30b has no
  gap. tai50b and larger were not run; whether the gain survives n = 80 and 138 regions is the
  open question, and so is its effect on node counts (no search was run with the rows).
- The separator in `cont.C` lets b grow over facilities with p near 0 or 1; they change neither f
  nor the true variance, and at an ADMM iterate (Cov not exactly PSD) they collect negative noise.
  The rows stay valid; the solver's separator should search the ambiguous facilities only and cap
  the support (`CONT_HYP_MAX=6` is the arm "support 4 to 6").
- The falsification numbers are properties of one ADMM iterate, whose own residuals are 2e-4.
- "Converged" is not reached by either arm; every comparison is at equal step counts from the same
  saved root, CPU seconds as printed by the solver (single thread, a noisy shared machine).
- The (b) minima are exact for tai35b K = 3 only (`coarse_bb` agrees with enumeration on 100
  random small cases and proves the same minimum from scratch without an incumbent).

## Files

| file | what |
|---|---|
| `coarse.py` | instance, state token reader, clusters, coarse moments, local search |
| `analyze.py` | the falsification tests at a stored Y: `analyze.py NAME WARM_DIR_OR_Y --K 3 --bound LB --regions FILE` |
| `hull.py` | distance of the coarse moments to the hull of assignments (Frank-Wolfe) |
| `coarse_bb.cpp` | exact coarse QAP minimum (integer branch and bound) |
| `price.py` | writes the PRICE files for `cont` (Delta, exact h) |
| `cont.C`, `cont.mk` | continue a saved root: control, + hypermetric rows (MODE 1), + priced coarse cut; validity check at exit |
| `collect.py` | the table of `cont` outputs |
| `hyper_regions.py` | triangles and hypermetric rows on a region file's moments at a stored Y (the quick test) |
| `run_roots.sh`, `par/`, `run_cont.sh` | how the runs were made |
| `tai80b.sh` | the falsification on the finished tai80b root |

Outputs: `/home/user/work/coarsecuts/` (`roots/nN/` with `analysis.txt` and `hull.txt`,
`cont_out/`, `price/`, a private build of `latest`).
