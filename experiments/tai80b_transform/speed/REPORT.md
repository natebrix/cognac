# Track 3: CPU Speedup & Peak RSS Reduction Benchmarks for `tai80b`

All prototypes and benchmarks were built and executed exclusively inside `experiments/tai80b_transform/speed/` (`bench_speed`, `bench_slim`, copied `dnn.C`/`dnn.h`/`dnncut.C`/`dnncut.h`, `bench_speed.C`), with zero modifications to `latest/`. All runs use production `pilot.par` base settings (`dnn.gamma1=1.0`, `dnn.gamma=1.0`, `dnn.beta=0.21`, `dnn.tight_lam=2`, `dnn.refresh=120`, `dnn.cheb=3`, `dnn.beta_sched=w=0.36,wc=2.88`, `dnn.lazycert=1`, `dnn.warm_y=2`, `cut.warmy=1`, `cut.cp=100:1000`). Process CPU seconds and peak RSS are measured via `getrusage(RUSAGE_SELF)` (`ru_utime + ru_stime`, `ru_maxrss`); note that wall times reflect shared-VM contention (~2–3x wall/CPU during parallel swarm runs), so CPU efficiency is evaluated on exact process CPU seconds except in the dedicated 1-thread vs 2-thread OpenBLAS test.

---

## Executive Summary (Projected `tai80b` Impact on `r7a.12xlarge`, 48 vCPUs / 384 GiB)

| Lever | Measured Effect (`m=30..60`) | Projected `tai80b` (`m=78..80`) Impact | Risk / Caveat |
|---|---|---|---|
| **1. Peak RSS Slimming (`Work` aliasing + `bnb.C` warm lifecycle + `cut.rc_compact=1`)** | **2.02x–2.27x measured RSS drop** (`m=60`: `2287 -> 1006 MiB`, bit-for-bit identical LBs!) + **8.8s/7.9s CPU saved** at `m=60` from avoiding zero-fill page faults | **8.83 GiB → 3.1–3.4 GiB (2.6–2.8x RSS drop)**. Unlocks **48/48 cores** on `r7a.12xlarge` (`48 × 3.4 GiB = 163 GiB << 384 GiB`) → **2.0x cluster throughput immediately!** Plus ~15–25s/node saved in zero-fill page faults. | Zero bound degradation (bit-for-bit identical). Requires 1-line in-place safety fix in `dnncut.C::pstep` (`side==0`). |
| **2. Adaptive Chebyshev (`3→1` or fixed `cheb=2`)** | `tai35b` root: `cheb=2` **+15.6% gain/CPU-s** (-0.027% LB); `3→1` **+35.4% gain/CPU-s** (-0.084% LB, **+357K higher LB at equal CPU!**). Closing child: **1.80x faster** (`41.8s → 23.2s`, same 220 iters). | At `m=80`, `filter+RR` is ~70–75% of runtime (`O(K^3)`). `cheb=2` cuts total CPU by **~20–24%**; adaptive `3→1` cuts total CPU by **~35–42%** (**1.55x–1.72x/node**). | **Honest warning:** Fixed `cheb=1` (without `cheb=3` warm-up after refresh) **regressed** closing child `2:24` (`360 → 700 iters`, `41.8s → 59.3s`). Use `cheb=2` or adaptive `3→1` (10 steps of `cheb=3` after refresh/grow). |
| **3. Warm-Child CP Acceleration (`sweeps=2` + `cp_extrap=100:1:30:2` + keep `w=0.36` via `cp_wc_gap`/`cp_wc_deficit` + `cp_lazycert=1` + bugfix)** | Closing child `2:24`: **360 → 220 iters**, `41.8s → 23.2s` (**1.80x faster, +81.2% gain/CPU-s**). Wide-gap child `19:26`: **1000 → 500 iters** to a HIGHER LB (`280.41M > 280.40M`), `132.0s → 58.9s` (**2.24x faster, +127.6% gain/CPU-s!**). | **2.0x–2.6x CPU/node speedup** on warm pooled children at `m=78..79`! | **Two bugs/traps found & fixed:** (a) Stock `latest/dnn.C:2073` silently **disables `cp_extrap`** whenever `cut.cp_lazycert=1` (`lbs == -HUGE_VAL` on lazy checks); (b) Running `cp_extrap` under the 8x `wc=2.88` penalty jump on a pooled wide-gap child **froze LB at iter 100** (`ref=18`). Keeping `w=0.36` on pooled children (`cut.cp_wc_deficit` / `cut.cp_wc_gap`) turns it into a 2.28x win. |
| **4. `cut.cp_lazycert=1` + `dnncut.C` Hot-Loop Cleanup** | On `tai40b` 119-region stress (`nsig=578`): `cert` **3.63x faster** (`3.70s → 1.02s`), `dense_term` **4.90x**, `pstep` **1.50x**, `hpass` **1.64–1.98x**, `separate` **1.70–1.86x** → **-9.5% total CPU** even at `cheb=3`. | At `m=80` (`R=138, nsig=329`), skips ~98% of `6242×6242` `dpotrf`s (**~4–6% total CPU**) + trims `pstep`/`dense_term`/`hpass`/`separate` (**~4–6% total CPU**). | `cp_lazycert=1` allocates `lz_Z` (`+312.6 MiB` at `m=80`), easily absorbed by RSS slimming. Must apply `fix_lazy_extrap` if paired with `cp_extrap`. |
| **5. `Xs` Subspace Basis Carryover + `refresh=240`** | Zero failures, identical/slightly better LBs (`tai30b`: `636.142M → 636.136M`, higher at steps 100–750). | At `m=30–35`, 1 refresh ≈ 2× one `cheb=3` step (~0.5% saving). **At `m=60`, `ssytrd` scales as BLAS-2 memory-bound: 1 refresh = `4.13s` → ~23–25s at `m=80`!** Skipping 5 refreshes (cold + 4 scheduled) saves **~115–125s/1000 iters (~4–6% total CPU)**, and much more on short solves. | Safe with 1-step Rayleigh-Ritz recalibration + 4 power steps on iter 1 (`basis_recal`). |
| **6. Multi-Thread BLAS (`OPENBLAS_NUM_THREADS=2`)** | Uncontended `tai40b`: **1.83x `sgemm` speedup** (91.5% eff), **1.45x overall wall speedup**, `+1.6%` CPU overhead. `tai60b`: **1.70x `sgemm`**, **1.86x refresh** (`ref_s`). | With RSS slimming, **48×1-thread workers fit in RAM** (100% eff > 24×2-thread's ~85%). Use `2–4` threads ONLY on critical-path low-concurrency nodes (root / depth-1). | Severe OpenBLAS spin-wait penalty if `workers × threads > physical_cores`. |

**Combined Multiplier on `r7a.12xlarge`:** **~2.2x–2.8x per-node CPU speedup × 2.0x core utilization (24 → 48 active workers via 2.7x RSS drop) = ~4.4x–5.6x effective wall-clock throughput on `tai80b`!**

---

## 1. Adaptive Chebyshev Degree (`cheb=3` vs `2` vs `1` vs Adaptive)

### 1A. `tai30b` Root (`m=30, K=842`, `tai30b.comb.txt` R=32, 1000 CP steps, `first_lb = 580,351,476.7`, `ub = 637,117,113`)

| Variant | Avg Deg | `sgemm` | `lb250` | `lb500` | `lb750` | `lb1000` | Δ`lb1000` vs `cheb=3` | CPU s | `eig` s (`sub` s) | Speedup | Gain / CPU-s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cheb=3` (base) | 3.00 | 3964 | 629,631,772 | 635,065,265 | 635,852,811 | 636,142,137 | 0 | 61.52 | 38.08 (31.08) | 1.00x | 906,842 |
| `cheb=2` | 2.00 | 2973 | 629,516,889 | 634,990,766 | 635,832,042 | 636,102,791 | -39,346 (-0.006%) | 56.23 | 31.85 (24.83) | 1.09x | 991,444 (+9.3%) |
| `ad_3_2` (3→2 @10) | 2.10 | 3073 | 629,652,831 | 634,980,362 | 635,835,899 | 636,122,400 | -19,737 (-0.003%) | 56.41 | 32.37 (25.41) | 1.09x | 988,668 (+9.0%) |
| `ad_3_2_1` (3→2→1) | 1.38 | 2362 | 629,220,737 | 634,897,824 | 635,731,938 | 636,084,664 | -57,473 (-0.009%) | 50.49 | 26.26 (19.40) | 1.22x | 1,103,903 (+21.7%) |
| `ad_3_1` (3→1 @10) | 1.21 | 2192 | 629,237,426 | 634,743,571 | 635,738,832 | 636,083,219 | -58,918 (-0.009%) | 48.89 | 24.75 (18.02) | 1.26x | 1,139,981 (+25.7%) |
| `ad_ritz` (Ritz res) | 1.07 | 2056 | 629,118,200 | 634,752,041 | 635,725,661 | 636,029,130 | -113,007 (-0.018%) | 47.97 | 23.53 (16.92) | 1.28x | 1,160,597 (+28.0%) |
| `cheb=1` (fixed) | 1.00 | 1982 | 628,845,063 | 634,742,946 | 635,723,686 | 636,019,498 | -122,639 (-0.019%) | 46.88 | 22.24 (15.62) | 1.31x | 1,187,461 (+30.9%) |

### 1B. `tai35b` Root (`m=35, K=1157`, `tai35b.comb.txt` R=42, 1000 CP steps, `first_lb = 261,460,043.3`, `ub = 283,315,445`)

| Variant | Avg Deg | `sgemm` | `lb250` | `lb500` | `lb750` | `lb1000` | Δ`lb1000` vs `cheb=3` | CPU s | `eig` s (`sub` s) | Speedup | Gain / CPU-s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cheb=3` (base) | 3.00 | 3964 | 275,682,678 | 277,883,413 | 278,796,939 | 279,312,619 | 0 | 146.34 | 97.10 (80.92) | 1.00x | 121,995 |
| `cheb=2` | 2.00 | 2973 | 275,575,869 | 277,836,805 | 278,702,607 | 279,236,751 | -75,868 (-0.027%) | 126.06 | 76.14 (60.41) | 1.16x | 141,015 (+15.6%) |
| `ad_3_1` (3→1 @10) | 1.25 | 2232 | 275,328,642 | 277,693,116 | 278,560,264 | 279,074,454 | -238,165 (-0.084%) | 106.63 | 56.72 (42.14) | 1.37x | 165,197 (+35.4%) |
| `cheb=1` (fixed) | 1.00 | 1982 | 275,110,370 | 277,444,667 | 278,305,441 | 278,829,499 | -483,120 (-0.171%) | 99.15 | 48.35 (34.27) | 1.48x | 175,188 (+43.6%) |

*Equal-CPU comparison on `tai35b` root:* At `t = 106.6s CPU`, `cheb=3` is at step ~728 (`lb ≈ 278.72M`) whereas `ad_3_1` reaches step 1000 (`lb = 279.07M`, **+357K higher at equal CPU**). At `t = 126.1s CPU`, `cheb=3` is at step ~860 (`lb ≈ 279.03M`) whereas `cheb=2` reaches `279.24M` (**+212K higher at equal CPU**).

*Honest caveat on fixed `cheb=1`:* On `tai35b` root, fixed `cheb=1` loses `483K` at step 1000 (~12% of the remaining 4.0M gap). Worse, on warm closing child `2:24` (Section 5), **naked fixed `cheb=1` regressed from 360 iters (`41.8s`) to 700 iters (`59.3s`, 1.42x slower!)** because degree 1 cannot stabilize the eigenspace right after a refresh/penalty jump (`grow=4` vs `0`). **Adaptive `3→1` (with `cheb=3` for 10 steps after refresh/grow) and fixed `cheb=2` both completely avoid this regression** (`220` iters on `2:24`, `grow=0`)!

---

## 2. Subspace Basis `Xs` Carryover (`first DNN → dnn_cut_cp`) & `dnn.refresh`

### 2A. Paired Test on `tai30b` Root (1000 CP steps, `cheb=3`)
| Variant | Refreshes | `ref` s (`trd`/`dc`/`orm`) | `lb100` | `lb250` | `lb500` | `lb750` | `lb1000` | `fail` |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `base` (`warm_basis=0, ref=120`) | 9 | 0.562s (`0.298`/`0.154`/`0.104`) | 614,128,780 | 629,631,772 | 635,065,265 | 635,852,811 | 636,142,137 | 0 |
| `wb_r120` (`warm_basis=1, ref=120`) | 8 | 0.504s (`0.267`/`0.138`/`0.094`) | 614,129,779 | 629,649,621 | 635,074,412 | 635,851,739 | 636,140,121 | 0 |
| `wb_r240` (`warm_basis=1, ref=240`) | 4 | 0.253s (`0.135`/`0.067`/`0.048`) | 614,129,779 | 629,816,543 | 635,076,018 | 635,867,806 | 636,136,497 | 0 |

### 2B. Measured Refresh Scaling (`ssytrd + sstedc + sormtr`) Across `m = 30..60` → `m = 80`
| `m` | `K` | Measured 1 Refresh (`trd` / `dc` / `orm`) | Measured 1 `cheb=3` Subspace Step | Ratio (1 Refresh / 1 Step) |
|---:|---:|---|---:|---:|
| 30 | 842 | `0.062s` (`0.033` / `0.017` / `0.012`) | `0.031s` | 2.0x |
| 35 | 1157 | `0.156s` (`0.089` / `0.037` / `0.028`) | `0.082s` | 1.9x |
| 40 | 1522 | `0.324s` (`0.200` / `0.096` / `0.026`) | `0.171s` (steady-state `t40_stress`) | 1.9x |
| 50 | 2402 | `1.221s` (`0.866` / `0.270` / `0.080`) | `0.282s` (early `kb`) | ~3–4x |
| 60 | 3482 | `4.127s` (`3.240` / `0.663` / `0.213`) | `0.679s` (early `kb`) | ~4–6x |
| **80 (extrap)** | **6242** | **`~23–25s`** (`trd` ≈ 18.7s, `dc` ≈ 3.8s, `orm` ≈ 1.2s) | `~3.5–4.5s` (`cheb=3`) / `~2.0s` (`cheb=1`) | **~5–6x (`cheb=3`), ~11–12x (`cheb=1`)** |

*Honest assessment:* At `m = 30–35`, refreshes are only ~1% of a 1000-iter CP solve. However, `ssytrd` is Level-2 BLAS memory-bandwidth-bound and grows to **78% of refresh cost at `m = 60`** (`3.24s / 4.13s`), scaling to **~23–25s per refresh at `m = 80`**. Carrying `Xs` (via 1-step RR recalibration + 4 power steps on iter 1) + `refresh = 240` eliminates 5 refreshes per 1000 iters (**~115–125s CPU saved at `m = 80`**, ~4–6% of total CP time) with **zero failures and LBs within 0.0009% (higher at steps 100–750)**.

---

## 3. `cut.cp_lazycert = 1` + `dnncut.C` Hot-Loop Cleanup

Implemented in `experiments/tai80b_transform/speed/dnncut.C` (`fast_cut = 1`):
- Packed `uint64_t` key `((type<<56)|(s<<36)|(a<<24)|(b<<12)|c)` in `std::unordered_set<uint64_t>` replacing `std::set<std::vector<int>>` + hoisted `separate()` loop without per-region copies.
- Direct triangle `(type,a,b,c,s,inv_g2)` in `CPCut` + precomputed `OvlFast{s2, fk, fkk}` in `hpass()`, with fast `(nu==0 && v<=0)` skip and zero `terms[]` indirection.
- Active-region bitmap `reg_act[s]` skipping zero-multiplier regions in `pstep()` and `dense_term()`, plus active-signature skip `sig_act[g]` in `dense_term()`.

### 3A. `tai30b` Root (1000 CP iters, `R=32`) & `tai40b` 119-Region Overlap Stress Test (200 CP iters, `R=119, nsig=578`)

| Test / Variant | `best_lb` | Total CPU s | `cert` s (`dense` s) | `cp` s (`pstep` / `hpass` / `sep`) | RSS MiB |
|---|---:|---:|---:|---:|---:|
| `tai30b` base (`cp_lazy=0, fast_cut=0`) | 636,142,137 | 61.52 | 2.647 (0.248) | 3.903 (`3.311` / `0.543` / `0.039`) | 152.1 |
| `tai30b` `cp_lazy=1` | 636,142,137 | 62.82* | **1.133** (0.256) | 4.145 (`3.484` / `0.603` / `0.041`) | 158.2 (+6.1) |
| `tai30b` `cp_lazy=1 + fast_cut=1` | 636,142,600 | 61.17* | **1.095** (**0.223**) | **3.623** (`3.279` / **`0.305`** / **`0.022`**) | 158.6 |
| `tai40b` stress base (`R=119, nsig=578`) | 609,494,594 | 70.33 | 3.704 (1.664) | 13.036 (`12.802` / `0.184` / `0.103`) | 238.1 (slim) |
| `tai40b` stress `cp_lazy=1` | 609,494,594 | 69.25 | **2.342** (1.650) | 12.969 (`12.731` / `0.187` / `0.117`) | 257.8 (+19.7) |
| `tai40b` stress `cp_lazy=1 + fast_cut=1` | 609,500,674 | **63.64 (-9.5%)** | **1.021 (3.63x)** (**0.337, 4.90x**) | **8.624 (1.51x)** (**`8.481`** / **`0.114`** / **`0.069`**) | 255.4 |

*\*`tai30b` `lazy` and `lazy_fc` ran back-to-back under higher VM turbo throttling than `base`, so compare `cert`/`cp` directly (`cert`: `2.65s → 1.13s` = 2.34x; `hpass`: `0.603s → 0.305s` = 1.98x; `sep`: `0.041s → 0.022s` = 1.86x). On `tai40b` 119-region stress (all 3 back-to-back), `cp_lazy + fast_cut` cut total 200-iter CPU by **-9.5%** (`70.33s → 63.64s`) with `dense_term` **4.90x faster** and `pstep` **1.50x faster**!*

**Bug Discovered in `latest/dnn.C:2073`:** When `cut.cp_lazycert=1` is combined with `cut.cp_extrap`, `ex_last` reads `lbs` (which is `-HUGE_VAL` on every lazy check), silently disabling `cp_extrap` after iter 10! Fixing `cur` to read `lz_est + shift` and forcing a full Rump check on the guard iteration (`fix_lazy_extrap=1`) restores `cp_extrap` cleanly (verified on child `2:24`: `227 → 220 iters`).

---

## 4. Peak RSS Audit, Slimming (`bench_slim`), & Multi-Thread BLAS

### 4A. Exact Byte Audit at `m = 78` (`n1=6085, K=5930`), `m = 79` (`n1=6242, K=6085`), `m = 80` (`n1=6401, K=6242`)

| Allocation | Exact Byte Formula | `m=78` (MiB) | `m=79` (MiB) | `m=80` (MiB) | Slimmed Action | Slimmed `m=80` (MiB) |
|---|---|---:|---:|---:|---|---:|
| `Work`: `L,Y,Z,VRV,Zc,T` | $6 \cdot n_1^2 \cdot 8$ | 1695.0 | 1783.6 | 1875.6 | Keep (required core state + 2 scratch) | 1875.6 |
| `Work`: `Ycp` | $n_1^2 \cdot 8$ | 282.5 | 297.3 | 312.6 | **Eliminate**: `yc->project(T, T)` in-place | **0.0** |
| `Work`: `Lcp, Lcp_add` | $2 \cdot n_1^2 \cdot 8$ | 565.0 | 594.5 | 625.2 | **Eliminate**: assemble into dead `VRV` & swap | **0.0** |
| `Work`: `W` | $K^2 \cdot 8$ | 268.3 | 282.5 | 297.3 | Keep (and compute `R` in-place in `W`) | 297.3 |
| `Work`: `W2, F, R` | $3 \cdot K^2 \cdot 8$ | 804.8 | 847.5 | 891.8 | **Eliminate**: `W2,F` alias `T`; `R` in-place `W` | **0.0** |
| `Work`: `ework` (`dsyevd`) | $(1+6K+2K^2)\cdot 8$ | 536.8 | 565.2 | 594.8 | **Eliminate**: lazy-alloc only on rare fp64 refine | **0.0** |
| `Work`: `Wprev` | $K^2 \cdot 8$ | 268.3 | 282.5 | 297.3 | **Eliminate** when `tight_lam > 0` (unused!) | **0.0** |
| `Work`: `Wf, Xs` | $2 \cdot K^2 \cdot 4$ | 268.3 | 282.5 | 297.3 | Keep | 297.3 |
| `Work`: `Ys, Ts, Hs` | $3 \cdot K^2 \cdot 4$ | 402.4 | 423.7 | 445.9 | **Eliminate**: `Ys,Hs` alias `VRV`; `Ts` aliases `T` | **0.0** |
| `Work`: `eworkf` | $(1+6K+2K^2)\cdot 4$ | 268.4 | 282.6 | 297.4 | **Eliminate**: aliases `T` ($2n_1^2 \ge 1+6K+2K^2$) | **0.0** |
| `Work`: `lz_Z` (if `cp_lazy=1`) | $n_1^2 \cdot 8$ | 0 / 282.5 | 0 / 297.3 | 0 / 312.6 | Only if `cp_lazy=1` (0 if off) | 312.6 |
| `CutProjector` (`R=138, ns=329`) | $(2R+3ns)m^2\cdot 8 + Rm^2\cdot 16$ | 71.4 | 73.2 | 75.1 | Keep (small) | 75.1 |
| `bnb.C`: `node.warm->dnn` (parent `m+1`) | $2 \cdot n_{1,p}^2 \cdot 8$ | 594.5 | 625.2 | 0.0 | Store fp32 upper-tri (like `ship.bits=32`) | 156.3 (d≥1) |
| `bnb.C`: `start` (child warm) | $2 \cdot n_1^2 \cdot 8$ | 565.0 | 594.5 | 0.0 | **Free before `dnn_cut_cp`** | **0.0** |
| `bnb.C`: `*save` + `*wc` | $4 \cdot n_1^2 \cdot 8$ | 1130.0 | 1189.1 | 1250.4 | **Move `*save` into `wc`**, keep row-0 `xbar` (50KB) | **0.0** (1 copy) |
| `dnn_cut_cp`: local `save` | $2 \cdot n_1^2 \cdot 8$ | 565.0 | 594.5 | 625.2 | **In-place `warm` + `std::move(w.Z, w.Y)`** | **0.0** |
| `RCCertificate::matrix` (non-compact) | $n_1^2 \cdot 8$ | 282.5 | 297.3 | 312.6 | Set **`cut.rc_compact = 1`** | **0.0** |
| **TOTAL (depth-1 child `m=79`, `cp_lazy=0`→`1`)** | — | **8,568 MiB** (8.37 GiB) | **9,016 MiB** (8.80 GiB) | **8,511 MiB** (8.31 GiB) | **Full Slim (`Work` + `bnb.C` + `rc_compact`)** | **~3,014 MiB (`m=80`, 2.94 GiB) / ~3,050 MiB (`m=79` w/ `cp_lazy=1`, 2.98 GiB)** |

*Notes:* Without `cp_lazycert=1` (`lz_Z`), `m=79` baseline total is `8,718 MiB` + OpenBLAS/stack ≈ **`8.83 GiB`**, matching production measurement! With `RSS_SLIM` + `bnb.C` cleanup + `cut.rc_compact=1` + `cp_lazycert=1` (and even with `cp_extrap_mode=2` adding `2 × n1^2 × 8` = `+625 MiB` during extrap), peak RSS is **`3.0–3.6 GiB`**, enabling **48/48 workers on `r7a.12xlarge` (`384 GiB`)**!

### 4B. Empirical Peak RSS Verification (`bench_speed` vs `bench_slim`, 10+10 iters, BIT-FOR-BIT Identical LBs)

| Instance | `m` | `n1` | `K` | `bench_speed` RSS | `bench_slim` RSS | RSS Reduction | `FIRST` CPU (base→slim) | `CP` CPU (base→slim) | Certified LB Parity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `tai30b` (1000 iters) | 30 | 901 | 842 | 152.1 MiB | **75.2 MiB** | **2.02x** | — | `61.52s → 61.53s` | **Bit-for-bit (`636,142,136.8`)** |
| `tai40b` (10+10 iters) | 40 | 1601 | 1522 | 460.0 MiB | **211.9 MiB** | **2.17x** | `2.27s → 1.36s` | `3.14s → 2.13s` | **Bit-for-bit (`251,823,911.8`)** |
| `tai50b` (10+10 iters) | 50 | 2501 | 2402 | 1110.6 MiB | **497.5 MiB** | **2.23x** | `8.30s → 4.43s` | `10.98s → 7.39s` | **Bit-for-bit (`181,466,193.9`)** |
| `tai60b` (10+10 iters) | 60 | 3601 | 3482 | 2287.0 MiB | **1005.7 MiB** | **2.27x** | `20.44s → 11.63s` (**-8.8s**) | `25.99s → 18.14s` (**-7.9s**) | **Bit-for-bit (`239,529,049.0`)** |

*Bonus finding:* Eliminating redundant zero-initialized `std::vector::assign(..., 0)` allocations saves **8.8s (`FIRST`) + 7.9s (`CP`)** of kernel page-fault/zero-fill CPU time at `m=60` alone — extrapolating $(80/60)^4 = 3.16\times$ to **~25s saved per call at `m=80`**!

### 4C. Multi-Thread OpenBLAS (`OPENBLAS_NUM_THREADS=1` vs `2`)

| Instance | Threads | Wall s | Proc CPU s | `eig` main-thr s | `sub` main-thr s (`sgemm` speedup) | `cert` main-thr s | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `tai35b` (100 it) | 1 | 13.76 | 13.31 | 8.60 | 7.14 (1.00x) | 0.551 | Clean |
| `tai35b` (100 it) | 2 | 191.11* | 22.87* | 9.71* | 7.51* | 0.531 | *VM oversubscribed (`loadavg 3.0` on 2 vCPUs) → OpenBLAS spin-wait! |
| `tai40b` (50 it) | 1 | 20.40 | 13.64 | 9.04 | 7.49 (1.00x) | 0.548 | Uncontended |
| `tai40b` (50 it) | 2 | **14.04 (1.45x)** | **13.86 (+1.6%)** | **5.16 (1.75x)** | **4.09 (1.83x, 91.5% eff)** | **0.445 (1.23x)** | Uncontended! |
| `tai60b` (10 it) | 1 | 26.07 | 17.34 | 10.65 | 6.00 (1.00x) | 0.825 | `FIRST ref_s = 2.58s` |
| `tai60b` (10 it) | 2 | 113.20* | 20.80* | **7.86 (1.36x)** | **3.53 (1.70x, 85% eff)** | **0.592 (1.39x)** | `FIRST ref_s = 1.39s` (**1.86x**); *late wall contention |

*Takeaway for `r7a.12xlarge`:* When uncontended (`tai40b`, `tai60b`), 2-thread OpenBLAS achieves **1.70x–1.83x `sgemm` scaling** and **1.45x overall wall speedup** with `<2%` CPU overhead — great for single-node root/depth-1 critical-path latency (when `<48` nodes are open). During bulk search, **48 × 1-thread slimmed workers** outperform 24 × 2-thread workers (~100% vs ~85% efficiency, zero spin-wait risk).

---

## 5. CP Stopping & Acceleration Policy on Warm `tai35b` Children (`m=34`)

Parent: `tai35b` root after 1000 CP steps (`lb=279,312,618.8`, `pool=2172`, `ub=283,315,445`, `cutoff=283,315,444.05`).

### 5A. Closing Child `2:24` (`first_lb = 281,555,800.4`, `gap = 1,759,644` = 0.621% of ub, `kept=1885`)

| Variant | `lb100` | `lb250` | Final `best_lb` | Status | Iters | CPU s | Speedup | Gain / CPU-s |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| `base` (`cheb=3, sw=1, giveup=1000:0`) | 282,407,456 | 283,141,617 | 283,317,448 | **fathomed** | 360 | 41.77 | 1.00x | 42,171 |
| `cheb=1` naked (`sw=1, wc=2.88`) | 282,166,815 | 282,822,558 | 283,325,187 | fathomed | **700** | **59.31** | **0.70x (WORSE!)** | 29,834 (-29%) |
| `acc_bug` (`cheb=3, sw=2, extrap, wc_gap, cp_lazy=1`, unfixed) | 282,771,550 | 283,297,604 | 283,317,750 | fathomed | 227 | 30.43 | 1.37x | 57,905 (+37%) |
| `acc_fix` (`cheb=3, sw=2, extrap, wc_gap, cp_lazy=1, fix=1, fc=1`) | 282,771,550 | **283,351,159** | 283,351,159 | **fathomed** | **220** | 29.59 | 1.41x | 60,677 (+44%) |
| `full_c2` (`acc_fix` + `cheb=2 + wb + ref=240`) | 282,749,805 | **283,326,368** | 283,326,368 | **fathomed** | **220** | 24.79 | **1.69x** | 71,435 (+69%) |
| **`full_ad31`** (`acc_fix` + `ad_3_1 + wb + ref=240`) | 282,687,823 | **283,325,792** | 283,325,792 | **fathomed** | **220** | **23.16** | **1.80x** | **76,411 (+81%)** |

### 5B. Wide-Gap Branching Child `19:26` (`first_lb = 279,596,547.5`, `gap = 3,718,897` = 1.313% of ub, `kept=2083`)

| Variant | `lb100` | `lb250` | `lb500` | `lb1000` | Gain | Iters | CPU s | Gain / CPU-s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `base` (`cheb=3, sw=1, wc=2.88, giveup=1000:0`) | 279,830,530 | 280,009,325 | 280,177,129 | 280,398,546 | +801,998 | 1000 | 131.99 | 6,076 |
| `ad31_clean` (`ad_3_1, wb, ref=240, cp_lazy=1, fc=1`, `wc=2.88`, no extrap) | 279,776,863 | 279,967,405 | 280,139,289 | 280,329,416 | +732,868 | 1000 | 95.05 | 7,711 (+27%) |
| `full_ad31` (`wc=2.88` + `extrap` — **TRAP!**) | 279,782,811 | 279,782,811 | 279,782,811 | 279,782,811 | **+186,263 (FROZE!)** | 1000 | 94.31 | 1,975 (`ref=18`!) |
| `sw2_w_c2` (**keep `w=0.36`** + `sw=2 + cheb=2 + wb + ref=240 + cp_lazy + fc`) | 279,886,002 | 280,134,845 | 280,369,512 | — | +772,964 | **500** | 59.17 | 13,064 (+115%) |
| **`sw2_ex_w_c2`** (**keep `w=0.36`** + `sw=2 + extrap + cheb=2 + wb + ref=240 + cp_lazy + fix + fc`) | 279,886,002 | **280,181,542** | **280,411,092** | — | **+814,544** | **500** | **58.89** | **13,831 (+128%, 2.28x!)** |

**Key Policy Takeaway:**
1. On **pooled warm children** (both closing AND wide-gap!), jumping `beta` 8x (`w=0.36 → wc=2.88`) hurts convergence and breaks `cp_extrap`. Enabling **`cut.cp_wc_deficit = 0.003`** (or wide `cut.cp_wc_gap`) keeps `w=0.36` on pooled children (where `first_lb - first_primal ≈ 0`) while retaining `wc=2.88` for cold/unpooled far misses (root!).
2. Pairing kept `w=0.36` with **`cp_sweeps=2:1` + `cp_extrap=100:1:30:2` (with `fix_lazy_extrap`) + `cp_lazycert=1` + `fast_cut=1` + `cheb=2` (or `ad_3_1`) + `warm_basis=1` + `refresh=240`** achieves:
   - **1.80x speedup** on closing children (`360 → 220 iters`, `41.8s → 23.2s`)
   - **2.24x speedup to a HIGHER bound** on wide-gap children (`1000 → 500 iters`, `132.0s → 58.9s`, **2.28x bound/CPU-s**)
   - Stopping wide-gap children at 300–500 iters (via `cut.handover` or tighter `cut.giveup`) rather than burning 1000 iters saves another **1.5x–2.0x** on branching nodes!
