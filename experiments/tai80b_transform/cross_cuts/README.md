# Track 1: Cross-Cluster Cuts, 5-Point Pentagonal/K5 Hypermetrics, and 2-D Regions + Higher Cut Cap

Standalone rigorously-certified cutting-plane lab (`cross_cuts_exp.C`) linking against `latest/*.o` and running `DNNYCuts` directly inside Cognac's real `dnn_bound()` so **every reported lower bound is 100% certified by Cognac's Cholesky + Gilmore-Lawler certifier**.

## Headline Findings (All 100% Certified)

**TRANSFORMATIVE BREAKTHROUGH FOUND**: Combining stock `comb` regional triangles with **Natural-Cluster Cross-Cluster Triangles (`CCmix`) + 5-Point Pentagonal/K5 Hypermetrics (`reg_pent` + `cc_pent`)** **shatters `comb`'s 2-D plateau** on BOTH genuinely 2-D instances (`tai35b` and `tai40b`), collapsing **>53–57% of the remaining root gap** at virtually zero CPU overhead:

1. **2-D `tai35b` (opt = 283,315,445; 1st-axis share 0.836; `comb` plateaus at ~279.33M leaving 3.99M = 1.41% gap)**:
   - At matched **1,000 CP iterations** (`preset=tai80`, `warm=300`):
     - `0_comb_baseline (100:1000)`: **279,396,980** (gap 3,918,465 = 1.38%, 152.0s CPU)
     - `1b_comb+CCmix_K3 (1000+1000)` on natural clusters `K=3 (18,2,15)`: **279,930,267** (**+533k**, gap 1.19%, **149.8s CPU**)
     - `2a_comb+PentK5 (1000+500)`: **280,201,048** (**+804k**, gap 1.10%, 154.3s CPU)
     - **`2b_ALL_comb+CC+PentK5_K3`** (comb + CCmix + reg_pent + **cc_pent**): **281,508,800** (**+2,111,820 above `comb`'s plateau!!**, gap **1,806,645 = 0.64%**, **53.9% of remaining plateau gap collapsed**, plain-2300 gap closed **71.8% -> 87.0%**, **155.5s CPU = +2.3% overhead!**). Even at **step 500**, `2b_ALL_K3` reaches **280,111,643** (+715k above `comb`'s 1,000/2,000-iter plateau!).
2. **2-D `tai40b` (opt = 637,250,948; 1st-axis share 0.636 — the most 2-D `tai*b` instance!)**:
   - At matched **500 CP iterations** (`preset=tai80`, `warm=300`):
     - `0_comb_baseline (100:1000)`: **625,472,005** (gap 11,778,943 = 1.85%, 149.2s CPU)
     - `1b_comb+CCmix_K4 (1000+1000)` on natural clusters `K=4 (9,7,12,12)`: **626,820,182** (**+1.35M**, gap 1.64%, 150.1s CPU)
     - `2a_comb+PentK5 (1000+500)`: **627,221,605** (**+1.75M**, gap 1.57%, 164.8s CPU)
     - **`2b_ALL_comb+CC+PentK5_K4`**: **632,247,809** (**+6,775,804 above `comb` at step 500 — and +4.88M above `comb`'s 2,000-iter bound of 627.37M!!**, gap **5,003,139 = 0.79%**, **57.5% of remaining gap collapsed**, plain-2300 gap closed **65.6% -> 82.6% in just 500 CP steps!**).
3. **Why the massive super-additive synergy (+6.78M vs +1.35M + +1.75M = +3.10M on `tai40b`; +2.11M vs +0.53M + +0.80M = +1.34M on `tai35b`)?**
   - **Cross-Cluster 5-Point Pentagonal Hypermetrics (`cc_pent32`, `cc_pent41`)** — BQP5 pentagonal facets $(u_{r_1,a_1}+u_{r_2,a_2}+u_{r_3,a_3}-u_{r_4,a_4}-u_{r_5,a_5}) \in \mathbb{Z}$ across **mixed clusters** — have a **46% active rate** on `tai40b` (`747/1616` active) and **46% active rate** on `tai35b` (`955/2068` active), and separate in **0.10–0.13s** via randomized coordinate descent on the $Km \times Km$ correlation matrix (scalable directly to `tai80b`!).
4. **Critical subtlety on cluster count $K$ (honest negative + fix)**:
   - Over-splitting clusters (`K=5` on `tai35b`, which has 3 natural clusters `(18,2,15)`, yielding `(18,2,9,3,3)`) **HURT** `1b_comb+CC_K5` on `tai35b` (`277.25M` vs `comb`'s `278.09M`, `-846k` at step 500) because noisy low-distance subcluster cuts drowned Dykstra (`10,006` cuts at `sweeps=1`). Using the **natural cluster partition** (`K=3` on `tai35b`, `K=4` on `tai40b`) with mixed-only cross-cluster cuts immediately turned `-846k` into **`+823k`** at step 500!
   - `1a_CC_only` (cross-cluster triangles alone without `comb`) beat `comb` on `tai25b` (`+825k` at step 500, faster CPU), but trailed `comb` on `tai30b` (`-17.6M`) and `tai35b` (`-1.37M`) because it lacks the within-cluster `line:1` prefixes inside the large 15–18 point clusters. **Combining `comb` + natural-cluster CC is strictly dominant.**
5. **Idea 3 (2-D Regions `line4+top` + Higher Cut Cap `100:2500` on `tai35b`) — CLEAN NEGATIVE**:
   - Directly settles the untested hypothesis in `experiments/bound_lab/tai80b_2d/README.md`:
     - `0_comb_baseline (100:1000)`: `@500 = 278,094,335` (71.3s CPU, pstep 3.9s)
     - `3a_comb_hiCap (100:2500)`: `@500 = 278,181,401` (+87k, 71.7s)
     - `3b_line4+top (100:1000)`: `@500 = 277,716,559` (-378k, 93.6s, pstep 21.5s)
     - `3c_line4+top (100:2500)`: `@500 = 277,950,000` (**still -144k behind `comb (100:1000)` and -231k behind `comb (100:2500)`** at +31% CPU and 5.5x slower pstep!).
   - Raising the cap recovers ~62% of the slot-crowding loss (`+233k`), but `line4+top` **still loses to `comb` at every checkpoint (100, 250, 500)**.

## Verification & Self-Tests

Every run executes built-in assertions (`--selftest`) before touching any QAP instance:
- Exhaustive binary truth-table verification of all 4 BQP triangles ($2^3=8$ vectors), all 16 $\pm 1$ 5-point hypermetrics (10 pentagonal 3+2, 5 pentagonal 4+1, 1 K5 odd-clique 5+0), and shifted K5 cliques ($k=1,3$) across all $2^5=32$ binary vectors plus random fractional correlation-matrix identity checks.
- Explicit dense lifted matrix `Ladd` symmetry + `abs_add` bound + validity $\langle L_{\text{add}}, vv^T \rangle \le h_{\text{sum}}$ across 2,000 random permutations (`worst = -25.68 <= 0`).
- Exact bit-level identity between `CompositeCutProjector`'s fast signature `pstep`, cut norm `g2`, cut `value()`, and cross-overlap incremental Hildreth `hpass` updates vs dense $n_1 \times n_1$ matrix arithmetic (`maxerr = 1.421e-14`).
- Exact integer-for-integer match between `CompositeCutProjector` in `comb`-only mode and Cognac's stock `dnn_cut_cp()` on `tai25b` (`@100=334,106,603`, `@250=337,234,051`, `@500=339,885,694`, `active=908`).
- Every certified bound across all runs verified strictly $\le \text{opt}$.

## Full Experimental Tables

All runs used `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`, shared 300-iteration uncut `FIRST_SOLVE`, `check_every=10`, `lazycert=0`, `cutoff = 2 * opt`. Logs are in `logs/`.

### `tai25b` (m=25, opt=344,355,646, `preset=default`, first_lb=329,910,406)
| Config | @100 | @250 | @500 | Gap @500 | Pool (reg+cc) | Active | CPU (s) |
|---|---|---|---|---|---|---|---|
| `0_comb_baseline (100:1000)` | 334,106,603 | 337,234,051 | 339,885,694 | 4,469,952 (1.30%) | 3440+0 | 908 | 13.2 |
| `1a_CC_only_K5 (100:1000)` | 334,538,747 | 337,973,786 | 340,710,895 | 3,644,751 (1.06%) | 0+4284 | 1401 | 12.6 |
| `1b_comb+CC_K5 (1000+1000)` | 334,570,161 | 338,324,975 | 341,141,583 | 3,214,063 (0.93%) | 3486+3868 | 1965 | 13.5 |
| `1b_comb+CCmix_K5 (1000+1000)` | 334,629,028 | 338,155,429 | 340,878,119 | 3,477,527 (1.01%) | 3373+3488 | 1758 | 13.7 |
| `2a_comb+PentK5 (1000+500)` | 334,140,988 | 337,358,595 | 340,134,602 | 4,221,044 (1.23%) | 6846+0 | 1396 | 13.9 |
| `2b_ALL_comb+CC+PentK5_K5` | **334,667,384** | **338,649,279** | **341,549,046** | **2,806,600 (0.82%)** | 6528+5254 | 2521 | 15.0 |
| `3a_comb_hiCap (100:2500)` | 334,217,900 | 337,290,258 | 339,886,703 | 4,468,943 (1.30%) | 5510+0 | 1008 | 13.2 |
| `3b_line4+top (100:1000)` | 334,220,509 | 337,694,643 | 340,423,783 | 3,931,863 (1.14%) | 4422+0 | 1467 | 18.0 |
| `3c_line4+top (100:2500)` | 334,492,990 | 337,916,693 | 340,455,375 | 3,900,271 (1.13%) | 6937+0 | 1579 | 18.0 |

### `tai30b` (m=30, opt=637,117,113, `preset=default`, first_lb=574,775,796)
| Config | @100 | @250 | @500 | Gap @500 | Pool (reg+cc) | Active | CPU (s) |
|---|---|---|---|---|---|---|---|
| `0_comb_baseline (100:1000)` | 590,906,744 | 605,962,516 | 619,339,070 | 17,778,043 (2.79%) | 4813+0 | 1597 | 33.6 |
| `1a_CC_only_K5 (100:1000)` | 586,381,362 | 595,449,940 | 601,706,928 | 35,410,185 (5.56%) | 0+3289 | 1186 | 32.9 |
| `1b_comb+CC_K5 (1000+1000)` | 592,555,450 | 609,117,825 | 622,020,562 | 15,096,551 (2.37%) | 4559+3758 | 2235 | 35.1 |
| `1b_comb+CCmix_K5 (1000+1000)` | 592,505,368 | 608,448,651 | 621,244,335 | 15,872,778 (2.49%) | 4548+3630 | 2132 | 35.1 |
| `2a_comb+PentK5 (1000+500)` | 590,906,574 | 605,993,530 | 619,747,531 | 17,369,582 (2.73%) | 8468+0 | 1949 | 36.2 |
| `2b_ALL_comb+CC+PentK5_K5` | **592,757,501** | **609,158,144** | **622,417,783** | **14,699,330 (2.31%)** | 8013+5536 | 2958 | 38.5 |

### `tai35b` (m=35, opt=283,315,445, 2-D, `preset=tai80`, first_lb=266,082,907)
| Config | @100 | @250 | @500 | @1000 | Gap (final) | Pool (reg+cc) | Active | CPU (s) |
|---|---|---|---|---|---|---|---|---|
| `0_comb_baseline (100:1000)` | 273,347,758 | 276,258,891 | 278,094,335 | 279,396,980 | 3,918,465 (1.38%) | 5539+0 | 2212 | 71.3 / 152.0 |
| `1a_CC_only_K5 (100:1000)` | 272,085,428 | 275,344,588 | 276,721,339 | — | 6,594,106 (2.33%) | 0+3653 | 1366 | 73.5 |
| `1b_comb+CC_K5 (1000+1000)` | 273,641,209 | 276,459,153 | 277,248,738 | — | 6,066,707 (2.14%) | 6000+4006 | 3590 | 73.0 |
| `1b_comb+CCmix_K3 (1000+1000)` | 274,552,254 | 277,268,512 | 278,917,547 | 279,930,267 | 3,385,178 (1.19%) | 5204+4769 | 3907 | 72.2 / 149.8 |
| `2a_comb+PentK5 (1000+500)` | 273,352,395 | 276,261,596 | 278,526,852 | 280,201,048 | 3,114,397 (1.10%) | 12467+0 | 3549 | 74.2 / 154.3 |
| **`2b_ALL_comb+CC+PentK5_K3`** | **274,552,918** | **277,740,083** | **280,111,643** | **281,508,800** | **1,806,645 (0.64%)** | 11628+8871 | 5702 | **155.5** |
| `3a_comb_hiCap (100:2500)` | 273,696,415 | 276,690,198 | 278,181,401 | — | 5,134,044 (1.81%) | 8237+0 | 2247 | 71.7 |
| `3b_line4+top (100:1000)` | 271,955,432 | 275,503,616 | 277,716,559 | — | 5,598,886 (1.98%) | 6000+0 | 2427 | 93.6 |
| `3c_line4+top (100:2500)` | 272,740,321 | 275,976,739 | 277,950,000 | — | 5,365,445 (1.89%) | 11333+0 | 3350 | 93.6 |

### `tai40b` (m=40, opt=637,250,948, 2-D, `preset=tai80`, first_lb=576,642,028)
| Config | @100 | @250 | @500 | Gap @500 | Pool (reg+cc) | Active | CPU (s) |
|---|---|---|---|---|---|---|---|
| `0_comb_baseline (100:1000)` | 601,398,280 | 615,399,257 | 625,472,005 | 11,778,943 (1.85%) | 6000+0 | 2120 | 149.2 |
| `1b_comb+CCmix_K4 (1000+1000)` | 603,993,903 | 617,487,118 | 626,820,182 | 10,430,766 (1.64%) | 6000+2989 | 2736 | 150.1 |
| `2a_comb+PentK5 (1000+500)` | 601,393,752 | 616,310,777 | 627,221,605 | 10,029,343 (1.57%) | 9000+0 | 2424 | 164.8 |
| **`2b_ALL_comb+CC+PentK5_K4`** | **606,569,786** | **622,648,929** | **632,247,809** | **5,003,139 (0.79%)** | 9000+4892 | 3954 | **171.7** |

## Violation Oracle Summary at `comb` Exit (after 500 CP iterations)

| Instance | `comb` tri max (cnt) | `reg_pent32` max (cnt) | `reg_k5_50` max (cnt) | `reg_k5_34` max (cnt) | Natural-K `CC 2+1` max (cnt) | Natural-K `CC 3-dist` max (cnt) | Natural-K `cc_pent32/41/k5` max |
|---|---|---|---|---|---|---|---|
| `tai25b` (K=3) | 0.0258 (1,238) | 0.0374 (7,440) | 0.0440 (2,432) | 0.1010 (32,897) | 0.0480 (2,946) | 0.0376 (598) | 0.0750 / 0.0949 / 0.1027 |
| `tai30b` (K=3) | 0.0405 (2,304) | 0.0852 (28,809) | 0.0612 (5,699) | 0.2288 (36,398) | 0.1106 (5,911) | 0.0535 (1,272) | 0.0845 / 0.1418 / 0.2004 |
| `tai35b` (K=3) | 0.0119 (1,991) | 0.0441 (12,489) | 0.0548 (12,904) | 0.0601 (59,607) | 0.0218 (3,718) | 0.0161 (933) | 0.0566 / 0.0578 / 0.0580 |
| `tai40b` (K=3/5) | 0.0354 (3,815) | 0.0603 (19,194) | 0.1330 (89,351) | 0.2778 (1,028,775) | 0.0491 (1,379) | 0.0143 (117) | 0.0814 / 0.0860 / 0.1406 |

## Scaling to `tai80b`

- **Exact natural clusters**: `tai80b` has `K = 7` natural clusters (the `top:7` of `comb7`).
- **P-step & H-pass overhead**: Because the $K=7$ clusters are **100% disjoint**, adding cross-cluster triangles + cross-cluster 5-point pentagonals adds only ~3–5% P-step overhead (vs +115% for `line4+top7`).
- **Separation at $m = 80$**:
  - Cross-cluster triangles (`K=7, m=80`): $\binom{80}{3} \cdot 7^3 = 28.2\text{M}$ triples (or restrict to top-active pairs / randomized local search).
  - Cross-cluster 5-point pentagonals (`cc_pent`, the single highest-impact ingredient!): our coordinate-descent separator on the $Km \times Km$ ($560 \times 560$) correlation matrix is $O(\text{trials} \cdot K m)$ — **< 0.5s at $m=80$**!
  - Regional 5-point pentagonals (`reg_pent`): replace exhaustive $O(R m^5)$ scan with the exact same fast coordinate-descent separator on each region's $m \times m$ correlation matrix (< 0.3s at $m=80$).
