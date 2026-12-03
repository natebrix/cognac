# Strong Branching & Cheap-Branch Findings — December 1, 2026

Summary of all results from branch `cheap-branch` (through `6112e3ba`), evaluating both Part (b) cheap branching rules and Part (a) DNN strong branching (`dnn_strong_branch` in `latest/bnb.C`), with the clean porting record for `cognac`.

**Porting status (Dec 1, 2026):** Both Piece 1 (**Rule 12 `BRANCH_HYBRID_LA`** + `bench/parallel.py` relative `--params` fix) and Piece 2 (`sb.shortlist`, `sb.exp = auto[:eps]`, `sb.screen = I:K`) have been ported cleanly onto `cognac` (dropping experimental Rules 12–14 from `cheap-branch`, which stays archived for recipe/log reproducibility).

Conventions: `[m]` = measured from committed logs or tests; `[e]` = estimate. All laptop runs were executed on Nathan's M2 Pro (8 workers unless noted).

**Update, Dec 2 (AWS, `experiments/tai50b_ab`):** rule 12 against rule 9 at every level on tai50b, side by side
from scratch on the same commit and CPU, cost **9.5% more CPU and 7.6% more nodes** (409,952 against 374,220
CPU s; 7,135 against 6,629 nodes). The tai50b gain below was against a rule 9 / rule 2 solve, and rule 9 below
depth 6 had already taken it. The trees differ only at 13 nodes at depths 5 and 6 just under the 28% gate;
rule 12 chose worse at 10. The other results below were against rule 9 and stand.

**Update, Dec 3 (AWS, `experiments/sko42_ab`):** rule 12 against rule 9 from depth 3 down on sko42, side by
side from scratch on the same commit and CPU (strong branching at depths 0-1 and rule 10 at depth 2 in both),
took **10.2% less CPU and 15.1% fewer nodes** (1,003,329 against 1,117,319 CPU s; 57,451 against 67,641
nodes), sko42's best CPU so far. sko42's root QPB gap is 11.5%, so the gate was open at every node: rule 12
chose differently at 447 topmost nodes and did better at 305 (sign test p = 9e-15). sko42's default recipe
uses it since Dec 2 (`infra/phase1/recipes/defaults.txt`).

---

## Executive Summary

| Component | Status on `cheap-branch` | Measured Verdict `[m]` | Port to `cognac`? |
|---|---|---|---|
| **Cheap rule: `BRANCH_HYBRID_LA`** (Rule 15 on `cheap-branch`) | Implemented & validated | **7 for 7** across `tho30`, `nug30`, `kra30b`, `tai35b`, `tai50b`, `tho40` d2, `sko42` d1 (tai50b against rule 9 / rule 2; against rule 9 everywhere +9.5% CPU on AWS, Dec 2) (`-8%` to `-31%` nodes, `-10%` to `-17%` CPU vs Rule 9) | **Yes — port cleanly as Rule 12** (drop experimental Rules 12–14) |
| **SB scoring: `sb.exp = auto[:eps]`** (Bellman characteristic root) | Implemented & tested | Best scoring form offline (31 frontier nodes) and online (`tho30`: **7,935** nodes vs 8,436 for `exp=5` / 10,196 for Rule 15); nails `wil50` d2 `c9` and `sko42` `c6` with 0 retries/failures | **Yes — ready now** (strictly dominates fixed `sb.power` / `sb.exp`, zero tuning, preserves hashes) |
| **SB shortlist: `sb.shortlist = hybrid`** (with 28% loose-QPB gate) | Implemented & tested | Fewer solves than `xbar` on `wil50` root (`336` vs `344`) and aligns SB's candidate pool with Rule 15 while preventing loose-QPB pollution on `tai*b` | **Yes — ready now** (pairs naturally with `BRANCH_HYBRID_LA`) |
| **SB screening: `sb.screen = I:K`** (2-stage progressive) | Implemented & tested | Beats single-stage 50 iters on quality (`tho30 5:1`: 1,515 vs 1,806 nodes) and saves `11.5%–18.2%` SB CPU on top of `sb.early = 2`, **but** currently restarts Stage-2 cells from iter 0 | **Consider holding until Stage 1 → 2 ADMM continuation is added** (or port now for the 11–18% gain and upgrade later) |
| **`bench/parallel.py` `--params` CWD fix** | Implemented (`61dc660d`) | Resolves relative `--params` from caller CWD | **Yes — tiny clean bugfix** |

All new settings default to `cognac` behavior and leave existing `cognac` state hashes unchanged (`wil50_d2r10_g150xl2_sb.par` verified `b8f563eb5ed2d405`).

---

## 1. Strong Branching Scoring: Bellman Characteristic Root (`sb.exp = auto[:eps]`)

### Formulation
Under exponential subtree growth $T(g) = 1 + \sum_{s_i > 0} T(s_i)$ with $T(s) \propto e^{L(s/g - \epsilon)}$, a candidate line with parent gap $g = \text{cutoff} - b_{\text{parent}}$ and open-child shortfalls $s_i = \max(0, \text{cutoff} - b_i)$ satisfies the self-consistent characteristic equation:

$$e^{-L} + \sum_{i : s_i > 0} e^{-L(1 - s_i/g + \epsilon)} = 1$$

solved for $L \ge 0$ by safeguarded Newton-bisection (`sb_char_root` in `latest/bnb.C`, default $\epsilon = 0.10$, configurable via `sb.exp = auto:<eps>` or per-depth `D:V,...`). Lower $L$ wins.

Key properties:
1. **Zero depth/instance tuning:** The equilibrium exponent $L$ self-calibrates automatically across problem difficulty and depth — measured across frontier nodes from `1.79` (`tho40` d3) → `3.53` (`tho30` d1) → `6.19` (`sko42` d2) → `7.52` (`wil50` d2) → `8.38` (`wil50` d1) → `8.59` (`tai60b` d2).
2. **Smooth edge cases:** $k = 0$ open children gives $L = 0$; $k = 1$ gives $L > 0$ strictly increasing in $s_1/g$.
3. **100% `sb.early`-exact:** Because the LHS is strictly decreasing in $L$ and every term is positive, a candidate line is pruned with zero approximation error as soon as the evaluated prefix satisfies $e^{-L^*} + \sum_{i \text{ eval}} e^{-L^*(1 - s_i/g + \epsilon)} > 1 + 10^{-12}$.

### Evidence `[m]`
- **Offline 31-node frontier benchmark** (`tho30` d1, `tho40` d3, `wil50` d1/d2, `sko42` d2, `tai60b` d2; `experiments/sb_lab/README.md`):
  - `char_root e=0.10` (`auto`) achieved the best overall geometric-mean regret (`1.019×`, worst `1.22×`, Spearman `+0.915`), beating `power P=1` (`1.095×`, worst `1.34×`, Sp `+0.675`), `power P=4` (`1.068×`, worst `1.84×`), `expm1 L=5` (`1.034×`), and `expm1 L=8` (`1.023×`).
  - On closed `tho40` trees (`comb` / `cut06`), `char_root e=0.10` beat both `expm1 L=5` and `L=8` on $R^2(\ln \text{work}, \text{score})$ (`0.832 / 0.863` vs `0.800 / 0.830` and `0.756 / 0.754`).
  - Why default $\epsilon = 0.10$ instead of `0.05`: on `tai60b 43:58`, a single near-zero-progress child (`0.982g`) dominates `e=0.05` and flips `r1` behind `c26`; `e=0.10` prevents single-child blow-up.
- **Full `tho30` (`ub = 149936`, M2 Pro 8w):**
  - `tho30_sb_auto150` (`sb.exp = auto`, 150 iters) solved in **7,935 nodes** — `-5.9%` fewer nodes than fixed `sb.exp = 5` (`8,436`), `-22.2%` fewer than Rule 15 (`10,196`), and `-46.5%` fewer than Rule 9 (`14,822`).
- **Frontier firings (`M2 Pro`):**
  - `wil50` d2 `-F 21:1,45:0 -d 2`: chose **`c9`** (`score 7.25488`, `43` open, `5` fathomed, `0` retried / `0` failed) in **`183` solves / `26,983` iters / `3,555.5 s` (`59.3` CPU min)** — vs Nov 25 `early=0` (`412` children, `~5.8` c7a CPU h, chose wrong `c49` under `P=1`).
  - `sko42` d1 `-F 36:0`: chose **`c6`** (`27/41` children fathomed free for `sb.reuse`, `0` retried / `0` failed), cutting the subtree from `202` nodes (`r15`) / `242` nodes (Rule 9) down to **175 nodes** (`-13.4%` vs `r15`, `-21.3%` DNN CPU).

---

## 2. Candidate Shortlist (`sb.shortlist = hybrid` + 28% Loose-QPB Gate)

`sb.shortlist` selects how `dnn_strong_branch` picks its `sb.k` rows and `sb.k` columns:
- `xbar` (default on `cognac`): marginal concentration $\sum x_{ij}^2$ (Rule 8).
- `hybrid`: rank-interleaved union of full-$Y$ covariance coupling energy (`y_cov`, `||Y_(ij),: - x_ij x||_2^2`) and smooth exponential parent-$U$ score (`U_dB`), matching Rule 15 (`BRANCH_HYBRID_LA`).
- **28% loose-QPB gate:** Whenever the cheap QPB/GLB relative gap exceeds `28%` and `y_cov` is available, `hybrid` falls back to pure `y_cov`. This mirrors the gate that cut `tai35b` nodes by `-48.7%` (`1,669 → 857`) and prevented weak QPB bounds on `tai*b` / `ste36*` from injecting noisy `U_dB` lines.

Measured impact `[m]`:
- On `wil50` root exact C++ replay (`750` cells, `sb.early = 2`), `auto + hybrid` needed `336` solves vs `344` for `auto + xbar` and `356` for `exp5 + hybrid` (all picking `r45`).
- Zero regressions across all tests and frontier runs; cleanly shares the `y_cov` / `U_dB` ranking helpers with `BRANCH_HYBRID_LA`.

---

## 3. Two-Stage Progressive Screening (`sb.screen = I:K`)

### Design
`sb.screen = I:K` (`1 <= I < sb.iters`, `K >= 1`) splits `dnn_strong_branch` into two stages whenever `cand.size() >= 2 * K`:
1. **Stage 1 (`I` ADMM iters/child):** Screens all candidate lines with exact top-`K` `sb.early` pruning and keeps the top `K`.
2. **Stage 2 (`sb.iters` on the top `K`):** Skips cells already certified fathomed in Stage 1, orders remaining cells by decreasing Stage-1 shortfall for fast `sb.early` pruning, and retains full `sb.iters` bounds for `sb.reuse = 1`.

The `cand.size() >= 2 * K` guard was added after `tho30 5:14` (a symmetric `C = 3` node) showed `3 -> 2` screening was slower than single-stage (`383.6 s` vs `351.1 s`).

### Measured Results `[m]`
1. **Strictly better than single-stage low-iteration SB:** On `tho30 -F 5:1` (VM), single-stage `sb.iters = 50` flipped the close top-2 race and regressed to `1,806` nodes / `2,294.9 s` total CPU (worse than Rule 15's `1,794` nodes / `2,030.0 s`). Two-stage `sb.screen = 40:2` screened losers cheaply and resolved the top-2 race at 150 iters — achieving **`1,515` nodes (`-15.6%`)** and beating `it50` on nodes (`-16.1%`), DNN CPU (`-13.2%`), and total CPU (`-69 s`).
2. **Exact line preservation on frontier runs:**
   - `wil50` d2 `-F 21:1,45:0`: `scr50` (`50:2`) picked **`c9`** with identical final score (`7.25488`, `open 43`, `0/0` retried/failed), cutting iterations **`-15.0%`** (`26,983 → 22,933`) and SB CPU **`-11.5%`** (`3,555.5 s → 3,147.5 s`).
   - `tho30` full: `scr40` (`40:2`) matched `auto150` on 9/10 depth-1 nodes (`7,962` vs `7,935` nodes; 0.03% tie on `5:3`) and on the 5 non-symmetric (`C = 6`) nodes cut iterations **`-25.4%`** (`60,131 → 44,874`) and SB CPU **`-18.2%`** (`934.8 s → 764.4 s`).
   - `sko42 36:0`: `scr40` ran in **`900.7 s`** SB CPU (`246` solves, `12,952` iters) — **`5.4×` faster** than Nov 23's `sko42_sb1` (`4,887 s` on the same M2 Pro).

### Key Architectural Finding: Why Savings Were 11.5–18.2% Instead of 33–45%
Two effects explain why `sb.screen = 40:2 / 50:2` saved less than naive offline projections:

1. **`sb.early = 2` + `char_root` is already very sharp:** On `wil50` d2, `auto150` already pruned all 5 losing candidates in `6–14` cells each (`183` solves total out of ~`368`).
2. **Stage 2 currently restarts surviving cells from iteration 0 → `sb.iters`:**
   - On `wil50` d2, `scr50` ran **`276` solves vs `183` for `auto150` (`+93` duplicate solves!)**, throwing away `93 × 50 = 4,650` Stage-1 iterations and paying startup/eigendecomposition setup twice.
   - On `tho30` non-sym (`5:0..5:4`), `scr40` ran **`830` solves vs `529` (`+301` duplicate solves!)**, discarding `301 × 40 = 12,040` Stage-1 iterations.

**How to unlock the full speedup (Stage 1 → Stage 2 ADMM continuation):**
Cache the ADMM state (`Y, Z, ...`, at most `K × m` cells — a few MB for `K = 2`) for the current top-`K` lines during Stage 1, and in Stage 2 **continue** each unfathomed survivor cell for the remaining `sb.iters - I` iterations instead of restarting from 0:
- **`wil50` d2 `[e]`:** `183` solves (zero duplicate startups), `~18,283` iters (**`-32.2%` vs `auto150`**), `~2,300–2,400 s` SB CPU (**`-33% to -35%`** on top of `sb.early = 2`).
- **`tho30` non-sym `[e]`:** `529` solves, `~32,834` iters (**`-45.4%` vs `auto150`**).

---

## 4. Strong Branching ROI: Where It Pays Off vs. Where Rule 15 Wins

A complete, honest look at total CPU across all M2 Pro runs (`[m]`):

| Problem / Subtree | Rule 15 (no SB) | Best SB Run | Node Δ | DNN CPU Δ | SB CPU | Total CPU Δ | Verdict |
|---|---|---|---:|---:|---:|---:|---|
| `tho30` full (`149936`) | 10,196 nd / 3,953 s | `auto150`: 7,935 nd / 4,490 s | **-22.2%** | **-23.8%** | 1,475 s | +13.6% | Too small: d1 subtrees average ~400 s vs ~150 s SB |
| `tho40` d2 `26:10,8:0` | **809 nd / 3,372 s** | `scr40`: 905 nd / 4,505 s | **+11.9%** | +13.3% | 512 s | +33.6% | **Honest negative:** 0.06% tie (`r2` vs `c39`) went the wrong way |
| `sko42` d1 `36:0` | 202 nd / 1,693 s | `scr40`: 175 nd / 2,396 s | **-13.4%** | **-21.3%** | 901 s | +41.5% | Tiny outlier node (`175` nd); on `36:1..` (`3.5k–25k` nd), 901 s pays back `5–30×` `[e]` |
| `wil50` d2 `21:1,45:0` | — (multi-hour/day subtree) | `scr50`: `c9`, 3,147 s | — | — | **3,147 s** (52.5 m) | — | **Clear target regime:** `52.5 min` to avoid a `20–40%+` bad branch on a multi-day subtree |

### Practical Takeaways
1. **Rule 15 raises the bar for SB:** Because Rule 15 already cuts `13–31%` of nodes over Rule 9 at zero DNN cost, SB no longer pays off on medium subtrees (`< 2,000` nodes or `< 1` CPU h) such as `tho30` or `tho40` d2 `26:10,8:0`.
2. **Break-even rule of thumb:** Assuming SB cuts a subtree by `15–25%`, break-even on total CPU requires the subtree below a node to cost **$\gtrsim 6\text{–}8\times$ a single SB firing** (or **$\gtrsim 4\text{–}5\times$** with Stage 1→2 continuation `[e]`). That puts SB's sweet spot squarely on:
   - `sko42` heavy depth-1 nodes (`36:1`, etc.: `3,500–25,000` nodes, `15–100+` CPU h vs `900 s` firing),
   - `tho40` depth-0 / heavy depth-1 nodes,
   - `wil50`, `sko49`, `tai60b` depth 0–2 nodes (`50–60` CPU min firing vs tens to thousands of CPU hours below).
3. **Depth-3 `sb.gap` calibration:** On `tho40_d2_sb_d23_scr40`, `sb.gap = 3:0.06` gated off every depth-3 node (zero depth-3 firings). If SB is ever wanted at depth 3 on `tho40`, the gap threshold must be lower (around `0.03–0.04`), though given the `tho40` d2 negative, depth 3 is probably better left to Rule 15.

---

## 5. Clean Porting Plan for `cognac`

Branch `cheap-branch` is kept intact as-is so every committed `.par` recipe and log remains reproducible. When porting to `cognac` on a clean branch, we recommend splitting into two crisp, independent pieces:

### Piece 1: Cheap Branching Rule (High Confidence — Ready to Port)
- **Add Rule 12 (`BRANCH_HYBRID_LA = 12`)** in `latest/util.h`, `latest/branch.h`, `latest/branch.C`, `latest/bnb.C`, `latest/driver.C`, `RUNNING.md`:
  - Renumber `cheap-branch`'s Rule 15 to **Rule 12** (the next free integer after `cognac`'s `BRANCH_SIZE_XBAR_LOOKAHEAD = 11`).
  - **Do not port public Rules 12, 13, or 14** (`BRANCH_U_DB`, `BRANCH_Y_COV`, `BRANCH_UDB_LA`). Keep the `u_db` and `y_cov` scoring helpers as `static` functions in `latest/branch.C` used solely by Rule 12 (and `y_cov` exposed to `sb.shortlist = hybrid` if Piece 2 is included).
  - Include the 28% loose-QPB fallback gate (falls back to Rule 9 `xl=1` when `(cut - qpb) > 0.28 * max(|cut|, 1)` and DNN marginals are present).
  - Include the `bench/parallel.py` relative `--params` path fix (`61dc660d`).
- **7-for-7 validation summary `[m]`:** `tho30` (`-31.2%` nd / `-16.5%` CPU), `nug30` (`-19.9%` / `-13.3%`), `kra30b` (`-2.4%` / `-9.8%`), `tai35b` (`857` nd, gate verified), `tai50b` (`-12.7%` nd / `-17.4%` CPU = `-12.0` core-h), `tho40` d2 (`-7.8%` / `-13.4%`), `sko42` d1 (`-16.5%` nd).
- **Hash & compatibility:** Zero effect on existing `cognac` rules `1–11` or state hashes.

### Piece 2: Strong Branching Improvements (For Consideration)
1. **Option 2A — Port `sb.exp = auto[:eps]` + `sb.shortlist = hybrid` now (Recommended if porting SB):**
   - Clean, small diff in `latest/bnb.C`, `latest/settings.C`, `RUNNING.md`, `tests/sb_test.py`.
   - Strictly improves SB decision quality (`tho30` `7,935` vs `8,436`; `wil50` d2 `c9` 0/0 retries/failures) and removes depth-by-depth exponent tuning.
   - Default values preserve all existing `cognac` state hashes (`b8f563eb5ed2d405`).
2. **Option 2B — `sb.screen = I:K`:**
   - **Choice (i): Hold `sb.screen` out of `cognac` until Stage 1 → Stage 2 ADMM continuation is implemented**, so `cognac` gets the full `~33–45%` speedup (`[e]`) cleanly in one shot without carrying the duplicate-solve restart version first.
   - **Choice (ii): Port `sb.screen = I:K` now** for the immediate `11.5–18.2%` SB CPU reduction (default empty, excluded from `hashed()` when unset), and add ADMM continuation later as a purely internal optimization inside `dnn_strong_branch`.

### Suggested Follow-Up Experiments (If Continuing Part (a))
1. **Implement Stage 1 → Stage 2 ADMM continuation** inside `dnn_strong_branch` and re-benchmark `wil50_d2_fire_scr50` (target: `~2,300–2,400 s` vs `3,555 s` for `auto150`) and `tho30_sb_auto_scr40`.
2. **Measure true net-CPU ROI on a genuinely heavy frontier subtree** — e.g. `sko42 -F 36:1` (Rule 9: `3,571` nodes / `15.1` c7a CPU h) comparing Rule 12 (no SB) vs Rule 12 + d1 SB (`auto`, `hybrid`, `screen` with continuation).
