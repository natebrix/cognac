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
"certified" are the solver's certified `lb`. Nothing was run at n = 80 ([caveats](#caveats)).

**In the solver (afternoon).** The rows are now a setting of the solver in a private copy,
`cut.hyper = K:S` ([hyper.patch](hyper.patch), [the section below](#the-rows-in-the-solver-hyperpatch-dec-20-afternoon)):
one row form in the pool for triangles and larger rows, inherited by children. With the setting
off the solver is identical to the digit. With `300:6`, bnbdrv's own roots from scratch at equal
steps: tai35b 280,789,962 -> 282,450,105 (+1,660,143, 65.7% of the root gap, 6,000 steps),
tai40b 635,055,622 -> 636,322,848 (+1,267,226, 57.7%, 3,000 steps). The gain travels down the
tree in the inherited pool: on tai35b the production-recipe tree below the
6,000-step root (children's phases capped at 400 steps) is proved in 985 nodes with the rows,
while without them it is at 872 nodes after depth 5 with 300 nodes open and widening; at equal
depth (1 to 5) 55% fewer nodes and 60% less DNN CPU. With 250-step phases everywhere (tai25b,
tai30b full trees) the rows do nothing (255 against 262 nodes) or cost (959 against 849).
Estimated cost per step at n = 80: under 2%.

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

Open at noon: rows per round and starts per region were not tuned; the bound was still rising at
4,500 steps, so the converged gain is larger than 62%; whether the gain holds at depth; the cost at
n = 80 with 138 regions (14,614 rows of any support on tai35b cost 18% CPU). The next section
answers the last two.

## The rows in the solver: `hyper.patch` (Dec 20, afternoon)

`hyper.patch` is the diff of a private copy against `latest/` (apply with `patch -p1` at the
repository's root; nothing under `latest/` was edited). Four files: `dnncut.C` +245 -51,
`dnncut.h` +20 -2, `bnb.C` +18 -7, `settings.C` +1. One new setting, `cut.hyper = K:S` (unset =
today's solver): at each separation of the phase, also up to K rows on 4 to S members.

### Design

1. **One row form.** `struct Cut { s, k, mem, sgn, mu }` is `(b.z - k)(b.z - k - 1) >= 0` for a
   signed set of members of region s; halved and in moments,
   `sum_i c_i p_i - sum_{i<j} b_i b_j W_ij <= k(k+1)/2` with `c_i = k` (b_i = +1), `-(k+1)`
   (b_i = -1). `b -> -b, k -> -k-1` is the same row, so `sgn[0] = +1`. With P positive and N
   negative members the row is implied by Y >= 0 unless `-|N| < k < |P| - 1`; on three members
   the nontrivial ones are exactly the four triangles (types 0 to 3 = (+,-,-) k=-1, (+,-,+) k=0,
   (+,+,-) k=0, (+,+,+) k=1), and two members leave none. The triangle code paths
   (`add_rcut`, `cp_cut_terms`, `cut_rhs`, `export_pool`, `remap_pool`, the keys) became the
   general ones; the term order (a member's p term, then its pairs, ascending) is the order the old
   `std::map` gave, which is why triangles are bit-identical. Both conditions hold: (i) off =
   identical (test a); (ii) pools written by today's solver load unchanged, because a triangle is
   still written as type 0 to 3 with b = 0. A row of four or more members is the new type 4
   (`DNN_POOL_ROW`): `b` holds k, `mem` the members ascending, x for +, -x-1 for -. Today's
   solver drops a type it does not know (as it drops the retired box cuts), so a state with such
   rows still loads there, without them.
2. **The child rule** (`remap_pool`): a member the child has fixed leaves the row, with
   `k <- k - b_i` if the facility put there is in the parent's region and k unchanged otherwise;
   the row is then made canonical and dropped if trivial or below three members. A four-member
   row with one fixed member becomes a triangle, and is written as one from then on. The child
   needs to know where the fixed member went: `DNNCutParams::other_at` (the other side's
   assignment, set at the three call sites in `bnb.C`: the node's pooled first solve, its phase,
   strong branching's pooled child solves). `geo.C` passes none, so there a row with a fixed
   member is dropped, as every triangle is.
   Every integer k gives a valid row, so a wrong rule could not make a bound invalid; it would
   inherit a useless row. What the rule must satisfy is exactness: the child's row at a child
   permutation equals the parent's row at the extended permutation (`rowcheck`, below).
   Rows that become equal after the remap (two parent regions with the same free part) stay
   separate rows: that is what the solver does today with equal triangles (73 of 2,933 at one
   tai12b depth-two node), and merging them moved that node's bound in the third decimal.
3. **Separation** (`CutProjector::separate_hyper`, called at the end of `separate`, so at the
   `cut.cp` cadence and at the phase's start): `Hyper::search` of `cont.C` on the facilities with
   0.02 < p < 0.98, 40 greedy descents per region from random signed sets of 3 to 6 members, at
   most S members; kept when the halved row is violated by more than 1e-4 (the triangles'
   threshold), ranked by violation, the K best not in the pool appended with nu = 0.
   **Seed:** one `std::mt19937` per (separation, region), seeded `12345 + 7919 n_sep + s`, read
   only through `%` (no distribution object, whose output the standard does not fix); ties in the
   ranking are broken by the row itself. The rows are a function of the moments, so a run
   repeats exactly (tai25b twice: `results/repeat.txt`).
4. **Certificate.** `dense_term`, `cert_term`, the Dykstra pass and the P-step read `CPTerm`
   coefficients and `h` generically, in long double with the constant rounded up; nothing in
   them assumes a triangle. The one triangle-specific number was the assembly error of the
   frozen pool in `dnn_pool_bound` (7 entries per unit of mu); it is now `cut_weight` (for six
   members and k = 2: 15 pairs + 6 linear terms of size <= 3 + the constant 3), equal to 7 for a
   triangle. The right-hand side k(k+1)/2 is a small integer, exact in double.
5. **Reporting.** The DNN trace gains ` kept4 N` (inherited rows of 4+ members, only when N > 0)
   and ` hyper R hyper_active A` when the setting is on. Of the R count rows, A have positive
   multipliers. Earlier traces used `hyper R active A`, repeating the `active` key for the
   full cut pool. The readers accept both formats. The log's `settings 105 hash` line
   counts three more settings (108, with the swap rows' two). As first written the patch also
   changed the hash with the setting unset, so that earlier state files resumed only with
   `--allow-settings-change`; since Dec 21 `cut.hyper` unset (and `cut.swap = 0` with its
   `cut.swap_eff`) is left out of the hashed text, as `dnn.packet_geo` is when off, and a nug18
   depth-two state of the earlier build resumes under the same hash (`../README.md`, "Review").

The swapcuts patch (`../swapcuts/swaprows.patch`) adds its own pool type 9 next to these; both
patches edit `dnncut.C` around `remap_pool`, `export_pool` and the projector, so that file needs
merging by hand. The pool types (4 here, 9 there) do not collide.

### Tests

Scripts in `impl/`, outputs in `impl/results/`. One process at a time, niced, on the shared box.

**a. Off = identical** (`off_identical.sh`): the patched binary with `cut.hyper` unset against the
unpatched one, full solves and a depth-two state file each.

| instance | recipe | nodes | DNN lines | phases | pooled solves | result |
|---|---|---:|---:|---:|---:|---|
| tai12b | allkeys (regions, pool, handover, extrapolation, rule 9) | 53 | 36 | 8 | 24 | same |
| tai15b | allkeys | 74 | 59 | 11 | 44 | same |
| nug15 | allkeys | 52 | 25 | 12 | 19 | same |
| nug16b | allkeys | 53 | 21 | 12 | 18 | same |
| nug17 | `tests/par/sb.par` + pool + phase, prefix regions | 136 | 82 | 17 | 54 | same (5 strong-branching records) |
| nug18 | the same with a 3 x 6 grid on side 1 | 249 | 182 | 23 | 162 | same (11 records) |

"Same": log, node trace, DNN trace (every bound to 4 decimals) and strong-branching trace
identical once CPU seconds and the settings hash are removed; the state files (whose nodes carry
the pool tokens) differ in no line other than times and the settings hash.

**b. Validity.**
- Enumeration (`validity.py`): n = 8, random and clustered instances, brute-force optimum, cut
  phase at every node, pool on, `-u optimum + 1`, `QAP_DNN_POOL_CHECK = 50`. The solver must end
  on the optimum, and every bound in the DNN trace must be at most that node's own brute-force
  optimum. 300 instances with `100:6`: 0 failures; 3,272 DNN nodes (2,101 with an inherited
  pool), 1,509 phases, 20,143 rows of 4+ members separated, 13,891 active at a phase's end,
  23,469 inherited; no bound exceeds its node's optimum (`results/validity.txt`). Two more
  settings (200 instances, `300:6`, longer phases: 34,273 rows separated, 57,449 inherited;
  100 instances, `300:8`: 11,702 and 20,024): 0 failures.
  Negative control: with the right-hand side of rows of 4+ members lowered by 1, 38 of 40
  instances fail.
- Every row, and the child rule (`rowcheck.C`, on the tai35b root continued 400 steps with
  `300:6`; 6,190 rows, 681 of them with 4 to 6 members): at 25 random permutations the largest
  `<G,y> - h` is 0 and it equals `-(b.z - k)(b.z - k - 1)/2` computed from the permutation to
  0 error; the pool survives export, encode, decode and remap unchanged (5,509 as types 0 to 3,
  681 as type 4); for 12 random depth-one children, 67,785 remapped rows (864 of them after
  losing a member) have, at 5 completions each, exactly the parent's value at the extended
  permutation; 183 rows were dropped as trivial and each is trivial by an independent
  recomputation (`results/rowcheck_tai35b.txt`). Negative control: with `k` left unchanged in
  `remap_pool` the check fails.
- Strong branching's pooled child solves with the rows on (nug17, nug18 of test a with
  `cut.hyper = 100:6`, `QAP_DNN_POOL_CHECK = 20`): both end on the optimum, 147 and 247 nodes
  (off: 136 and 249), 263 and 2,902 inherited rows of 4+ members (`results/sb_on.txt`).
- Run to run: tai25b with `300:6` twice gives the same DNN trace (every bound and row count)
  and node trace (`results/repeat.txt`).

**c. Root, bnbdrv itself** (`root.sh`; production recipe, `cut.cp = 100:1000`, with and without
`cut.hyper = 300:6`, from scratch, equal steps; certified bounds; "off" is this morning's root of
the unpatched build, which test a says the patched one reproduces):

| instance | steps | off | `300:6` | gain | gap off | gap on | of the gap | CP CPU s off / on | active rows off / on |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| tai35b | 1,000 | 279,315,083 | 279,896,715 | +581,633 | 4,000,362 | 3,418,730 | 14.5% | | |
| tai35b | 3,000 | 280,452,829 | 281,668,378 | +1,215,550 | 2,862,617 | 1,647,067 | 42.5% | | |
| tai35b | 6,000 | 280,789,962 | **282,450,105** | **+1,660,143** | 2,525,483 | 865,340 | **65.7%** | 645.2 / 690.9 | 2,393 / 3,711 (1,502 of 4,048 rows of 4+) |
| tai40b | 1,000 | 631,278,814 | 633,054,218 | +1,775,404 | 5,972,134 | 4,196,730 | 29.7% | | |
| tai40b | 2,000 | 634,022,227 | 635,599,548 | +1,577,322 | 3,228,721 | 1,651,400 | 48.9% | | |
| tai40b | 3,000 | 635,055,622 | **636,322,848** | **+1,267,226** | 2,195,326 | 928,100 | **57.7%** | 678.3 / 679.5 | 3,041 / 4,382 (1,500 of 3,967) |

The intermediate lines are the running best of the same runs (`QAP_DNN_TRACE_HIST`;
`results/roots.txt`). The rows enter at the phase's first separation, so the two arms differ from
step 20; on tai35b the rows-on arm is behind until step 220 (-19,019 at 100) and ahead from 230,
on tai40b ahead from 120. The rows-on arm passes the rows-off arm's final bound at step 1,640 on
both: 3.7 times fewer steps on tai35b (6,000), 1.8 times on tai40b (3,000).
tai35b at 6,000 steps from scratch with at most 6 members is above what `cont`'s control reached
at 10,500 (280,963,277) and 69,068 below `cont`'s unrestricted arm there (282,519,173). On tai40b
the absolute gain shrinks from step 1,000 on as the rows-off arm catches up, while the share of
the remaining gap keeps growing. Neither root is converged. The separator finds fewer new rows
than K allows: 4,048 rows over 61 separations on tai35b (66 a round), so K = 300 binds only in
the first rounds.

**d. Depth.**

(i) **Depth one on tai35b** (`d1.sh`, `d1_summary.py`, `results/d1_tai35b.txt`). The 35 children
of the two 6,000-step roots of test c, resumed from the roots' state files with `-d 1`: a first
solve with the root's pool frozen (`dnn.giveup = 100`), and on a miss a phase capped at 400 steps
(`cut.giveup = 400:0`; production has 2,400). Three arms: off (root and children without the
rows; the root's state is the unpatched solver's, which the patched one loads), on (`300:6` at
both), inherit (the rows-on root, children with `cut.hyper` unset: they inherit the rows and
separate none).

| arm | fathomed by the first solve | by the phase | open | open gaps: sum (largest) | iterations: first solves + phases | inherited rows (of 4+ members) |
|---|---:|---:|---:|---:|---:|---:|
| off | 31 | 0 | 4 | 5,692,705 (2,611,390) | 1,400 + 1,600 | 76,576 (0) |
| on | 31 | 1 | 3 | 2,004,352 (971,057) | 1,430 + 1,520 | 121,757 (50,011) |
| inherit | 31 | 1 | 3 | 2,017,023 (984,281) | 1,430 + 1,510 | 121,757 (50,011) |

The same four children miss their first solve in every arm (certified bounds; gap to the cutoff
283,315,445.05):

| child | off: first solve | off: after 400 steps (gap) | on: first solve | on: after 400 steps (gap) |
|---|---:|---:|---:|---:|
| 19:8 | 281,207,651 | 282,483,867 (831,578) | 282,414,159 | fathomed at step 320 |
| 19:12 | 280,634,035 | 281,504,969 (1,810,476) | 282,160,073 | 282,726,727 (588,718) |
| 19:26 (holds the optimum) | 280,635,557 | 280,704,055 (2,611,390) | 282,269,531 | 282,344,388 (971,057) |
| 19:33 | 281,444,387 | 282,876,184 (439,261) | 282,459,745 | 282,870,868 (444,577) |

The inherited rows are worth +1,345,470 on average in the first solve of these four (all four
better): the root's gain travels in the pool. The inherit arm ends within 14,000 of the on arm
on every child: in 400 steps, separating more rows in the child adds nothing measurable. One
child (19:33) starts 1.0M higher with the rows and ends 5,316 lower after 400 steps.

(ii) **Full trees.** With the small study's recipe (`tree.sh`, `tree_summary.py`,
`results/trees_small.txt`; `small.zip`'s `NN.par`: every phase 250 steps, so a phase separates at
steps 0, 100 and 200 only), incumbent = optimum + 1, both arms prove the optimum:

| instance | arm | root bound | nodes (log) | branched | DNN solves fathoming / phases | DNN iterations (first + phases) | total CPU s |
|---|---|---:|---:|---:|---|---:|---:|
| tai25b | off | 340,393,199 | 262 | 24 | 231 / 25 | 5,306 + 6,220 | 75.6 |
| tai25b | `300:6` | 341,019,053 | 255 | 24 | 226 / 25 | 5,349 + 6,150 | 82.3 |
| tai30b | off | 625,259,046 | 849 | 110 | 630 / 154 | 23,685 + 31,570 | 533.1 |
| tai30b | `300:6` | 625,527,131 | 959 | 141 | 647 / 181 | 25,937 + 38,674 | 533.1 |

No gain on these two, and on tai30b 13% more nodes at equal CPU. tai30b had no root gain in the
`cont` study either. Where the trees part: the depth-two node 22:6,7:13 starts 1,017,101 higher
with the inherited rows (first solve 636,794,993 against 635,777,892) and then climbs more slowly
in its phase, 636,954,401 at the 250-step limit against 637,122,164 and fathomed at step 192
without them; its subtree is the difference. Short phases are where the rows cost: more rows to
bring to their multipliers in the same few steps.

On tai35b the small recipe was not run (see below); instead the production-recipe
tree under the depth-one arms above, level by level (`level.sh`, `levels_summary.py`,
`levels_compare.py`, `results/levels_tai35b.txt`): bnbdrv `-r` the previous level's state, `-d`
one deeper, children capped at 400 steps as in (i).

| depth | off: nodes | branched | DNN iterations | DNN CPU s | `300:6`: nodes | branched | DNN iterations | DNN CPU s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 35 | 4 | 3,000 | 240 | 35 | 3 | 2,950 | 264 |
| 2 | 136 | 5 | 5,283 | 451 | 102 | 2 | 4,307 | 333 |
| 3 | 165 | 8 | 15,873 | 1,065 | 66 | 4 | 5,442 | 311 |
| 4 | 256 | 9 | 12,586 | 575 | 128 | 2 | 4,993 | 222 |
| 5 | 279 | 10 | 18,032 | 730 | 62 | 2 | 2,945 | 104 |
| **1 to 5** | **871** | **36** | **54,774** | **3,062** | **393** | **13** | **20,637** | **1,234** |
| open at depth 6 | 300 | | | | 60 | | | |
| 6 to 32 | stopped | | | | 591 | 38 | 41,734 | 499 |
| whole tree below the root | not finished | | | | **984** | 51 | 62,371 | 1,733 |

The rows-on arm proved the optimum (283,315,445; no open node in the last state): 985 nodes with
the root, 2,492 s of solver time, 709 of them the root. The rows-off arm was stopped after depth
5, at 3,772 s (661 the root), with 300 nodes open at depth 6 and its branched nodes per level
still rising (4, 5, 8, 9, 10; the rows-on arm holds 2 a level from depth 4 to 17, the spine
around the optimum, then 1). At equal depth, 1 to 5: 55% fewer nodes, 62% fewer DNN iterations,
60% less DNN CPU. Both arms make the same branching choices where they overlap: to depth 5 the
rows-on arm's nodes are a subset of the rows-off arm's at every depth, and on those shared nodes
it fathoms more (depth 5: 60 of 62 against 57) because the inherited rows lift the first solve by
about a million, level after level. Three shared depth-five nodes, certified bounds (cutoff
283,315,445.05):

| node | off: first solve | off: + 400 steps (gap) | `300:6`: first solve | `300:6`: end (gap) |
|---|---:|---:|---:|---:|
| 18:12 19:26 20:34 23:5 26:6 | 282,413,617 | 282,897,226 (418,219) | 283,318,703 | fathomed in the first solve |
| 18:12 19:26 23:5 26:6 27:34 | 282,376,221 | 282,792,118 (523,327) | 283,231,464 | 283,254,868 (60,577) |
| 18:12 19:26 23:6 26:5 27:34 | 282,356,710 | 282,792,960 (522,485) | 283,217,470 | 283,239,345 (76,100) |

So the gain does not decay with depth on tai35b; it compounds, because each level's pool carries
the rows on. Caveats: one instance; the children's phases are capped at 400 steps in both arms
(production: 2,400), which is harder on the arm that needs its phases; the rows-off tree's total
is not known, only that it is beyond 871 nodes with 300 open.

**e. Cost.**

Seconds per CP step, single thread on the shared box (two or three other jobs running, so a few
percent is noise):

| root | steps | off | `300:6` | |
|---|---:|---:|---:|---|
| tai35b (42 regions) | 6,000 | 0.1075 | 0.1151 | +7.1% (4,048 rows of 4+ at the end, 1,502 active) |
| tai40b (48 regions) | 3,000 | 0.2261 | 0.2265 | +0.2% (3,967 rows, 1,500 active) |

(`cont`, same sources, supports <= 6: tai35b 174 against 171 s per 1,500 steps; tai40b 340
against 342.) What the rows add, by operation count:

- separation, per call: 40 descents x about 8 moves x (|ambiguous| x members + 2 |ambiguous|)
  flops per region; at n = 80 with 138 regions about 3e7 flops per 100 steps, the same order as
  the triangle enumeration there (138 x C(80,3) x 4 = 4.5e7 evaluations). Nothing.
- the half-space pass, per step: a row with a nonzero step updates its terms in every region that
  overlaps its own. A row of 4, 5, 6 members has 10, 15, 21 terms against a triangle's 4 (the
  tai35b mix after 400 steps, 308 : 217 : 156, averages 13.6 = 3.4 triangles). The overlap count is
  39.5 of 42 regions on tai35b and 129 of 138 in `tai80b.comb7.txt`: 3.3 times more work per row.
- the P-step and the certificate's dense term read per-region sums of the multipliers, not rows:
  unchanged. The frozen pool of a child's first solve is assembled once per solve (a 6-member row
  writes 15 pairs x |region|^2 entries; 1,500 such rows at n = 80 are about 1e8 additions).

So at n = 80 the measured tai35b overhead (7.6 ms per step, an upper estimate given the noise)
becomes about 25 ms per step for the same number of active rows, and 80 ms if their number grows
with the regions, against 4.5 CPU s per step (`experiments/triangle_slack/tai80b/README.md`:
10,461 s for 2,320 steps, 138 regions): under 2%. Memory: none (rows are a few dozen bytes each;
the per-region moment arrays are unchanged).

### Unfinished, and what I would change

Unfinished:

- One setting everywhere (`300:6`, 40 starts, the triangles' threshold). K, S, the starts and a
  cadence of its own were not tuned, and S above 6 was not run in the solver (`cont` put 95% of
  the 1,500-step gain at S <= 6).
- tai35b with the small study's recipe: not run (started, then stopped in favour of the
  production-recipe tree above). After 250 steps a root has barely met the rows (the two arms
  cross at step 230 on tai35b), so I expect it to repeat tai25b and tai30b; that is an
  expectation, not a measurement. The rows-off production tree was stopped after depth 5 (52
  minutes of solver time below the root, 300 nodes open); its total is not known.
- Depth was measured on one instance with a real gap (tai35b). tai40b has a root only; nothing
  at n = 80.
- tai50b (added by the lead after the patch was applied to `latest/`; `par/root50.par`, 61
  regions, `impl/results/roots.txt`): a root only, 3,000 steps +819,013 (20.3% of the gap), 6,000
  steps +1,061,995 (31.5%), 6,854 rows separated and 2,944 active. Weaker than tai35b and tai40b
  at equal steps; see the parent README for what that says about n = 80.
- `geo.C`'s group calls pass no `other_at`: there a row with a fixed member is dropped.
- `cut.hyper` is read where `cut.cp` is, so a `[dnn]` section can set it per block (rows at the
  root and depth one only, say); not tried.
- Outside `latest/`, so not in the patch: `python3 tests/settings_doc.py --update` (RUNNING.md's
  settings table has a test), a line in README.md, and the repository's test suite on the patched
  build (only the checks above were run). The coordinator's Python never parses a pool token.
- Merge with the swapcuts patch: both edit `remap_pool`, `export_pool` and `separate`; pool
  types 4 (here) and 9 (there) do not collide.

What I would change:

- Short phases. A short phase with the rows can end lower than without them (tai30b's 250-step
  node above; tai35b's child 19:33 after 400): the rows help where a phase is long or the pool
  is inherited. Before a
  production run I would gate separation by the phase's length or the block (root and the first
  levels), and keep inheritance everywhere. The inherit arm says that costs nothing at depth one.
- One ranked list. Triangles and larger rows are separated by two routines with two budgets
  (1,000 and K). One list ranked by violation over the row's norm, with one budget and S as the
  only new number, is the cleaner design; with S = 3 it is today's separator. It changes which
  triangles enter when S > 3, so it is a second step, after this one has proved itself.
- Equal rows after a remap should be one row with the summed multiplier (a few lines in
  `remap_pool`); it changes digits of today's solver, so it belongs in its own commit.
- The token: at the next state-file version every row could be written as type 4 and types 0 to 3
  only read. `tri_type` and the triangle branch of `export_pool` exist for compatibility alone.
- Separation by search needs a seed. Enumerating the 4-member rows on the ambiguous facilities
  (and extending the violated ones greedily) would need none; at n = 80 that is at most
  C(80,4) x 8 sign patterns = 1.3e7 evaluations per region, 1.7e9 over 138 regions: a few seconds
  once per 100 steps of 4.5 s each.



## Caveats

- Two instances carry the certified result, one of them (tai35b) from a converged root over 4,500
  steps, the other (tai40b) over 1,500 steps from a root that was still climbing. tai30b has no
  gap. tai50b and larger were not run; whether the gain survives n = 80 and 138 regions is the
  open question. Its effect on node counts was measured on tai25b, tai30b and tai35b only
  (the section above).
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
| `hyper.patch` | the solver change: `patch -p1` at the repository's root |
| `impl/off_identical.sh` | test a: patched against unpatched, setting off |
| `impl/validity.py`, `impl/rowcheck.C`, `impl/rowcheck.mk` | test b: enumeration at n = 8; every row at permutation lifts, the token, the child rule |
| `impl/root.sh` | test c: bnbdrv roots with the production recipe |
| `impl/d1.sh`, `impl/d1_summary.py` | test d(i): depth-one children of saved roots |
| `impl/tree.sh`, `impl/tree_summary.py` | test d(ii): full trees with the small study's recipe |
| `impl/level.sh`, `impl/levels_summary.py`, `impl/levels_compare.py` | test d(ii): a tree kept level by level |
| `impl/results/` | the outputs quoted above |

Outputs: `/home/user/work/coarsecuts/` (`roots/nN/` with `analysis.txt` and `hull.txt`,
`cont_out/`, `price/`, a private build of `latest`) `impl/latest` is the patched copy and its build,
`impl/roots`, `impl/d1`, `impl/small` the runs of the solver section).
