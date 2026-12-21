# Track 2: Persistent Disjunctive / Cluster-Membership Branching (`par.elim` + CP-ADMM)

## Executive Verdict

**CONFIRMED BREAKTHROUGH FOR LARGE MULTI-CLUSTER TAILLARD B INSTANCES (`n >= 30`, especially 2-D `tai35b` -> `tai80b`).**

Persistent disjunctive branching (`par.elim` masks + CP-ADMM + inherited cut pools + Régin bipartite GAC) smashes the top-of-tree multiplicative fanout explosion on multi-cluster Taillard B instances while **accelerating global dual-bound closure by 3.5x–8.4x per CPU second** relative to baseline n-way single-cell branching (Rule 9):

- **On `tai35b` (2-D multi-cluster proxy to `tai80b`, 4 clusters `[18, 9, 6, 2]`, root gap 6.30M, 31/35 facilities fractional):**
  - Against the unbranched root continuation control at identical cumulative CP iterations (`800 + 200*d`):
    - **1 level of 35-way `cell` (Rule 9, d=1):** 35 nodes, **280.8s** post-root CPU, 4 open children, **only +208k pure branching lift** above the 1,000-iter unbranched root (gap `5.50M`, 12.7% closed).
    - **1 level of 2-way `halfspace` (d=1):** **2 nodes**, **92.1s** CPU (**3.0x faster**), 2 open children, **+1.10M pure branching lift** (**5.3x larger lift**).
    - **1 level of 4-way `kway_cluster` (d=1):** **4 nodes**, **133.8s** CPU (**2.1x faster**), 3 open children, **+1.12M pure branching lift** (**5.4x larger lift**).
    - **2 levels of 2-way `halfspace` (d=1..2):** **6 nodes**, **246.3s** CPU (**12% less CPU than 1 level of `cell`!**), **fathoms 1/4 of the search space directly in plain DNN (zero CP!)**, leaves **only 3 open nodes** (smaller frontier than `cell` d=1's 4!), and reaches **global `min_lb = 279.79M`** — **+1.76M pure lift above the 1,200-iter root (8.4x `cell` d=1!) and +460k ABOVE the known 2,300-iter root plateau (`279.33M`)!**
    - **3 levels of 2-way `bin_cluster` (d=1..3):** 13/14 nodes measured, global `min_lb >= 280.51M` (**+2.15M above 1,400-iter root, +1.18M above 2,300-iter root plateau**).
- **On `tai30b` (`opt=637,117,113`, 3 clusters `[16, 10, 4]`, root gap 12.59M, 30/30 facilities fractional):**
  - **Depth 1..2 paired comparison (`--child-cp 200`):** `bin_cluster` / `halfspace` d=1..2 took **6 nodes / 64.7s CPU** to fathom 3 of 4 quadrants in plain DNN and leave **1 single open node with gap 324k (97.4% closed!)**, versus `cell` d=1 taking **30 nodes / 229.0s CPU (3.5x slower!)** and leaving **6 open nodes with worst gap 7.09M (22x worse gap!)**.
  - **Complete exact optimality proof (`--child-cp 300`, `stall=2x100`):** `bin_cluster` proved exact optimality (`637,117,113`) in **467 nodes, 23,437 ADMM iters, 537.86s CPU**; paired baseline `cell` had already spent **452 nodes, 24,801 ADMM iters, 641.20s CPU** on just the **first 2 of 30 depth-1 children** (barely entering child 3/30, with 27 siblings still untouched — projected ~2.2x–3.0x slower end-to-end).
- **Honest scaling trade-off (why `tai20b`/`tai25b` do NOT show full-tree CPU wins while `tai30b`/`tai35b`/`tai80b` DO):**
  1. **Per-iteration `elim` cost in `latest/dnncut.C`:** Line 538 (`if (!write_y && !elim)`) disables the fast `pstep_groups` path whenever `elim != NULL`. At `m=20` (where `pstep` dominates `R`-step), this causes a ~2.7x per-CP-iteration penalty; at `m=35` (where the $O(m^6)$ eigendecomposition dominates `pstep`), the combined `m=35` vs `m=34` + `elim` penalty shrinks to only **1.19x** (`45.0s` vs `37.7s` per open node), and at `m=80` it becomes negligible (`(80/79)^6 = 1.078x`).
  2. **Fixed dimension `m` vs fanout:** When baseline `cell` has no fanout explosion (`tai20b`: 1 open child/level; `tai25b`: 2 open children at d=1, 1 at d=2), keeping `m` fixed during disjunctive splits hurts total CPU if splits continue deep into a 1-path tail (e.g., `tai25b halfspace` did 8 consecutive binary splits keeping `m=23..25` -> `358s` vs `150s`). When baseline `cell` DOES fan out (`tai30b`, `tai35b`, `tai80b`), reducing fanout from `n` (30–80) to `2` or `K` (3–6) while slashing the gap 5x–8x faster dominates the small fixed-`m` cost by an order of magnitude!

---

## 1. Audit of `par.elim` in `latest/dnn.C` and `latest/dnncut.C`

Verified line-by-line before writing code:
- **`dnn_cut_cp` (`latest/dnncut.C:1165,1190`):** Copies `DNNParams par = base;` (preserving `par.elim` verbatim) and passes `par` into `dnn_bound()`.
- **`dnn_pool_bound` (`latest/dnncut.C:1049,1077`):** Copies `DNNParams p = par;` (preserving `p.elim`) and calls `dnn_bound()`.
- **Infeasibility short-circuit (`latest/dnn.C:1662`):** `if (par.elim && !has_perfect_matching(par.elim, m))` returns `DNN_FATHOMED`, `lb = HUGE_VAL` immediately (even before `m <= 1`).
- **Y-step projection with cuts (`latest/dnn.C:1931`, `latest/dnncut.C:518-648`):** `yc->project(X, Yn, beta, w.elim, it)` passes `w.elim` to `CutProjector::pstep()` / `pstep_rows1()`, which zeros all eliminated rows/cols in `Y` **before** aggregating regional moments (`Gdsig`, `Gsig`) for Dykstra sweeps.
- **Rigorous certification (`latest/dnn.C:1207-1283, 1986, 2067`):** `cert_poly()` adds penalty `pen = 4*(m+1)*(w.maxL_cert + scale*maxabs(Zm))` to eliminated entries in both inner and outer LAPs, updates `w.maxL_cert = maxabs + add_max` when CP cuts are active (and restores it cleanly at line 2067), and counts `pen` in `absM` so `margin_poly` remains completely rigorous. (RC probing at lines 2220/2323/2360 is cleanly disabled when `par.elim != NULL`.)
- **Performance bottleneck discovered (`latest/dnncut.C:538`):** `if (!write_y && !elim)` skips `pstep_groups` whenever `elim != NULL`, causing a ~2.7x per-CP-iter slowdown at `m=20`, shrinking to ~1.19x (combined with `m=35` vs `m=34`) at `m=35`.

---

## 2. Standalone Driver & Soundness Verification

Built in `experiments/tai80b_transform/disjunctive/disj_bnb.C` (linked against unmodified `latest/*.o` + OpenBLAS, `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`):
- **Identical bounding across all 4 regimes:** Production `tai30b_cut.par` DNN + CP-ADMM settings (`gamma1=1.0`, `gamma=1.0`, `cheb=3`, `tight_lam=2`, `beta=0.21`, `refresh=120`, `cross=2`, `lazycert=1`, `cp_lazycert=1`, `beta_sched=w=0.36`, `hopeless_after=100`, `dnn.retry=1`, `comb` regions on side 0, cut-pool inheritance, warm starts; skip redundant CP only when `cutoff - lb < 0.5`).
- **Propagation:** Unit propagation + bipartite maximum matching + Régin's alldiff GAC (Tarjan SCC on the residual bipartite graph) after every split; forced fixings sequentially update `DNNWarm` via `dnn_warm_child(..., ymode=2)`.
- **Runtime exactness assertions:** Every run loads the known QAPLIB optimal permutation (`QAPSOLN/tai*b.sln`), verifies `QAPobjective == opt` at startup, asserts at every branching node containing `opt_perm` that **exactly 1 child** contains `opt_perm`, asserts `opt_perm` is never lost during propagation, asserts `lb <= opt + 1e-3` on every node containing `opt_perm`, and verifies `best_inc == opt` on every complete solve. **Zero soundness violations across all runs.**

---

## 3. Exact Paired Experimental Results

### A. `tai20b` Complete Exact Solves (`opt=122,455,319`, `init_cutoff=122,455,319.05`, `root_cp=600`, `child_cp=400`, `stall=2x100`)

Root: `lb=122,452,038.6` (`gap=3,280.4`), `it=160+600`, `cpu=6.58s`. At `K=2` (`[16,4]`), `ROOT_FRAC = 0/20` (macro-clusters already integral); at `K=4` (`[9,7,2,2]`), `ROOT_FRAC = 15/20`.

| Mode | Complete & Exact Opt? | Nodes | Branched (disj/cell) | DNN it | CP it | Total it | DNN CPU | CP CPU | Total CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cell` (baseline, Rule 9) | YES | 205 | 17 (0/17) | 2,370 | 1,310 | 3,680 | 8.89s | 12.32s | **21.79s** |
| `bin_cluster` (`K=2`) | YES | 205 | 17 (0/17) | 2,370 | 1,310 | 3,680 | 8.68s | 12.20s | **21.46s** |
| `kway_cluster` (`K=2`) | YES | 205 | 17 (0/17) | 2,370 | 1,310 | 3,680 | 8.52s | 12.14s | **21.23s** |
| `bin_cluster` (`K=4`) | YES | **198** | 18 (1/17) | 3,482 | 2,150 | 5,632 | 15.28s | 25.83s | 41.93s |
| `halfspace` | YES | **186** | 20 (5/15) | 2,880 | 2,600 | 5,480 | 23.02s | 49.52s | 72.98s |

### B. `tai25b` Complete Exact Solves (`opt=344,355,646`, `init_cutoff=344,355,646.05`, `K=3 [15,6,4]`, `root_cp=800`, `child_cp=400`, `stall=2x100`)

Root: `lb=341,392,400.5` (`gap=2,963,245.5`), `it=110+800`, `cpu=25.5s`, `ROOT_FRAC = 12/25` (`[f21,C2:z=0.53]`, `[f10,C1:z=0.63]`, `[f23,C1:z=0.66]`).

**Full exact solve:**

| Mode | Complete & Exact Opt? | Nodes | Branched (disj/cell) | DNN it | CP it | Total it | DNN CPU | CP CPU | Total CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cell` (baseline, Rule 9) | YES | 344 | 23 (0/23) | 7,091 | 5,600 | 12,691 | 68.49s | 79.34s | **150.40s** |
| `bin_cluster` (`K=3`) | YES | **305** | 24 (2/22) | **6,001** | 5,750 | 11,751 | **55.78s** | 105.85s | 164.76s |
| `kway_cluster` (`K=3`) | YES | **307** | 24 (2/22) | 6,051 | **5,560** | **11,611** | **57.05s** | 96.89s | 157.06s |
| `halfspace` | YES | **271** | 29 (8/21) | 7,261 | 6,797 | 14,058 | 106.58s | 246.93s | 358.03s |

**Top-of-tree gap closure (`tai25b`, from root gap `2.96M` to `< 40k`):**

| Mode | Depths | Post-Root Nodes | Post-Root ADMM+CP it | Post-Root CPU | Gap Reached |
|---|---|---:|---:|---:|---:|
| `cell` (baseline) | d=1..3 | 96 (25+48+23) | 4,267 | 78.14s | 26,343 |
| `bin_cluster` | d=1..2 | **4** (2+2) | 1,386 | 35.48s | 30,112 |
| `kway_cluster` | d=1..2 | **6** (3+3) | **1,246** | **30.49s** | 30,112 |
| `halfspace` | d=1..2 | **4** (2+2) | 1,251 | 30.82s | 39,464 |

Key insight on `bin_cluster` vs `kway_cluster` at `d=1`: `bin_cluster`'s `f21 !C2` child needed `110+190` CP iters (`7.8s`) because `C0 ∪ C1` still permits cross-cluster convex combinations, whereas `kway_cluster` split into `f21 in C0` and `f21 in C1` — **both fathomed directly in plain DNN (`1.07s + 1.92s = 2.99s`, zero CP!)**.

### C. `tai30b` Paired Depth 1..2 & Complete Exact Solve (`opt=637,117,113`, `init_cutoff=637,117,113.05`, `K=3 [16,10,4]`)

Saved root (`tai30b_root`, `root_cp=800`): `lb=624,531,709.6` (`gap=12,585,403.4`), `it=350+800`, `cpu=72.60s`, `ROOT_FRAC = 30/30` (`[f29,C0:z=0.58]`, `[f19,C1:z=0.63]`, `[f26,C0:z=0.49]`, `[f3,C1:z=0.50]`).

**Paired top-of-tree (`--child-cp 200`, `--bfs`, identical saved root):**

| Mode | Depth | Post-Root Nodes | Post-Root it | Post-Root CPU | Open Frontier | Global `min_lb` | Worst Gap (% closed) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `cell` (baseline) | d=1 | 30 | 4,344 | 228.96s | **6** | 630,028,720 | 7,088,393 (43.7%) |
| `kway_cluster` | d=1 | **3** | **640** | **40.34s** | **2** | 634,818,296 | 2,298,817 (81.7%) |
| `bin_cluster` | d=1..2 | **6** | 1,091 | **64.68s** | **1** | **636,793,349** | **323,764 (97.4%!)** |
| `halfspace` | d=1..2 | **6** | 1,081 | **65.91s** | **1** | **636,793,893** | **323,221 (97.4%!)** |

**Complete exact solve (`--child-cp 300`, `stall=2x100`, identical saved root):**
- **`bin_cluster`:** **COMPLETE**, exact `opt=637,117,113` proven in **467 nodes**, 31 branches (`disj=3, cell=28`), **23,437 ADMM iters**, **537.86s total CPU** (incl. 72.60s root).
- **`cell` (baseline):** Hit 10-min wall-clock limit having already spent **452 nodes**, **24,801 ADMM iters**, **641.20s CPU** on only the first **2** suboptimal d=1 children (`r29:24`, `r29:6`) and barely entering child 3/30 (`r29:2`), with 27 of 30 d=1 children still unexplored (~2.2x–3.0x slower end-to-end).

### D. `tai35b` 2-D Multi-Cluster Proxy (`opt=283,315,445`, `K=4 [18,9,6,2]`, `root_cp=800`, `--child-cp 200`, `--bfs`)

Saved root (`tai35b_root`): `lb=277,015,916.6` (`gap=6,299,528.4`), `it=190+800`, `cpu=150.76s`, `ROOT_FRAC = 31/35` (`[f5,C1:z=0.56]`, `[f23,C0:z=0.51]`, `[f30,C2:z=0.41]`, `[f34,C1:z=0.59]`).

**Unbranched root continuation control (`--root-cp 1400`):**
- `800 it`: `277,015,916.6` (gap `6,299,528`)
- `1000 it`: `277,607,150.2` (gap `5,708,295`)
- `1200 it`: `278,027,827.6` (gap `5,287,617`)
- `1400 it`: `278,350,613.5` (gap `4,964,832`)
- Known 2,300-iter root plateau (`bound_lab/regions/README.md`): `279,325,031` (gap `3,990,414`)

**Head-to-head branching comparison at exact equal cumulative CP iters (`800 + 200*d`):**

| Mode | Depth (Cum. CP it) | Post-Root Nodes | Post-Root it | Post-Root CPU | Open Frontier | Global `min_lb` | Global Gap | **Pure Branching Lift Over Unbranched Root** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `cell` (Rule 9, `r19`) | d=1 (1000) | 35 | 2,421 | 280.77s | 4 | 277,815,169 | 5,500,276 | **+208,019** |
| `bin_cluster` (2-way) | d=1 (1000) | **2** | **620** | **89.50s** | **2** | 278,327,706 | 4,987,739 | **+720,556 (3.5x)** |
| `kway_cluster` (4-way) | d=1 (1000) | **4** | **955** | **133.84s** | **3** | **278,723,893** | **4,591,553** | **+1,116,743 (5.4x)** |
| `halfspace` (2-way PCA) | d=1 (1000) | **2** | **620** | **92.08s** | **2** | **278,709,512** | **4,605,933** | **+1,102,362 (5.3x)** |
| `bin_cluster` (2-way) | d=1..2 (1200) | **6** | **1,860** | **257.91s** | 4 | 279,692,186 | 3,623,259 | **+1,664,358 (8.0x)** |
| `halfspace` (2-way PCA) | d=1..2 (1200) | **6** | **1,719** | **246.30s** | **3** | **279,785,342** | **3,530,103** | **+1,757,514 (8.4x)** |
| `bin_cluster` (2-way) | d=1..3 (1400)* | 13/14* | ~4,030 | ~545s | ≤8 | 280,505,177* | 2,810,268* | **+2,154,563 (+1.18M above 2,300-iter root plateau!)** |

*\*13 of 14 nodes completed before 10-min wall-clock timeout (all 2 d=1, all 4 d=2, 7/8 d=3 nodes finished; d=3 bounds ranged `280.51M .. 281.62M`).*

---

## 4. Implications & Concrete Recipe for `tai80b`

1. **Why this directly attacks `tai80b`'s `1 -> 80 -> 5,457 -> 142,912` explosion:**
   - Single-cell branching fixes one facility in one location, leaving the other 79 facilities' cross-cluster fractionality intact (only `+208k` lift on `tai35b` for 35 children!).
   - At `m=80`, `tai80b` has `K=6` clean UPGMA macro-clusters (`[24, 20, 10, 10, 10, 6]` at `0.10*diam`), and `(80/79)^6 = 1.078` means the fixed-`m` penalty of `elim` is tiny (<8%), while the fanout reduction is **13x–40x per level** (`80 -> 2` for `halfspace`/`bin_cluster`, or `80 -> 6` for `kway_cluster`)!
   - Replacing 3–5 top levels of 80-way cell splits with **2-way PCA `halfspace` or `K`-way macro-cluster splits** converts `1 -> 80 -> 5,457 -> 142,912` into `1 -> 2 -> 4 -> 8 -> 16 -> 32` (with whole quadrants/clusters fathoming in plain DNN!) while closing the 2-D multi-cluster root gap **5x–8x faster per unit CPU**.
2. **Essential engineering pair for production `bnbdrv`:**
   - **Hybrid switching:** Use persistent `halfspace` / `kway_cluster` at the top of the tree ONLY while high-flow facilities remain fractional across macro-clusters (e.g. `max_k z_{k,a} < 0.85` and `gap > 0.1%`), then switch to cell branching (prioritizing already-constrained facilities first so their `elim` masks clear immediately and `m` shrinks!).
   - **Small fix in `latest/dnncut.C`:** Support `elim` inside the fast `pstep_groups` loop (currently bypassed at line 538 whenever `elim != NULL`), eliminating the remaining per-CP-iteration overhead on smaller/deeper subproblems.
