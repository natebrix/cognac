# The near-optimal landscape of tai80b at the level of cluster membership (Dec 20, 2026)

**Question.** How hard is tai80b at the level of cluster membership, and what does any exact
method have to refute? No DNN solve is involved: this is combinatorial search on the instance
data. **Nothing here is a bound.** Every cost is the cost of a permutation (an upper bound on the
optimum of its membership or of a constrained problem); every count is therefore a **lower bound**
on the true count. No pruning follows from any of it.

**Answer.** Inside the present root gap (2.01%, 16.5M) tai80b has on the order of **10^9**
distinct memberships (estimate 1.2e9 +- 0.15e9, itself a lower bound; 229,815 of them enumerated
within Hamming distance 4, another 4,206 visited in distant basins at Hamming >= 40). tai60b has
about **700** inside its 0.48% gap and tai50b about **500** inside its 1.15%. At one relative gap
the instances are much closer (0.5%: 2.5e3 against 8.4e2), so the six orders of magnitude are
mostly the gap. Nothing beat 818,415,043.

## Definitions

cost(p) = sum A[i,j] B[p[i],p[j]], A the first matrix (distances), p[i] the facility at location
i, 0-based. `QAPSOLN/tai80b.sln` scores 818,415,043 this way (`prep.py`, and `land selftest`).
The **signature** of a permutation is the map facility -> cluster of its location. Cluster sizes
are fixed, so two signatures differ on at least two facilities; "Hamming" is the number of
facilities in another cluster than in the best-known permutation ("the reference").

Clusters (single linkage on A, `prep.py`; `results/*.prep.log`):

| | clusters (locations) | sizes | cut between merge heights | inter-cluster share of the cost |
|---|---|---|---|---:|
| tai80b | {0-2},{3-12},{13-32},{33-42},{43-60,71-73},{61-70},{74-79} | 3,10,20,10,21,10,6 | 91 and 140 | 96.1% |
| tai60b | {0-13},{14-25},{26-42},{43-44},{45-47},{48-51},{52-59} | 14,12,17,2,3,4,8 | 71 and 106 | 96.4% |
| tai50b | {0-14},{15-18},{19-30},{31-33},{34-49} | 15,4,12,3,16 | 63 and 356 | 94.6% |

For tai60b the largest ratio between merge heights gives 4 clusters (one of 36 locations with
diameter 546); 7 is the cut that matches tai80b's granularity. Root gaps: tai80b 801.96M (brief),
tai60b 605,315,696 and tai50b 453,552,676 (`experiments/bound_lab/README.md`).

## Method (`land.cpp`, one C++ file; `run.sh` is the whole study)

1. `enum`: every signature at Hamming 2 (all swaps of two facilities of different clusters), 3
   (three-cycles) and 4 (two disjoint swaps, four-cycles), each followed by a within-cluster 2-swap
   descent, and 100 within-cluster tabu moves when within 1.25%. tai80b: 2,607 + 89,456 + 5,729,706.
2. `tabu`: robust tabu search with a constraint held (facility a in cluster k, 60,000 moves, for
   every (a,k); the 100 heaviest flow pairs with their together/apart status flipped).
3. `ils`: a random walk over signatures (1-3 cross-cluster swaps, within-cluster descent, accepted
   within 1% of the reference, 1,000,000 steps), and iterated local search from random permutations.
   Every signature seen within 2.5% is kept with its best permutation.
4. `compose`: signatures made of k disjoint single swaps, each swap within G on its own, counted by
   importance sampling with Horvitz-Thompson weights (each signature divided by the number of swap
   sets that give it). Checked at k=2 against all pairs: 243 +- 3 against 242, 28,700 +- 230 against
   28,639, 1,010 +- 17 against 990. Misses signatures that need a cycle or an expensive swap.
5. `within`, `linear.py`, `coarse_gqap.py`: the reference membership held fixed.

Heuristic quality, measured: with the membership fixed at the reference, 200 random within-cluster
arrangements followed by descent and 500 tabu moves never return to the reference arrangement on
tai80b (median 1.1M above). The random walk found a Hamming-2 signature at 325,706 that the
enumeration scored 495,747. The forced tabu search beat the Hamming <= 4 enumeration on 365 of 480
decisions and lost on 72. So the per-signature costs are loose and the counts conservative.
Robust tabu search from random permutations is useless here (3.5-7.4% after 300,000 moves); the
ILS reaches the best known from a random start in 1 of 14 runs on tai80b and 2 of 4 on tai60b.

## 1 and 3. Census

Signatures other than the reference's within x of the best known. E: enumerated at Hamming <= 4.
W: visited by the walk and the ILS (each with its permutation). C: composition estimate. The
count to read is the largest of the three.

| within | tai80b E | W | C | tai60b E | W | C | tai50b E | W | C |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.05% | 0 | 7 | | 1 | 4 | | 1 | 0 | |
| 0.1% | 6 | 15 | | 5 | 14 | | 1 | 1 | |
| 0.25% | 90 | 129 | 64 | 48 | 68 | 38 | 3 | 2 | 3 |
| 0.5% | 1,357 | 475 | 2.5e3 | 414 | 357 | 8.4e2 | 10 | 31 | 11 |
| 1% | 19,200 | 4,253 | 3.9e5 | 3,892 | 7,102 | 5.9e4 | 94 | 288 | 86 |
| 2% (C at 2.01%) | 225,877 | 70,476 | **1.2e9** | 41,401 | 55,937 | 1.7e7 | 1,251 | 5,681 | ~1.7e4 |
| own root gap | 229,815 | 71,430 | **1.2e9** | 352 | 301 | **7.0e2** | 133 | **467** | 135 |

Standard errors of C: tai80b 1.2e9 +- 0.15e9, 3.9e5 +- 0.3e5, 2.5e3 +- 0.6e3 (1,484 +- 45 at
tai60b's 0.4767%); tai60b 703 +- 30, 1.7e7 +- 0.2e7; tai50b's 1.7e4 is +- 1.4e4.

By Hamming distance on tai80b (E, within 0.25% / 1% / the gap): Hamming 2: 40 / 439 / 1,082 of
2,607; Hamming 3: 12 / 1,381 / 10,359 of 89,456; Hamming 4: 38 / 17,380 / 218,374 of 5,729,706.
Composition inside the gap peaks at Hamming 10-14 (3.4e8, 4.7e8, 2.9e8 at k = 5, 6, 7) and ends at 20.

The nearest signatures found: tai80b 211,628 (0.026%, Hamming 6), 248,133 (Hamming 10), 257,295
(Hamming 3), 325,706 (Hamming 2); tai60b 65,809 (0.011%, Hamming 2); tai50b 13,423 (0.003%,
Hamming 4). The solved instances have *nearer* competitors than tai80b: near ties are not what
separates them. Permutations: `results/tai80b_nearest_signatures.txt`.

**Distant basins.** ILS from random permutations ends in memberships that share little with the
reference: tai80b 0.63%, 0.72%, 0.96% (two), 1.08%, 1.21%, 1.24%, 1.56% (three runs), 1.61%, 1.80%
above, at Hamming 51-74 of 80; only 168-271 of the 553 pairs that share a cluster in the reference
still do (`results/tai80b_far_basins.txt`: blocks of 5-10 facilities move together to another
cluster). Within the gap the census holds 4,206 signatures at Hamming >= 40, 242 of them within
1%. tai50b has one at 0.33% (Hamming 40), inside its own gap; tai60b's best is 1.56%, outside.

## 2. Per-decision excess

Best cost found with facility a forced into cluster k, minus 818,415,043: the minimum over the
enumeration, the constrained tabu search and the census permutations. The 80 x 7 table is
`results/tai80b_excess_by_facility_cluster.csv` (0 marks the reference cluster); witnesses in
`results/tai80b_forced_perms.txt`, all rescored in Python.

| excess at most | tai80b (480 decisions) | tai60b (360) | tai50b (200) |
|---|---:|---:|---:|
| own root gap | **400 (83%)** | 62 (17%) | 63 (32%) |
| 2.01% (16.5M on tai80b) | 400 | 229 (64%) | 105 (52%) |
| 0.61% (5M) | 145 (30%) | 88 (24%) | 35 (18%) |
| 0.122% (1M) | 37 (8%) | 24 (7%) | 4 (2%) |
| 0.024% (0.2M) | 0 | 4 | 4 |
| facilities with an alternative cluster inside the own gap | 80 of 80 | 40 of 60 | 31 of 50 |

Smallest 211,628, median 8.3M, largest 47.0M on tai80b. A relaxation whose child bounds are no
tighter than the root's could fathom at most 80 of the 480 depth-one membership children (17%);
on tai60b at its gap, 298 of 360.

The 100 heaviest flow pairs (B[a,b]+B[b,a]), status flipped (65 together in the reference forced
apart, 35 apart forced together; `results/tai80b_excess_top_pairs.csv`):

| excess at most | tai80b | tai60b | tai50b |
|---|---:|---:|---:|
| own root gap | **99** | 62 | 60 |
| 2.01% | 99 | 90 | 89 |
| 0.61% (5M) | 85 | 68 | 38 |
| 0.122% (1M) | 27 | 38 | 6 |
| 0.024% (0.2M) | 0 | 5 | 6 |

## 3. Calibration in one paragraph

At one relative gap tai80b has more signatures than tai60b, by a factor that grows with the gap:
1.9 at 0.25%, 2.1 at 0.48% (1,484 against 703), 3 at 0.5%, 7 at 1%, 70 at 2.01%. Its root gap is
4.2 times larger. Together: 1.2e9 against 7.0e2. On tai80b the count falls by about 2.6 for each
1M of bound gained between a gap of 16.5M and 8.2M, and reaches tai60b's 7e2 near a gap of 0.4%
(3.3M).

## 4. With the membership fixed, is the rest a linear assignment problem?

No, but it separates. On tai80b a random within-cluster arrangement of the reference membership
costs 24.3M more on average (2.97%, sd 2.7M; worst found 52.9M), a first-order model explains 77%
of that variance, and the seven LAPs it defines land 6.9M (0.84%) above the reference with 34 of
80 locations right. The inter-cluster part alone (96% of the cost) is linear to R^2 = 0.9974
(residual sd 0.11M, largest 0.40M in 4,000 samples); what is not linear is the 3.9% inside the
clusters (sd 1.5M). So a fixed membership leaves seven independent QAPs with linear terms (sizes
3, 10, 20, 10, 21, 10, 6), coupled at the level of 0.1M: descent on that separable model from the
reference moves 8 locations and costs 12,820. tai60b and tai50b agree (R^2 0.9974, 0.9975; LAPs
0.67% and 1.2% above). Those small QAPs are themselves rugged for local search (see Method).

A related diagnostic (`coarse_gqap.py`, `results/coarse_gqap.txt`): the objective "flow times
mean distance between clusters" (a generalised QAP, 80 facilities into 7 capacitated clusters)
sits 24.3M above the true cost at the reference membership, and its excess over the 2,607 single
swaps correlates 0.996 with the true excess (error sd 1.2M); no swap improves it.

## Files

- `land.cpp` (selftest, enum, tabu, ils, compose, within), `prep.py`, `summary.py`, `linear.py`,
  `coarse_gqap.py`, `far.py`, `run.sh`.
- `results/NAME_summary.txt`: every table above in full; `results/NAME.*.log`: raw logs.
- Bulky outputs (census rows, permutations): `/home/user/work/landscape/`.

CPU on this box: tai80b enum 15 min, tabu 30 min, ils 9 + 7 min, compose 8 min; tai60b 20 min in
all; tai50b 8 min.
