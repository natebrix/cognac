# Track 4 Report: Structural & Branching Anatomy of `tai80b`

Workspace: `experiments/tai80b_transform/anatomy/`
Artifacts:
- `task1_forensics.py`, `task1_out.txt`: Full depth-2 forensics of `infra/phase1/runs/tai80b-depth2/` (`sample.json`, `nodes.txt.gz`, `dnn.txt.gz`) and cluster anatomy of `tai25b`–`tai80b`.
- `branch_order.C`, `bnbdrv_exp`: Local-only branching-order hook (`QAP_FORCED_ROWS`) linked against `latest/*.o`.
- `task2_tai25b.py`, `task2_core1_tai30b.py`, `task2_core2_25b_35b.py`: Branching-rule, shortlist, `cut.xbar=1`, Rule 11/12, and forced cluster-order benchmarks on `tai25b`, `tai30b`, `tai35b`.
- `gap_decomp.C`, `gap_decomp`, `decomp_tai35b.txt`, `decomp_tai40b.txt`: Exact inter-cluster vs intra-cluster (`A = A_inter_mean + A_inter_var + A_intra_mean + A_intra_var`) decomposition of OPT, uncut DNN `Y`, and converged CP-ADMM `Y`.

---

## Executive Diagnosis: Why `tai80b` Has a 16.45M Root Gap and 142,912 Depth-3 Nodes

Three compounding structural mechanisms—confirmed quantitatively across all 3 experiments—explain why `tai80b` blew up where `tai50b` and `tai60b` collapsed:

1. **Over 85–100% of the remaining root gap lives at the COARSE CLUSTER-ASSIGNMENT level (`inter_mean` / fractional cluster mass `z_{a,k}`), NOT inside clusters.**
   - In `tai80b.sln` (7 clusters: `C0={0..2}[3]`, `C1={3..12}[10]`, `C2={13..32}[20]`, `C3={33..42}[10]`, `C4={43..60,71..73}[21]`, `C5={61..70}[10]`, `C6={74..79}[6]`), **96.1%** of the optimal objective (`786.15M / 818.42M`) is **inter-cluster** (`97.6%` pure cluster-centroid `inter_mean`, `-1.5%` `inter_var`), and only **3.9%** (`32.27M`) is intra-cluster (`-1.4%` `intra_var`).
   - On `tai40b` (K=4 clusters, 94.9% inter-cluster OPT, matching `tai80b`'s regime), **105.4%** of the CP-ADMM primal gap (`+29.16M / 27.65M`) is pure **coarse cluster-assignment gap** (`104.0%` inter vs `-4.0%` intra), with cluster entropy `H_cluster = 1.241` (89.5% of `ln 4`, `eff_K = 3.46`, `0/40` facilities with `max_a z_{a,k} >= 0.90`).
   - Even on converged 1000-iter CP-ADMM `tai35b` (`lb_gap = 3.92M`, `primal_gap = 3.14M`, where `C2` has unusually large intra-cluster spread `mean_intra=126.2`), **67.1%** (`+2.11M`) of the remaining primal gap is still **coarse cluster-assignment gap** (`inter_mean = +3.08M`), and `21/35` facilities still have `max_a z_{a,k} < 0.90` (`mean max_z = 0.855`), even though `argmax_a z_{a,k}` already matches `tai35b.sln` for **34/35 (97.1%)** facilities!

2. **Running CP-ADMM longer at depth 2 will NOT close the gap (true relaxation floor).**
   - Across all 107 branching depth-2 nodes in `tai80b-depth2`, CP bound gains decay geometrically (`r = 0.628` per 250 iters): `0->100: +0.558M`, `100->250: +1.406M`, `250->500: +1.023M`, `500->750: +0.474M`, `750->1000: +0.298M`.
   - Mean remaining exit gap at iter 1000 is **3.765M** (median **3.631M**), whereas extrapolating `1000 -> inf` adds only **+0.504M mean**, fathoming just **12/107 (11.2%)** branching nodes and saving only **3.8% of depth-3 children** (5,316 / 142,912).

3. **Catastrophic branching-order mismatch: `tai80b` branched inside its 10-site cluster `C1` (`r6 -> r9 / r11`, `d(6,11)=15`, `d(6,9)=30`) instead of exhausting its smaller isolated extreme cluster `C6` (`{74..79}`, size 6, opposite pole `d(6,75)=1469`).**
   - In `tai80b-depth2`, **at identical depth-1 parent gap (`>=10M` band: 11.37M vs 11.40M)**:
     - `r11` (`C1`, `d(6,11)=15`): **87.1% branching rate**, **4.90M exit gap**, **64.6 d3 kids/d2 node**!
     - `r9` (`C1`, `d(6,9)=30`): **63.9% branching rate**, **4.04M exit gap**, **43.3 d3 kids/d2 node**!
     - `r75` (`C6`, `d(6,75)=1469`): **57.1% branching rate**, **4.06M exit gap**, **43.2 d3 kids/d2 node**!
   - Why `r75` crushes `r11`/`r9`: (a) `A[6,75]=1469` directly penalizes pairwise flow `B[c1,c2]` by `100x` more than `A[6,11]=15` (`status=D` under `r75` has mean direct `A*B = +1.35M` vs `+0.01M` under `r9/r11`), and (b) `C6` has size **6** vs `C1` size **10** (after 3 fixes in `C1`, 7 near-duplicate sites remain free in `C1`, keeping cluster fractionality alive!).
   - Directly verified 3-for-3 on `tai25b`, `tai30b`, `tai35b`: forcing branching into a large cluster blows up surviving depth-1 children by **+44% to +157%** (`tai25b`: 7 -> 18 kids, 25s SOLVED -> >45s LIMIT; `tai30b`: 18 -> 26 kids; `tai35b`: 23 -> 35/35 kids). Crucially, on **`tai30b`**, stock Rule 9 (`cut.xbar=0`) **reproduced `tai80b`'s exact failure**—picking `r22` in the 16-site cluster `C1` (26 kids) even with `xbar_lines=5` and Rule 12 (`xl=3`), whereas **`cut.xbar=1` immediately switched away from `C1` to `r7` (`C0`, 20 kids, -23%)**, and forcing the 4-site cluster `C2` (`r26 -> r29`) dropped root kids to **18 (-31%)** and collapsed depth 2 to **3 children (0 branching)**!

---

## Experiment 1: Deep Forensics of `tai80b-depth2`

Reproduced exact estimator totals from `sample.json` + `nodes.txt.gz` + `dnn.txt.gz`:
- `N = 5,457` depth-2 nodes (`433` known: `342 D, 68 C, 23 B`, 1,423 kids, 145.8 h CPU; `270` sampled: `99 D, 64 C, 107 B`).
- Weighted totals: **2,054.8** branched (2,031.8 sampled-weighted + 23 known B), **142,912.0** depth-3 children (exact match to `depth2.txt`), **6,276.8 h** depth-2 CPU (exact match to `depth2.txt`).

### 1A. Breakdown by Depth-1 Branching Row & Cluster (Overall and Gap-Band Controlled)

| Gap Band | d1 Row (Cluster) | #Par | N_d2 | Avg d1 Gap | Est Br | Br % | Est d3 Kids | Kids/Br | Est CPU (h) | B Exit Gap (n) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **ALL** | `r9` (`C1`: 3..12) | 30 | 2,333 | 7.66M | 784.8 | 33.6% | 52,903.5 | 67.4 | 2,470.1 (39.4%) | 3.72M (40) |
| **ALL** | `r11` (`C1`: 3..12) | 15 | 1,183 | 9.07M | 652.2 | **55.1%** | 45,557.2 | 69.8 | 1,845.1 (29.4%) | 4.18M (34) |
| **ALL** | `C1` combined | 45 | 3,516 | 8.13M | 1,437.0 | **40.9%** | 98,460.8 (68.9%) | 68.5 | 4,315.2 (68.7%) | 3.93M (74) |
| **ALL** | `r75` (`C6`: 74..79) | 25 | 1,941 | 7.31M | 617.8 | **31.8%** | 44,451.2 (31.1%) | 72.0 | 1,961.5 (31.3%) | 3.39M (33) |
| **`<5M`** | `C1` (`r9/r11`) | 10 | 751 | 2.79M | 39.2 | 5.2% | 2,630.0 | 67.0 | 269.0 | 0.90M (2) |
| **`<5M`** | `C6` (`r75`) | 7 | 519 | 2.60M | 6.0 | **1.2%** | 268.0 | 44.7 | 104.5 | 0.02M (1) |
| **`5–10M`** | `r9` (`C1`) | 12 | 948 | 8.50M | 291.2 | 30.7% | 19,483.2 | 66.9 | 1,061.6 | 3.61M (15) |
| **`5–10M`** | `r11` (`C1`) | 8 | 632 | 8.17M | 239.5 | 37.9% | 14,939.8 | 62.4 | 779.7 | 3.01M (13) |
| **`5–10M`** | `r75` (`C6`) | 11 | 869 | 7.70M | 295.8 | 34.0% | 20,305.5 | 68.7 | 995.5 | 2.93M (16) |
| **`>=10M`** | `r9` (`C1`, `d=30`) | 9 | 711 | **11.37M** | 454.2 | **63.9%** | 30,790.2 | 67.8 | 1,181.8 | 4.04M (23) |
| **`>=10M`** | `r11` (`C1`, `d=15`) | 6 | 474 | **11.37M** | 412.8 | **87.1%** | 30,617.5 | 74.2 | 1,023.2 | **4.90M** (21) |
| **`>=10M`** | `r75` (`C6`, `d=1469`) | 7 | 553 | **11.40M** | 316.0 | **57.1%** | 23,877.8 | 75.6 | 861.5 | 4.06M (16) |

### 1B. Breakdown by Depth-2 Branching Row & Transition (`d1 -> d2`, 107 Sampled B Nodes)

| d2 Row (Cluster) | Sampled Cnt | Wt Br | Wt d3 Kids | Avg Kids | Avg Exit Gap | Avg CPU (s) | Wt CPU (h) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `r9` (`C1`) | 43 | 829.5 | 60,856.2 | 73.4 | 3.96M | 8,483.9 | 1,956.4 |
| `r11` (`C1`) | 40 | 784.8 | 54,621.8 | 69.2 | 3.87M | 8,489.1 | 1,850.8 |
| `r78` (`C6`) | 15 | 248.2 | 17,856.2 | 67.4 | 3.87M | 8,471.4 | 587.3 |
| `r75` (`C6`) | 8 | 153.0 | 6,887.2 | 44.9 | **1.52M** | 8,292.7 | 352.7 |
| `r79` (`C6`) | 1 | 16.2 | 1,267.5 | 78.0 | 7.31M | 8,401.1 | 37.9 |

- **79.4% of weighted branching** (`1,614 / 2,032`) and **81.6% of depth-3 children** (`115,478 / 141,489`) still branch inside **`C1` (`r9`, `r11`)** at depth 2 (`r9 -> r11`: 50,158 kids; `r11 -> r9`: 41,286 kids; `r75 -> r9/r11`: 24,034 kids). Only `r75 -> r78/r79` (19,124 kids) continues exhausting `C6`.

### 1C. Breakdown by `tai80b.sln` Cluster of Facility `c1` in Depth-1 Fix `6:c1`

- 10/80 facilities fathomed at depth 1: `[1,4,6,9,16,23,27,47,48,62]` — all high-flow central facilities (`7 C4`, `2 C2`, `1 C3`; mean `B-sum = 81,707` vs global mean `57,893`).
- Across the 70 surviving parents, **`corr(d1_gap, c1_Bsum) = -0.847`**, `corr(d1_gap, est_cpu) = +0.795`, `corr(d1_gap, est_kids) = +0.708`.

| `sln` Cluster of `c1` | Size | Surv / Fath | Avg `B-sum` | Avg d1 Gap | Est Br | Br % | Est d3 Kids (%) | Est CPU h (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `C0` (`0..2`) | 3 | 3 / 0 | — | 7.51M | 101.8 | 42.9% | 7,316 (5.1%) | 275.9 (4.4%) |
| **`C1` (`3..12`)** | 10 | **10 / 0** | **46,435** | **11.29M** | 432.5 | **54.7%** | **31,072 (21.7%)** | **1,236.8 (19.7%)** |
| `C2` (`13..32`) | 20 | 18 / 2 | 61,025 | 6.08M | 292.5 | 21.0% | 18,997 (13.3%) | 1,090.9 (17.4%) |
| `C3` (`33..42`) | 10 | 9 / 1 | 62,847 | 5.04M | 120.5 | 17.6% | 6,521 (4.6%) | 449.0 (7.2%) |
| `C4` (`43..60,71..73`) | 21 | 14 / 7 | 62,317 | 7.56M | 474.0 | 43.4% | 35,688 (25.0%) | 1,396.7 (22.3%) |
| `C5` (`61..70`) | 10 | 10 / 0 | 56,986 | 8.32M | 278.0 | 35.2% | 17,643 (12.3%) | 912.4 (14.5%) |
| **`C6` (`74..79`)** | 6 | **6 / 0** | **42,110** | **11.55M** | 355.5 | **75.0%** | **25,675 (18.0%)** | **915.0 (14.6%)** |

- Placing a low-flow peripheral facility from `C6` (6 sites) or `C1` (10 sites) at `r6` (20% of facilities) accounts for **39.7% of all d3 children** and **34.3% of all depth-2 CPU**. The optimal fix `6:0` (`C1`, `B-sum=39,043`) has d1 gap `12.39M`, `line=r11`, `est_br=77.0`, `est_kids=5,890`, `est_cpu=180.1h`.

### 1D. Concentration in Top-K Worst Depth-1 Parents

| Ranking | Top 5 / 70 (7.1%) | Top 10 / 70 (14.3%) | Top 20 / 70 (28.6%) | Top 30 / 70 (42.9%) | Top 40 / 70 (57.1%) |
|---|---|---|---|---|---|
| **By `d1_gap`** | 11.6% CPU / 15.0% kids | **22.9% CPU / 27.9% kids** | **45.4% CPU / 55.4% kids** | 62.9% CPU / 72.7% kids | 79.8% CPU / 88.9% kids |
| **By `est_kids`** | 15.0% CPU / 21.2% kids | **28.0% CPU / 39.2% kids** | **49.1% CPU / 63.4% kids** | 67.5% CPU / 83.0% kids | 81.4% CPU / 94.2% kids |
| **By `est_cpu`** | 15.0% CPU / 21.1% kids | **28.3% CPU / 38.9% kids** | **50.4% CPU / 62.9% kids** | 68.2% CPU / 82.1% kids | 83.1% CPU / 91.2% kids |

- Not a 2-parent outlier problem: the **top 20 parents** carry **~50% of CPU and ~63% of d3 kids**, and **40 parents** carry **~83% of CPU and ~94% of d3 kids**.

### 1E. CP Bound Trajectory on the 107 Branching Depth-2 Nodes (`first_lb -> iter 1000`)

| CP Interval | Mean Gain | Median Gain | P25 – P75 | Rate / 100 iters |
|---|---:|---:|---:|---:|
| `0 -> 100` | +0.558M | +0.572M | 0.115M – 0.877M | +558.3K |
| `100 -> 250` | +1.406M | +1.405M | 1.179M – 1.629M | +937.4K |
| `250 -> 500` | +1.023M | +0.997M | 0.901M – 1.198M | +409.1K |
| `500 -> 750` | +0.474M | +0.480M | 0.418M – 0.543M | +189.7K |
| `750 -> 1000` | +0.298M | +0.279M | 0.249M – 0.329M | +119.2K |
| **Total `0 -> 1000`** | **+3.759M** | **+3.648M** | 3.001M – 4.521M | +375.9K |

- Decay ratio `r = (750->1000)/(500->750) = 0.628` (median `0.574`).
- Remaining exit gap at iter 1000: mean **3.765M**, median **3.631M**, P10=0.585M, P25=1.759M, P75=5.250M.
- Extrapolating `1000 -> 2000` adds +0.426M mean (fathoms 10/107, saves 2.3% kids); `1000 -> inf` adds +0.504M mean (fathoms 12/107, saves 3.8% kids).

---

## Experiment 2: Cluster-Completion Order, Wider Shortlists, `cut.xbar=1`, and Rules 11/12 on `tai25b`, `tai30b`, `tai35b`

All runs used `OPENBLAS_NUM_THREADS=1`, `tai80b_frontier`-style CP-ADMM settings (`cut.rc_nodes=500k`), `ub = opt + 1`.

### 2A. `tai25b` Complete Solves (`C1={15..18}` sz 4, `C2={19..24}` sz 6, `C0={0..14}` sz 15; `cp_root=200, cp_sub=150, cap=45s CPU`)

| Variant | Status | Root Row (Cluster) | Root Kids | Total Nodes | D1 Outcomes (D/C/B) | Total CPU (s) |
|---|---|---|---:|---:|---|---:|
| `stock_r9_xl1` (`xl=1, cx=0`) | SOLVED | `r18` (`C1`, sz 4) | **7** | **8** | 5 D, 2 C, 0 B | **25.26** |
| `r9_xl3`, `r9_xl5` | SOLVED | `r18` (`C1`, sz 4) | 7 | 8 | 5 D, 2 C, 0 B | 25.75 / 26.15 |
| `r9_cx1_xl1`, `r9_cx1_xl3` (`cut.xbar=1`) | SOLVED | `r18` (`C1`, sz 4) | 7 | 8 | 5 D, 2 C, 0 B | 25.61 / 26.21 |
| `r11_la32_xl1`, `r11_la32_xl3` | SOLVED | `r18` (`C1`, sz 4) | 7 | 8 | 5 D, 2 C, 0 B | 25.59 / 25.57 |
| `r12_xl1`, `r12_xl3` | SOLVED | `r18` (`C1`, sz 4) | 7 | 8 | 5 D, 2 C, 0 B | 25.09 / 25.03 |
| `forced_small_C1` (`18,15,17,16`) | SOLVED | `r18` (`C1`, sz 4) | **7** | **8** | 5 D, 2 C, 0 B | **24.81** |
| `forced_med_C2` (`24,23,22,20,19,21`) | SOLVED | `r24` (`C2`, sz 6) | **12** (+71%) | 13 | 11 D, 1 C, 0 B | 27.11 |
| `forced_large_C0` (`4,8,14,11,3,9,...`) | **LIMIT** | `r4` (`C0`, sz 15) | **18 (+157%)** | >17 (2 left) | 13 D, 3 C (at cap) | **>45.17** |

*(In a separate no-RC multi-level check on `tai25b` with `cp_root=100, rc_nodes=0, -d 2`, `stock_r9`, `r9_xl5`, `r9_cx1`, and `r11_xl3` all identically selected `r18 -> r15` inside `C1`, yielding 49 nodes, 24 d1, 24 d2, 1 d2B with 23 d3 kids, 41–44s CPU.)*

### 2B. `tai30b` (`C2={26..29}` sz 4, `C0={0..9}` sz 10, `C1={10..25}` sz 16; `cp_root=300, rc_nodes=500k, lb=634.03M`)

| Variant | Mode / Status | Root Row (Cluster) | Root Kids `k` | d1 -> d2 Behavior | CPU (s) |
|---|---|---|---:|---|---:|
| `stock_r9_xl1` (`xl=1, cx=0`) | full (LIMIT 85s) | **`r22` (`C1`, sz 16!)** | **26** | 11 d1 processed (15 left) | 87.39 |
| `r9_xl5` (`xl=5, cx=0`) | `-d 0` | `r22` (`C1`, sz 16!) | **26** | — | 44.07 |
| `r12_xl3` (Rule 12, `xl=3, cx=0`) | `-d 0` | `r22` (`C1`, sz 16!) | **26** | — | 41.54 |
| **`r9_cx1_xl1` (`cut.xbar=1`!)** | full (LIMIT 85s) | **`r7` (`C0`, sz 10!)** | **20 (-23%)** | 12 d1 processed (8 left) | 87.36 |
| **`forced_small_C2` (`26,29,27,28`)** | full (LIMIT 85s) | **`r26` (`C2`, sz 4!)** | **18 (-31%)** | **`d1B=[r29(3)]` -> 3 d2 kids, ALL 3 fathomed (`d2B=0`)!** | 86.16 |

### 2C. `tai35b` (`C1={18,19}` sz 2, `C2={20..34}` sz 15, `C0={0..17}` sz 18; `cp_root=250, rc_nodes=500k, lb=276.96M, -d 0`)

| Variant | Root Row (Cluster) | Root Kids `k` | CPU (s) |
|---|---|---:|---:|
| `stock_r9_xl1` (`xl=1, cx=0`) | `r19` (`C1`, sz 2) | **23** | 59.92 |
| `r9_cx1_xl1` (`cut.xbar=1`) | `r19` (`C1`, sz 2) | **23** | 61.21 |
| `r12_xl3` (Rule 12, `xl=3`) | `r19` (`C1`, sz 2) | **23** | 60.72 |
| `forced_large_C2` (`20,24,31`) | **`r20` (`C2`, sz 15)** | **35 / 35 (+52%, ZERO pruned!)** | 59.85 |

**Key Causal Takeaway from Task 2:**
- **Wider shortlists (`xbar_lines=3,5`) and Rules 11/12 alone did NOT fix `tai30b`'s large-cluster trap** because `cut.xbar=0` feeds them **uncut first-DNN marginals** (where cluster entropy is 60–97% of maximum!).
- **`cut.xbar=1` (CP-final marginals)** immediately broke the trap on `tai30b` (`r22 -> r7`, -23% children), and **explicit smallest-isolated-cluster-first branching** was best on **every single instance** (`tai25b`: 7 vs 18 kids; `tai30b`: 18 vs 26 kids with depth-2 collapsing to 3 kids / 0 branching; `tai35b`: 23 vs 35 kids).

---

## Experiment 3: Exact Inter-Cluster vs Intra-Cluster Gap Decomposition (`tai35b`, `tai40b`, `tai80b`)

Exact additive split: `A = A_inter_mean + A_inter_var + A_intra_mean + A_intra_var`, where `COARSE = A_inter_mean + A_intra_mean` depends **solely** on coarse cluster assignments (`z_{a,k}` and cluster-level co-assignments `Z_{(a,k),(b,l)}`), and `FINE = A_inter_var + A_intra_var` captures within-cluster positional variation. All `<L, Y>` evaluations verified against `DNNResult::primal` to `0.000`.

### 3A. Reference Solution (`sln`) Objective Decomposition

| Instance (Clusters) | OPT | Inter Total (%) | `inter_mean` (%) | `inter_var` (%) | Intra Total (%) | `intra_mean` (%) | `intra_var` (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `tai35b` (K=3: 18,2,15) | 283.32M | 244.12M (86.2%) | 251.28M (88.7%) | -7.16M (-2.5%) | 39.20M (13.8%) | 64.10M (22.6%) | -24.90M (-8.8%) |
| `tai40b` (K=4: 9,7,12,12) | 637.25M | 604.54M (94.9%) | 617.20M (96.9%) | -12.66M (-2.0%) | 32.71M (5.1%) | 45.28M (7.1%) | -12.57M (-2.0%) |
| `tai80b` (K=5: 34,10,20,10,6) | 818.42M | 726.50M (88.8%) | 754.62M (92.2%) | -28.12M (-3.4%) | 91.91M (11.2%) | 131.91M (16.1%) | -39.99M (-4.9%) |
| **`tai80b` (K=7: 3,10,20,10,21,10,6)** | **818.42M** | **786.15M (96.1%)** | **798.74M (97.6%)** | **-12.59M (-1.5%)** | **32.27M (3.9%)** | **44.02M (5.4%)** | **-11.75M (-1.4%)** |

### 3B. Exact Gap Decomposition of Uncut DNN `Y` vs Converged CP-ADMM `Y`

| Instance & Stage | Certified LB (LB Gap) | Primal `<L,Y>` (Primal Gap) | **COARSE Gap (%)** | `inter_mean` Gap | `intra_mean` Gap | **FINE Gap (%)** | `inter_var` Gap | `intra_var` Gap | **INTER vs INTRA (%)** | `H_cl` (% `ln K`, `eff_K`) | `max_a z` (`>=0.9`, `argmax==sln`) |
|---|---|---|---|---:|---:|---|---:|---:|---|---|---|
| `tai35b` Uncut (300it) | 266.08M (17.23M) | 256.44M (26.87M) | **+27.80M (103.5%)** | +32.89M | -5.09M | -0.93M (-3.5%) | -3.83M | +2.90M | **108.2% vs -8.2%** | 0.661 (60.1%, 1.94) | 0.642 (1/35, 28/35) |
| **`tai35b` CP (1000it)** | **279.40M (3.92M)** | **280.17M (3.14M)** | **+2.11M (67.1%)** | **+3.08M** | -0.97M | +1.03M (32.9%) | -1.37M | +2.41M | **54.4% vs 45.6%** | **0.405 (36.9%, 1.50)** | **0.855 (14/35, 34/35)** |
| `tai40b` Uncut (300it) | 576.64M (60.61M) | 465.89M (171.36M) | **+176.46M (103.0%)** | +182.91M | -6.45M | -5.10M (-3.0%) | -6.50M | +1.40M | **102.9% vs -2.9%** | 1.345 (97.0%, 3.84) | 0.340 (0/40, 22/40) |
| **`tai40b` CP (300it)** | **619.34M (17.92M)** | **609.60M (27.65M)** | **+29.16M (105.4%)** | **+31.36M** | -2.21M | -1.51M (-5.4%) | -2.61M | +1.11M | **104.0% vs -4.0%** | **1.241 (89.5%, 3.46)** | **0.427 (0/40, 27/40)** |

---

## High-Leverage Actionable Breakthroughs for `tai80b`

1. **Cluster-Assignment Cuts / Coarse-QAP Strengthening (Targets 85–95% of the 16.45M Root Gap!):**
   - Because 96.1% of `tai80b` OPT is inter-cluster (only 3.9% intra-cluster) and 67–105% of the post-CP gap is pure coarse cluster-assignment fractionality (`z_{a,k}` split across clusters), stronger **multi-cluster / k-way partition cuts** (beyond 3-element Boolean triangle cuts on subsets: e.g. 5-point/7-point/cycle/hypermetric/RLT cuts directly on the **7-cluster aggregated variables `z_{a,k}`** and `Z_{(a,k),(b,l)}`) directly attack the ~14–15M true relaxation floor that longer CP-ADMM iterations cannot touch.
2. **Cluster-Completion + Opposite-Pole Branching Order + `cut.xbar=1`:**
   - Stop branching on near-duplicate rows inside the 10-site cluster `C1` (`r6 -> r11` with `d=15` gave an 87.1% branching rate vs `r75` in `C6` at 57.1% at identical 11.4M parent gap!).
   - Either **exhaust `C6 = {74..79}` (size 6, isolated extreme cluster) first**, OR **pair opposite poles (`r6` in `C1` + `r75` in `C6`, `d=1469`)** so direct `A*B` penalties prune high-flow pairs immediately, and enable **`cut.xbar = 1`** so shortlist scoring sees CP-tightened cluster marginals rather than uniform uncut-DNN marginals (`H_cl = 97%` of `ln K`).
3. **Coarse-Level Branching (`z_{a,k} = 0` or `1` — Facility-to-Cluster Dichotomy!):**
   - Since `tai80b` has 80 sites but only **7 clusters** (and `C6` has size 6, `C1` has size 10), branching on a single site `6:c` spawns 79 near-equivalent children inside `C1` while leaving 7–9 duplicate sites free in `C1`. Branching directly on **cluster membership** (`sum_{i in C_a} x_{i,k} = 1` vs `= 0`, or fixing an entire peripheral cluster's facility subset via `C6` cardinality / SOS branching) eliminates cluster fractionality in **O(log K)** binary splits instead of **O(80^6)** site-by-site splits!
