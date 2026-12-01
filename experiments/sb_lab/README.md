# Strong Branching Lab (`sb.exp = auto` + `sb.screen = I:K`)

Investigation on branch `cheap-branch` (Part (a)): scoring forms and 2-stage progressive screening for DNN strong branching (`latest/bnb.C`). `[m]` = measured, `[e]` = estimate.

## Features Implemented (`latest/bnb.C`, `latest/settings.C`)

1. **Bellman Characteristic Root (`sb.exp = auto` or `auto:<eps>`, default `eps = 0.10`):**
   - Self-consistent with exponential subtree growth $T(g) = 1 + \sum_{s_i > 0} T(s_i)$ where $T(s) = e^{L(s/g - \epsilon)}$: solves
     $$e^{-L} + \sum_{i : s_i > 0} e^{-L(1 - s_i / g + \epsilon)} = 1$$
     for $L \ge 0$ (lowest $L$ wins). Handles $k = 0$ ($L = 0$) and $k = 1$ ($L > 0$, strictly increasing in $s_1/g$) smoothly with zero depth tuning.
   - **100% `sb.early`-exact:** since the LHS is strictly decreasing in $L$ and every term is positive, a candidate line is pruned immediately once $e^{-L^*} + \sum_{i \text{ eval}} e^{-L^*(1 - s_i/g + \epsilon)} > 1$.
2. **Two-Stage Progressive Screening (`sb.screen = I:K`, `1 <= I < sb.iters`, `K >= 1`):**
   - Fires automatically when `cand.size() >= 2 * K` (skipping degenerate small symmetric shortlists like `3 -> 2` where single-stage is faster).
   - **Stage 1 (`I` ADMM iterations/child):** screens all candidate lines with exact top-`K` `sb.early` pruning and keeps the top `K`.
   - **Stage 2 (`sb.iters` on the top `K`):** skips any child already certified fathomed in Stage 1, orders remaining cells by decreasing Stage-1 shortfall for fast `sb.early` cutoff, and preserves full `sb.iters` certified bounds for `sb.reuse = 1`.
3. **Loose-QPB Gate on `sb.shortlist = hybrid`:**
   - Matches Rule 15's 28% loose-bound gate (`latest/branch.C`): when QPB relative gap exceeds `28%` and `ycov` is available, `sb.shortlist = hybrid` falls back to pure `ycov` so noisy QPB bounds on `tai*b` / `ste36*` do not pollute the shortlist.

## Offline & C++ Replay Results `[m]`

### 1. Scoring Forms Across 31 Frontier Nodes (`tho30` d1, `tho40` d3, `wil50` d1/d2, `sko42` d2, `tai60b` d2)

| Form | `tho30` | `tho40` | `w50` d2 | `s42` d2 | `w50` d1 | `t60` d2 | GeoAll | Worst | Mean Sp | `tho30+40` CPU Sp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `power P=1` | 1.000× | 1.000× | 1.137× | 1.127× | 1.108× | 1.000× | 1.095× | 1.34× | +0.675 | +0.742 |
| `power P=4` | 1.165× | 1.226× | 1.000× | 1.000× | 1.108× | 1.168× | 1.068× | 1.84× | +0.862 | +0.663 |
| `expm1 L=5` | 1.000× | 1.000× | 1.000× | 1.006× | 1.108× | 1.168× | 1.034× | 1.26× | +0.869 | +0.730 |
| `expm1 L=8` | 1.000× | 1.000× | 1.000× | 1.000× | 1.069× | 1.168× | 1.023× | 1.23× | +0.893 | +0.702 |
| **`char_root e=0.10` (`auto`)** | **1.000×** | **1.000×** | **1.000×** | **1.006×** | **1.050×** | **1.168×** | **1.019×** | **1.22×** | **+0.915** | **+0.810** |
| **`char_root e=0.05`** | **1.000×** | **1.000×** | **1.000×** | **1.000×** | **1.007×** | **1.168×** | **1.007×** | **1.17×** | **+0.925** | **+0.813** |

- Equilibrium $L$ automatically spans `1.79` (`tho40` d3) → `3.53` (`tho30` d1) → `6.19` (`sko42` d2) → `7.52` (`wil50` d2) → `8.38` (`wil50` d1) → `8.59` (`tai60b` d2).
- Real closed trees (`tho40` `comb`/`cut06`): `char_root e=0.10` beats both `expm1 L=5` and `L=8` on `R²(ln work, score)` (`0.832/0.863` vs `0.800/0.830` and `0.756/0.754`).
- Caveat: at `e=0.05`, `tai60b 43:58`'s single `0.982g` child pushes `r1` behind `c26`; `e=0.10` (default) avoids this cleanly.

### 2. Two-Stage Screening (`sb.screen = I:K`) on `warm_tho30` Trajectories (3 d1 nodes × 8 lines, exact subtree truth)

| Config | Solves | ADMM CPU | Rel CPU | Node Regret | CPU Regret | Picks |
|---|---:|---:|---:|---:|---:|---|
| `P=1 cap=150 e=0` | 649 | 2,200 s | 100.0% | 1.000× | 1.017× | `c9 c9 c9` |
| `exp5 cap=150 e=1` | 455 | 1,457 s | 66.2% | 1.000× | 1.017× | `c9 c9 c9` |
| `auto cap=150 e=1` | 458 | 1,463 s | 66.5% | 1.011× | 1.009× | `c29 c9 c29` |
| **`auto scr 30:2 e=1`** | 639 | **916 s** | **41.6%** | **1.011×** | **1.009×** | `c29 c9 c29` |
| **`auto scr 40:2 e=1`** | 628 | **1,025 s** | **46.6%** | **1.011×** | **1.009×** | `c29 c9 c29` |
| **`auto scr 50:2 e=1`** | 631 | **1,145 s** | **52.0%** | **1.011×** | **1.009×** | `c29 c9 c29` |
| `auto cap=50 e=1` | 447 | 651 s | 29.6% | 1.022× | 1.007× | `c29 c29 c29` |

### 3. Live C++ `latest/bnbdrv` Frontier Checks `[m]`

- **`wil50` root exact C++ replay (`750` cells, `-d 0`, `ub = 48818`):**
  - `p8_xbar_e2`: `194 / 750` (`25.9%`), `r45`
  - `exp5_hyb_e2`: `356 / 750` (`47.5%`), `r45`
  - `auto_xbar_e2`: `344 / 750` (`45.9%`), `r45`
  - `auto_hyb_e2`: `336 / 750` (`44.8%`), `r45`
- **`tho30` depth-1 non-symmetric `5:0` (`C = 6` lines, `165` possible solves, `sb.early = 2`, `hybrid`):**
  - `auto_hyb_150`: `> 600 s` (still running at 10 min)
  - **`auto_scr40_2`**: **`408.6 s`** (`150` solves, `7,462` iters), chose `c9` (`open = 9`, 20/29 fathomed for `sb.reuse`)
  - **`auto_it50`**: **`275.5 s`** (`117` solves, `4,766` iters), chose `c9` (`open = 13`, 16/29 fathomed)
- **`tho30` depth-1 symmetric `5:14` (`C = 3` lines, `51` possible solves):**
  - `auto_hyb_150`: `351.1 s` (`48` solves, `6,526` iters), chose `r18` (`open = 13`)
  - `auto_it50`: `149.3 s` (`51` solves, `2,540` iters), chose `r18` (`open = 19`)
  - Pre-guard `auto_scr30_2` (`3 -> 2`): `383.6 s` (`81` solves) — motivated the `cand.size() >= 2 * K` guard in `latest/bnb.C`.

### 4. End-to-End Complete Hard Subtree Comparisons on `tho30` (2-core VM, `ub = 149936`) `[m]`

#### `tho30 -F 5:0` (small non-symmetric subtree, `710` nodes under Rule 15)

| Arm | Nodes | DNN CPU | SB Solves / Iters / CPU | Total CPU |
|---|---:|---:|---:|---:|
| `r15` (Rule 15 control, no SB) | 710 | 941.6 s | — | **949.1 s** |
| `auto_scr40` (d1 SB, `40:2 -> 150`, `reuse = 1`) | **656** (`-7.6%`) | **847.7 s** (`-10.0%`) | 150 / 7,462 / 401.1 s | 1,255.7 s |
| `auto_it50` (d1 SB, single-stage `50`, `reuse = 1`) | 660 (`-7.0%`) | 868.1 s (`-7.8%`) | 117 / 4,766 / 256.2 s | 1,132.2 s |

#### `tho30 -F 5:1` (larger non-symmetric subtree, `1,794` nodes under Rule 15)

| Arm | Nodes | DNN CPU | SB Nodes / Iters / CPU | Total CPU |
|---|---:|---:|---:|---:|
| `r15` (Rule 15 control, no SB) | 1,794 | 2,011.9 s | — | **2,030.0 s** |
| **`auto_scr40` (d1 SB, `40:2 -> 150`, `reuse = 1`)** | **1,515** (`-15.6%`) | **1,743.0 s** (`-13.4%`) | `1` / `8,592` / `467.5 s` | **2,225.8 s** |
| `auto_it50` (d1 SB, single-stage `50`, `reuse = 1`) | 1,806 (`+0.7%`) | 2,008.9 s (`-0.1%`) | `1` / `4,881` / `267.5 s` | 2,294.9 s |
| `auto_d12_scr40` (d1–2 SB, `gap 2:0.06`, `40:2`) | **1,315** (`-26.7%`) | **1,509.5 s** (`-25.0%`) | `6` / `35,361` / `1,615.4 s` | 3,138.7 s |

**Takeaway:** On `5:1`, single-stage `50` iters (`auto_it50`) flipped the close top-2 line race and regressed to `1,806` nodes / `2,294.9 s` total CPU, whereas 2-stage `sb.screen = 40:2` screened out losers cheaply and resolved the top-2 race at full 150 iters — beating `auto_it50` on nodes (`-16.1%`), DNN CPU (`-13.2%`), and total CPU (`-69 s`), while cutting SB cost by ~`1.5–2×` vs single-stage 150 iters. Break-even for net total CPU occurs when the subtree below a node costs $\gtrsim 6\text{–}8\times$ a single firing (larger `tho30` subtrees, `tho40` d1–2, `sko42` d1, `wil50`/`sko49` d1–2).

## Laptop Runner

```sh
./experiments/sb_lab/run_laptop.sh --list
./experiments/sb_lab/run_laptop.sh tho30_sb_auto_scr40 tho30_sb_auto_it50 tho30_sb_auto_d12_scr40
./experiments/sb_lab/run_laptop.sh tho40_d2_r15 tho40_d2_sb_scr40
./experiments/sb_lab/run_laptop.sh wil50_d2_fire_scr50 wil50_d2_fire_auto150
```

## 5. Measured M2 Pro Hard-Instance Runs (8 workers, `6112e3ba`) `[m]`

All logs and `.sb.txt` traces live in `experiments/sb_lab/logs/`.

| Instance / Subtree | Run | Nodes | DNN CPU | SB Solves / Iters / CPU | Total CPU | Wall | Choice / Notes |
|---|---|---:|---:|---|---:|---:|---|
| `wil50` d2 `-F 21:1,45:0 -d 2` | `wil50_d2_fire_auto150` | 1 | 29.7 s | `183` / `26,983` / **3,555.5 s** | 3,794.8 s | — | `c9` (`7.25488`, open `43`), `0/0` retried/failed |
| `wil50` d2 `-F 21:1,45:0 -d 2` | `wil50_d2_fire_scr50` (`50:2`) | 1 | 29.1 s | `276` / **22,933** (`-15.0%`) / **3,147.5 s** (`-11.5%`) | 3,391.8 s | — | `c9` (exact match), `+93` duplicate Stage-2 solves |
| `sko42` d1 `-F 36:0` | `sko42_36_0_r15` | 202 | 918.7 s | — | **1,692.5 s** | 361.5 s | `-16.5%` nodes vs Rule 9 (`242`) |
| `sko42` d1 `-F 36:0` | `sko42_36_0_sb_scr40` (`40:2`) | **175** (`-13.4%`) | **722.6 s** (`-21.3%`) | `246` / `12,952` / **900.7 s** | 2,395.6 s | 1,081.2 s | `c6` (`27/41` fathomed free); `5.4×` faster SB than Nov 23 (`4,887 s`) |
| `tho40` d2 `-F 26:10,8:0` | `tho40_d2_r15` | **809** | **1,862.5 s** | — | **3,371.8 s** | 597.7 s | `-7.8%` nodes, `-13.4%` CPU vs Nov 16 R9 (`877` / `3,894 s`) |
| `tho40` d2 `-F 26:10,8:0` | `tho40_d2_sb_scr40` (`40:2`) | 905 (`+11.9%`) | 2,110.0 s | `228` / `12,864` / 512.2 s | 4,505.3 s | 1,134.1 s | Regression: `r2` (`5.0542`) vs `c39` (`>5.0573`, 0.06% tie) |
| `tho40` d2 `-F 26:10,8:0` | `tho40_d2_sb_d23_scr40` (`40:2`) | 905 | 2,019.1 s | `228` / `12,864` / 500.5 s | 4,315.5 s | 1,050.0 s | Identical tree (`sb.gap = 3:0.06` gated off all d3 nodes) |
| `tho30` full (`149936`) | `tho30_sb_auto150` (`auto`, 150) | **7,935** | **2,980.6 s** | `782` / `95,163` / 1,475.3 s | 4,490.2 s | 722.0 s | New lowest node count (`-5.9%` vs `exp=5`'s `8,436`, `-22.2%` vs R15) |
| `tho30` full (`149936`) | `tho30_sb_auto_scr40` (`auto`, `40:2`) | 7,962 | 3,242.1 s | `1,083` / **79,906** (`-16.0%`) / **1,339.7 s** (`-9.2%`) | 4,618.5 s | 769.9 s | On non-sym `5:0..4`: `-25.4%` iters, `-18.2%` SB CPU (`+301` duplicate Stage-2 solves) |

See [`docs/strong_branching_findings.md`](../../docs/strong_branching_findings.md) for full analysis, the Stage 1 → Stage 2 ADMM continuation opportunity, and the clean porting plan to `cognac`.

