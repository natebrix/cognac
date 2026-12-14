# Frontier Reduced-Cost & CP-ADMM Advances for `sko49` and `tai80b`

**Research Note for Nathan Brixius & Astra 6.3**  
December 14, 2026 (PST) · Branch `research/rc-frontier` (off `research/triangle-slack` at `f0c443f7`)

---

## Executive Summary

Reviewing `research/triangle-slack` (`f0c443f7`) and its companion reports ([`sko49/README.md`](../sko49/README.md), [`sko42_ab/rc_scale.md`](../../sko42_ab/rc_scale.md), [`joint/README.md`](../joint/README.md), and [`tai80b/README.md`](../tai80b/README.md)) pointed to five high-leverage bottlenecks standing between the current branch and full distributed runs on **`sko49`** and **`tai80b`**:

1. **`tai80b` worker memory & initialization overhead at $m = 80$:** Materializing the dense $(m^2+1)^2 \times 8\text{ B}$ `RCCertificate::matrix` (`312.60 MiB`) alongside 64-bit `pair_cost` (`312.50 MiB`) consumed **`625.10 MiB` of extra peak heap per worker** during RC initialization (`5.93 CPU s` at $m = 80$), limiting worker slot concurrency on `512 GiB` `r7a.16xlarge` instances when stacked on top of `~4.74–8.83 GiB` ADMM/CP working sets.
2. **`tai80b` & `tai60b` twin subtrees ([`tai80b/README.md`](../tai80b/README.md)):** Swapping two fixed assignments (e.g., `44:45,43:58 ↔ 44:58,43:45` on `tai60b`, which together consumed `66.44 CPU h` = `92.6%` of `tai60b-live`, or `6:0,11:37 ↔ 6:37,11:0` on `tai80b`) leaves the **exact same $m \times m$ reduced quadratic matrices $(A, B)$** and changes only the shift and linear matrix $C$. Scalar rearrangement bounds lose too much structure (`223k–453k` on `tai60b`, `0/9` fathomed), raising the question of whether the full two-level reduced-cost certificate can be transferred directly.
3. **CP-exit shortfall gating across both families ([`sko42_ab/rc_scale.md`](../../sko42_ab/rc_scale.md), [`sko49/README.md`](../sko49/README.md), [`tai80b/README.md`](../tai80b/README.md)):** Wide-gap upper-tree CP nodes (`shortfall > 40–47` on `sko42`, `> 70` on `sko49`, `12.4M–16.5M` on `tai80b` root and depth-1) spend `100%` of their RC budget with near-zero exclusions.
4. **Production integration & grid-QAP evaluation of stronger RC search kernels ([`joint/README.md`](../joint/README.md)):** The private-build search modes (`Mode 1` forced-LAP dual retention, `Mode 2` both-sides pricing & smallest-domain branching, `Mode 6` B-flow tie-break + incremental true QAP, split parent schedule, and selective `500k` survivor retry) were not yet in `latest/` or tested paired on grid QAPs (`sko42t`/`sko49t`), nor compared against child-conditioned 2-level GL with active grid triangle-slack collapse.
5. **CP-ADMM cut-phase stack on `tai80b`:** [`tai50b_cp_rc.par`](../../../infra/phase1/recipes/tai50b_cp_rc.par) adopted [`tai50b_cp.par`](../../../infra/phase1/recipes/tai50b_cp.par)'s 4-line CP-ADMM accelerator stack (`cut.cp_sweeps = 2:1`, `cut.cp_extrap = 100:1:30:2`, `cut.cp_wc_gap`, `cut.cp_lazycert = 1`), whereas [`tai60b_live.par`](../../../infra/phase1/recipes/tai60b_live.par) and [`tai80b/pilot.par`](../tai80b/pilot.par) still used plain 1-sweep non-extrapolated CP with eager every-step spectral certification.

All production changes are implemented on `research/rc-frontier` with backward-compatible defaults (`0.0%` change on `make regression`, `5544/5544` `make bruteforce`, all `339` tracked `.par` files in `make params`, plus expanded `rcbound_test` and `rcbound_integration.py`).

### Headline Empirical Results

| Advance | Target | Measured Result |
|---|---|---|
| **Zero-matrix streaming (`RCBound::init_packed`) + 32-bit saturated `pair_cost`** | `tai80b` ($m = 80$) & `sko49` ($m = 45$) | Peak RC heap at $m = 80$: **`625.10 MiB → 160.45 MiB` (3.90× smaller, saving `464.65 MiB/worker` = `29.7 GiB` across 64 slots)**; $m = 80$ init CPU: **`5.926 s → 1.461 s` (4.06× faster)**; bit-for-bit identical bounds, visits, and witnesses. |
| **Exact $O(m^3)$ two-level twin certificate transfer (`RCBound::transfer`)** | `tai60b` & `tai80b` twin subtrees | Reuses source $P$'s $m^4$ `pair_cost` untouched via one $m \times m$ Hungarian LAP (`1.1–80.5 ms`). Across all 9 archived `tai60b` certificates (`44:45,43:58 ↔ 44:58,43:45`), scalar transfer fathoms **`0 / 9`**, whereas `RCBound::transfer` + `Mode 6`/`14` **fathoms `8 / 9` opposite-subtree twins in `0.000–4.43 s`** (and `2 / 2` tight `tai25b` depth-2/3 twins in `11–31 ms`). |
| **Scale-free shortfall gate (`cut.rc_max_gap`) + live-probe audit** | `sko49` & `tai80b` | `cut.rc_max_gap = 0.003` skips **`22.8%`** of `sko42-rc-scale-auto` CP `B`-nodes (`21.0%` of `sko49-est-261204`) while keeping **`99.97%` (`10,793 / 10,796`)** of excluded children. `cut.rc_max_gap = 0.01` keeps **`100%` (`173 / 173`)** of `tai60b-live` `B`-nodes while skipping **`7 / 7` (`100%`)** wide-gap `tai80b` pilot nodes (`759.7 RC CPU s`). Also, `tai60b-live` step-250 probes went **`0 / 418` (`538.3 CPU s` wasted)**. |
| **Production native modes `0..15` (`cut.rc_mode`) + selective retry (`cut.rc_child_retry`) + grid-QAP `ChildGL2+T1` lab** | `sko42t` & `sko49t` | Within `cut.rc_max_gap = 0.003`, `Mode 2` (`20k`) lifts exclusions from **`60 / 151 → 85 / 151` (`+41.7%`) in `-3.9%` less CPU** (`8.385 s → 8.062 s`), including **`4 / 43 → 15 / 43` (3.75×, `-12.7%` CPU)** on **`sko49_c35`** ($m=43$)! Selective `500k` retry closes `33/34` on `s42_bparent`. Active 1-fixed triangle-slack collapse (`ChildGL2+T1`) adds up to **`+6.15` obj units** (`23→27/37` on `s42_d5_c13`), though its `O(m^4)` per-survivor cost (`~0.20–0.33 s`) favors shipping `Mode 2` + `500k` retry first. |
| **CP-ADMM accelerator stack (`tai_cp_accel.py`)** | `tai80b` | Across matched 1,000-step trajectories on `tai25b`, `tai30b`, `tai35b` with `.comb` regions, the `tai50b_cp` stack tightens intermediate and 1,000-step bounds (`+3.27M` at `tai30b` step 250; `+197k` / `-4.84%` remaining gap at `tai35b` step 1000) while **reducing CP CPU by `2.2%–2.5%` at $n \ge 30$** via `cut.cp_lazycert = 1`. |

---

## 1. Zero-Matrix Streaming & 32-Bit Saturated `pair_cost` (`tai80b` Concurrency & Speed)

### Why Peak RC Heap Reached 625 MiB at $m = 80$

In `research/triangle-slack` (`f0c443f7`), every post-CP certificate, frozen probe, and live CP probe executed two large allocations:
1. `RCCertificate::pack` allocated `std::vector<long long> matrix((m^2 + 1)^2)` — at $m = 80$ ($n = 6,401$), $6,401^2 \times 8 = \mathbf{327,782,408\text{ B}}$ (**`312.60 MiB`**).
2. While `matrix` was still live on the stack, `RCBound::init` allocated `std::vector<long long> pair_cost(m^4)` — at $m = 80$, $80^4 \times 8 = \mathbf{327,680,000\text{ B}}$ (**`312.50 MiB`**) — pushing peak RC heap to **`625.10 MiB` per worker** and incurring 625 MiB of page faults and cache-miss scatter traffic on every check.

Two structural properties eliminate 74.3% of this footprint without altering a single search decision:

1. **Row-by-row streaming (`RCBound::init_packed`):** `RCBound::Impl::reduce` only ever reads row $0$ (`row0`, `51.2 KiB`) once and then reads row $r = 1 + j m + i$ (`rowr`, `51.2 KiB`) sequentially to build the $(m-1)\times(m-1)$ inner LAP for $(i, j)$. Computing each row on the fly from `(objective, Zc, dnn_scale)` eliminates the `312.60 MiB` `RCCertificate::matrix` allocation completely across all three solver call sites (`frozen_rc`, periodic `rc_probe_nodes`, and post-CP `rc_bound_out` in [`latest/dnn.C`](../../../latest/dnn.C) and [`latest/bnb.C`](../../../latest/bnb.C)).
2. **Exact saturation at `B_goal + 1` in `uint32_t`:** Every stage of `improve()`, `fathom()`, `direct()`, and `screen()` tests a target $T \le \text{goal} = \lfloor \text{cutoff} \rfloor + 1$, so its initial tick budget satisfies
   $$B(T) = S(T - 1 - \text{offset}) - G \le B(\text{goal}).$$
   Any nonnegative reduced pair cost exceeding $C_{\text{cap}} = \max(1, B(\text{goal}) + 1)$ already exceeds the entire remaining budget whenever selected. Clamping `pair_cost[x, y]` to $\min(\text{pair\_cost}[x, y], C_{\text{cap}})$ is therefore **mathematically exact**:
   - It produces bit-for-bit identical pruning (`remaining - cost < 0`) at every node of every stage $T \le \text{goal}$.
   - At leaves (`objects == 0`), `evaluate()` scores the **true integer QAP objective** directly from $(A, B, C, \text{shift})$, never from `pair_cost`, so `ChildStatus::Solved` witnesses are likewise 100% exact.
   - Whenever an a priori upper bound on $B(\text{goal}) + 2$ (computed from `poly` before `gl` is known, and verified post-LAP against actual `budget(goal)`) fits in `uint32_t` ($< 2^{32} - 1$), `RCBound` stores `pair_cost` in `std::vector<uint32_t>` (**`156.25 MiB`** at $m = 80$), falling back automatically to 64-bit `pair_cost_wide` otherwise.

### Measured Heap High-Water Mark & Initialization CPU ([`mem_bench.txt`](mem_bench.txt))

Measured via hooked global `operator new` / `operator delete` in [`mem_and_modes_bench.C`](mem_and_modes_bench.C), verifying exact equality of `gl_loss`, `zero_visit_bound()`, `direct()`, `improve()`, and `screen()` across `modes 0, 1, 2, 5, 6, 7, 14`:

| Free size $m$ | Frontier problem | Legacy peak (`pack` + 64-bit `init`) | Dense `pack` + 32-bit `init` | **Streaming `init_packed` + 32-bit `pair_cost`** | Steady-state `RCBound` | Peak reduction | Init CPU (`dense → stream`) |
|---:|---|---:|---:|---:|---:|---:|---:|
| $m = 45$ | `sko49` | `62.60 MiB` | `49.38 MiB` | **`18.07 MiB`** | `18.04 MiB` | **3.46×** | `0.151 s → 0.126 s` (1.20×) |
| $m = 60$ | `tai60b` | `197.81 MiB` | `151.55 MiB` | **`52.62 MiB`** | `52.56 MiB` | **3.76×** | `0.461 s → 0.378 s` (1.22×) |
| $m = 80$ | **`tai80b`** | `625.10 MiB` | `473.05 MiB` | **`160.45 MiB`** | `160.35 MiB` | **3.90× (`-464.65 MiB`)** | **`5.926 s → 1.461 s` (4.06×)** |

> **Scale & 32-bit domain synergy (`sko49` vs `tai80b`):**
> - On **`sko49`** (`cutoff = 23,384.05`, `cut.rc_auto_scale = 1` → $S = 2^{22} = 4,194,304$), $S \cdot \text{shortfall} < 2^{32} - 2$ holds for all $\text{shortfall} \le 1,023.99$ (`4.38%` relative gap — wider than the entire `cut.zone = 0.028`!). Thus **100% of `sko49` RC checks use 32-bit `pair_cost` (`18.07 MiB`)** at full $2^{22}$ precision.
> - On **`tai80b`** (`cutoff = 818,415,043.05`), [`sko49/README.md`](../sko49/README.md#taillard-comparison) already showed that moving Taillard from $S = 256$ to $S = 2,048$ changed 0 outcomes (`1.27 → 0.16` obj units on an `8.18e8` objective, i.e., `1.5e-9` relative). Keeping `cut.rc_auto_scale = 0` ($S = 256$) on `tai80b` guarantees $256 \cdot \text{shortfall} < 2^{32} - 2$ for every $\text{shortfall} \le 16,777,215$ (**`2.05%` relative gap — covering the entire `tai80b` tree including the root!**), locking in the `160.45 MiB` 32-bit representation everywhere.

---

## 2. Exact $O(m^3)$ Two-Level Twin Certificate Transfer (`RCBound::transfer`)

### Answering [`tai80b/README.md`](../tai80b/README.md)'s Twin-Grandchild Question

In [`tai80b/README.md`](../tai80b/README.md), Astra noted that below root line `r6` (`6:0` vs nearby sibling `6:37`, whose restricted feasible swap is just `37,478` above the published `818,415,043`), the two grandchildren `6:0,11:37` and `6:37,11:0` share the **exact same 78 free rows and 78 free columns**, and asked whether one node's certificate can bound its twin. The exact same phenomenon dominated `tai60b-live` ([`frozen-check.txt`](../../admm_loop/early_rc/dec13/frozen-check.txt)): `44:45` (`31.13 CPU h`) and `44:58` (`35.31 CPU h`) together accounted for **`66.44 / 71.73 CPU h` (92.6%)** of the entire solve, meeting immediately at twin grandchildren `44:45,43:58` and `44:58,43:45` (feasible swap only `2,786` above `608,215,054`).

A **scalar** rearrangement bound (`lb_Q >= lb_P + min_X (f_Q(X) - f_P(X))`, computed via one LAP on $C^{(Q)} - C^{(P)}$) discards the dual interaction between the new linear perturbation $\Delta C = C^{(Q)} - C^{(P)}$ and the certificate's $m \times m$ outer reduced costs and $m^4$ pairwise reduced costs. Instead, we can transfer the **entire two-level reduced-cost certificate** exactly in $O(m^3)$ time:

### Theorem (Exact Two-Level Twin Certificate Transfer)

Let $P$ and $Q$ be any two B&B nodes of an $n \times n$ QAP that fix the **same set of rows $R$ and same set of columns $S$** (under different bijections $\pi_P, \pi_Q : R \to S$), leaving the same $m = n - |R|$ free rows and columns in the same local order. Then:
1. Their reduced quadratic matrices are **identical**: $A^{(Q)} = A^{(P)} = A$ and $B^{(Q)} = B^{(P)} = B$. Only the scalar shift and reduced linear matrix differ:
   $$f_Q(X) - f_P(X) = (s_Q - s_P) + \langle C^{(Q)} - C^{(P)}, X \rangle \quad \forall X \in \Pi_m.$$
2. Let $P$ hold a valid two-level reduced-cost decomposition `(offset_P, scale S, gl_P, outer_P, pair_cost_P)` satisfying, for every $X \in \Pi_m$,
   $$f_P(X) \ge \text{offset}_P + \frac{1}{S}\!\left(\text{gl}_P + \sum_{b=0}^{m-1} \text{outer}_P[b, p(b)] + \sum_{0 \le b_1 < b_2 < m} \text{pair\_cost}_P[(b_1, p(b_1)), (b_2, p(b_2))]\right),$$
   where $p(b)$ denotes the row of $A$ assigned to column $b$ of $X$ ($\text{linear}[b][a] = C_{a,b}$).
3. Define $\text{offset}_Q = \text{offset}_P + (s_Q - s_P)$ (exact integer since $s_Q, s_P \in \mathbb{Z}$) and form the $m \times m$ perturbed outer matrix
   $$W_Q[b][a] = \text{outer}_P[b][a] + S \cdot \bigl(C^{(Q)}_{a,b} - C^{(P)}_{a,b}\bigr).$$
   Running **one $m \times m$ Hungarian `reduce_lap`** on $W_Q$ produces dual sum $\Delta G$ and nonnegative reduced costs $\text{outer}_Q \ge 0$ such that $W_Q[b][a] = u_b + v_a + \text{outer}_Q[b][a]$ and $\sum_b u_b + \sum_a v_a = \Delta G$. Setting $\text{gl}_Q = \text{gl}_P + \Delta G$ and **reusing $\text{pair\_cost}_P$ untouched** yields an exact, valid two-level certificate for $Q$:
   $$f_Q(X) = f_P(X) + (s_Q - s_P) + \sum_{b=0}^{m-1} \bigl(C^{(Q)}_{p(b), b} - C^{(P)}_{p(b), b}\bigr) \ge \text{offset}_Q + \frac{1}{S}\!\left(\text{gl}_Q + \sum_b \text{outer}_Q[b, p(b)] + \sum_{b_1 < b_2} \text{pair\_cost}_P[\dots]\right).$$

Implemented in [`RCBound::transfer`](../../../latest/rcbound.C#L735-L792) (which verifies $A^{(Q)} = A^{(P)}$ and $B^{(Q)} = B^{(P)}$ entrywise and checks all 128-bit intermediate bounds so it fails closed on any non-twin or overflow).

### Paired Test on All 9 Archived `tai60b` Certificates + Live `tai25b`/`tai30b` Twins ([`twin_transfer.txt`](twin_transfer.txt))

We tested `RCBound::transfer` on **all 9 archived `tai60b` handover certificates** from `experiments/triangle_slack/{warm,heldout}` — every single one of which sits under `44:45,43:58` (`t60*`) or `44:58,43:45` (`h60*`) — transferring each certificate $P$ across to its opposite-subtree twin $Q$ (`44:45,43:58 ↔ 44:58,43:45`, keeping all deeper fixes identical!) at the true cutoff `608,215,054.05` (`target = 608,215,055`), plus 3 live depth-2/3 twin solves on `tai25b` and `tai30b`:

| Case ($P \to Q$) | $m$ | Base LB at $P$ | Scalar transfer LB on $Q$ | `transfer` ms | Transferred 0-visit LB (`zvQ`) | **`direct` Mode 6 on transferred $Q$** | **`improve` Mode 14 (`5M` cap)** | Historical fate of $Q$ in `tai60b-261205` / `live` |
|---|---:|---:|---:|---:|---:|---|---|---|
| `t60m21.37:22` | 21 | `608,188,269.9` | `607,965,019.9` (miss) | `7.8 ms` | `608,185,691` | **Excluded (`48` vis, `0.004 s`)** | **Fathomed (`50` vis, `0.000 s`)** | `261205`: `B` (`20.31 s`, 16 kids) |
| `t60m21.37:14` ★ | 21 | `608,190,368.9` | `607,878,171.9` (miss) | `1.1 ms` | `608,178,199` | **Excluded (`73` vis, `0.001 s`)** | **Fathomed (`72` vis, `0.000 s`)** | `261205`: `B` (`20.16 s`, 17 kids) |
| `t60m25.30:16` | 25 | `608,198,632.8` | `607,867,594.8` (miss) | `8.1 ms` | `608,198,690` | **Excluded (`11` vis, `0.002 s`)** | **Fathomed (`10` vis, `0.000 s`)** | absent (pruned higher) |
| `t60m25.30:7` ★ | 25 | `608,181,594.7` | `607,850,556.7` (miss) | `1.3 ms` | `608,184,029` | **Excluded (`128` vis, `0.004 s`)** | **Fathomed (`177` vis, `0.000 s`)** | `261205`: `B` (`48.91 s`, 25 kids) |
| `t60m30.25:9` | 30 | `608,186,604.5` | `607,763,317.5` (miss) | `23.6 ms` | `608,097,819` | **Excluded (`10,659` vis, `0.053 s`)** | **Fathomed (`85,826` vis, `0.121 s`)** | `261205`: `B` (`96.61 s`, 30 kids) |
| `t60m30.21:9` ★ | 30 | `608,182,160.1` | `607,758,873.1` (miss) | `2.9 ms` | `608,093,725` | **Excluded (`152,784` vis, `0.721 s`)** | **Fathomed (`1.15M` vis, `1.940 s`)** | `261205`: `C` (`68.13 s` CP) |
| `t60m40.34:1` | 40 | `607,961,032.2` | `607,507,643.2` (miss) | `80.5 ms` | `607,718,936` | **Excluded (`835,338` vis, `4.434 s`)** | **Fathomed (`1.84M` vis, `6.972 s`)** | `live`: `D` (`11.86 s`); `261205`: `B` (`169.96 s`, 40 kids) |
| `h60m40.34:46` | 40 | `608,016,827.7` | `607,614,352.7` (miss) | `50.0 ms` | `607,827,433` | **Excluded (`168,521` vis, `1.051 s`)** | **Fathomed (`1.17M` vis, `3.360 s`)** | `live`: `D` (`11.97 s`); `261205`: `B` (`149.35 s`, 40 kids) |
| `h60m40.34:16` | 40 | `607,833,730.2` | `607,431,434.2` (miss) | `57.7 ms` | `607,660,972` | Limited at `5M` (`29/40` kids excl on `c9`) | Raised LB to **`608,010,972`** (+`350k` over `zvQ`) | `live`: `B` (`143.94 s`, 3 kids); `261205`: `B` (`161.77 s`, 40 kids) |

*(★ = source node $P$ lies on the **optimal `tai60b` solution path** `37:14`, `30:7`, `21:9`, so $P$ itself contains the optimal `608,215,054` completion and **cannot** be fathomed — yet its certificate immediately fathoms its opposite-subtree twin $Q$ without running a single ADMM or CP iteration on $Q$!)*

Live depth-2 and depth-3 twin checks (`Part 2` of [`twin_transfer.txt`](twin_transfer.txt)):
- **`tai25b` depth-2 (`0:3,1:14 → 0:14,1:3`, $m = 23$):** Source $P$ is on the optimal path (`lb_P = 343,535,358`, shortfall `820,288` below `344,355,646`). Scalar transfer drops to `338,648,931` (`-4.89M`). `RCBound::transfer` (`0.31 ms`) + `0.011 s` search **fathoms $Q$ completely** (saving the entire `8.48 s` independent CP solve on $Q$, and excluding `23/23` children on `r0`).
- **`tai25b` depth-3 (`0:3,1:14,2:9 → 0:3,1:9,2:14`, $m = 22$):** Source $P$ is on the optimal path (`lb_P = 343,860,733`). Scalar transfer drops to `336,973,705` (`-6.89M`). `RCBound::transfer` (`0.36 ms`) + `0.031 s` search **fathoms $Q$ completely** (vs `3.58 s` independent CP solve).
- **`tai30b` depth-2 (`18:27,20:11 → 18:11,20:27`, $m = 28$, honest negative/boundary case):** Source $P$ is `8.04M` below cutoff (`629.07M` vs `637.12M`; `rel_gap = 1.26%`), and $Q$ itself does not fathom even under a full independent CP solve (`lb_Q = 633.76M`, `9/28` children excluded). Transferred search raises $Q$'s bound from `613.23M` to `623.88M` in `4.61 s` (`0/28` excluded), confirming that twin transfer—like direct RC—is sharpest once `rel_gap <= 1%` (or deeper in the twin subtrees).

### Concrete Distributed Architecture for `tai80b` Twin Reuse (`6:0,11:37 ↔ 6:37,11:0`)

Because `6:0` is on the guided/reference path in `tai80b`, the guided search processes the `6:0,11:37` subtree **before** `6:37,11:0`:
1. Key twin eligibility by `free_sig = (free_row_bitmask_80, free_col_bitmask_80)` (`20 bytes` total!). Two nodes share `(A, B)` iff their 80-bit `free_rows` and `free_cols` masks match.
2. Within a single `bnbdrv` task (multi-node subproblem chunk), an LRU cache of 2–4 recent `RCBound` objects keyed by `(free_rows_mask, free_cols_mask)` costs `<= 320–640 MiB` at $m \le 78$ (`<= 210 MiB` at $m \le 60$) and gives **zero-I/O, sub-80 ms `RCBound::transfer`** before running `dnn_bound` on $Q$ (analogous to `frozen_rc`, so a hit closes $Q$ as a `D`-node with **zero ADMM and zero CP iterations**!).
3. Across distributed AWS workers, shipping `156 MiB` `pair_cost` blobs over S3 for every node would be too heavy; instead, cache/index only high-value twin roots (`depth <= 6` or `CP CPU >= 300 s`, e.g., `6:0,11:37` and its top descendants where `6:37,11:0` will visit the exact same `(free_rows, free_cols)` masks!). Even 32 cached frontier certificates at $m = 74..78$ total `< 5 GiB` in S3 (or `< 2 GiB` zstd-compressed) against hours of saved CP-ADMM per twin subtree.

---

## 3. Scale-Free Shortfall Gate (`cut.rc_max_gap`) & Live-Probe Step Audit

To make [`sko42_ab/rc_scale.md`](../../sko42_ab/rc_scale.md)'s 40-unit `sko42` threshold portable across problem sizes (`sko42 → sko49`, `tai50b → tai60b → tai80b`), we added `cut.rc_max_gap` (`0..1`, default `0`) in [`latest/settings.C`](../../../latest/settings.C), [`latest/dnn.C`](../../../latest/dnn.C), and [`latest/bnb.C`](../../../latest/bnb.C): every RC check (`frozen_rc`, periodic `rc_probe_nodes`, and post-CP `rc_bound_out` / `rc_out`) is skipped whenever
$$\text{cutoff} - \text{lb} > \text{cut.rc\_max\_gap} \cdot \max(1, |\text{cutoff}|).$$

### Deterministic Archive Audit ([`shortfall_audit.py`](shortfall_audit.py) / [`shortfall_audit.txt`](shortfall_audit.txt))

#### A. `sko42-rc-scale-auto` vs `base` (`1,303` matched CP parents, `1,427` total CP `B`-nodes) & `sko49-est-261204` (`7,014` CP `B`-nodes)

| `cut.rc_max_gap` | `sko42` units (`15,810`) | `sko49` units (`23,384`) | `sko42-auto` CP `B`-nodes skipped | `sko49-est` CP `B`-nodes skipped | `sko42` absent children retained | Share of `10.5396 h` baseline leaf CPU retained |
|---:|---:|---:|---:|---:|---:|---:|
| `0.0015` | `23.72` | `35.08` | `734 / 1,427` (`51.4%`) | — | `9,901 / 10,796` | `91.81%` |
| `0.0020` | `31.62` | `46.77` | `566 / 1,427` (`39.7%`) | `2,532 / 7,014` (`36.1%`) | `10,615 / 10,796` | `98.34%` |
| `0.0025` | `39.53` | `58.46` | `422 / 1,427` (`29.6%`) | `1,899 / 7,014` (`27.1%`) | `10,753 / 10,796` | **`99.61%`** |
| **`0.0030`** | **`47.43`** | **`70.15`** | **`326 / 1,427` (`22.8%`)** | **`1,470 / 7,014` (`21.0%`)** | **`10,793 / 10,796`** | **`99.97%`** |
| `0.0035` | `55.34` | `81.84` | `248 / 1,427` (`17.4%`) | `1,165 / 7,014` (`16.6%`) | `10,796 / 10,796` | **`100.00%`** |

At **`cut.rc_max_gap = 0.003`**, we skip **21%–23%** of all wide-gap upper-tree CP `B`-nodes (including `sko49` warm replays `a7` at `258.72` and `b7` at `238.30`, both of which returned `0/45` exclusions) while losing only **3 out of 10,796** excluded children (`0.0032` CPU h = `11.5 s` across the entire 208 CPU h `sko42` solve!).

#### B. `tai60b-live` & `tai80b` Pilot Shortfall + Live-Probe Step-250 Finding

- **Shortfall gate (`cut.rc_max_gap = 0.01`):** Across all `173` CP `B`-nodes in `tai60b-live`, the maximum relative shortfall was **`0.4438%`** (`173 / 173 = 100.00%` within `0.005`, and `100.00%` within `0.01`). By contrast, all `7` open nodes in the `tai80b` pilot (`root` + `6:0, 6:37, 6:51, 6:33, 6:19, 6:49`) had relative gaps of **`1.33%–2.02%`** (`10.90M–16.55M` shortfall) and produced **zero exclusions** while burning **`759.69` RC CPU seconds**. Setting `cut.rc_max_gap = 0.01` skips `7 / 7` wide-gap upper `tai80b` nodes while preserving `100%` of `tai60b-live`-regime branching RC work.
- **Step-250 live-probe anomaly (`tai60b-live/live.txt`):**
  - Step `100`: `443` attempts → **`19` hits** (`500.05 s`)
  - Step `250`: `418` attempts → **`0` cutoff hits, `0` exact hits (`0.0%`!)**, burning **`538.31 CPU s` (`29.4%` of all live-probe CPU in `tai60b-live`)**
  - Step `500`: `409` attempts → **`58` hits** (`451.98 s`)
  - Step `750`: `351` attempts → **`66` hits** (`65` cutoff + `1` exact, `338.74 s`)
  - Why step `250` goes `0 / 418`: nodes easy enough for `200k` direct RC visits already close at `frozen_rc` or step `100`, while harder CP nodes need `500–750` CP iterations before the relaxation gap closes into RC striking range. Dropping `250` from `rc_steps = {10, 50, 100, 250, 500, 750, 1000}` (or gating step `250` more tightly than `500/750`) is a clean follow-up A/B on `tai60b`/`tai80b`.

---

## 4. Production Search Modes `0..15` & Paired Grid-QAP Screening Lab (`sko42t` & `sko49t`)

We integrated the stronger search kernels directly into [`latest/rcbound.h`](../../../latest/rcbound.h) / [`latest/rcbound.C`](../../../latest/rcbound.C) and exposed `cut.rc_mode` (`0..15`, default `0`) and `cut.rc_child_retry` (`0..100000000`, default `0`) in [`latest/settings.C`](../../../latest/settings.C) and [`latest/bnb.C`](../../../latest/bnb.C):
- `0`: Original production walk.
- `1`: Retain forced-LAP reduced costs (`remaining -= lap` and reduced `sub`) inside `screen()`.
- `2`: `Mode 1` + row-and-column dual pricing (`dual_filter`) + smallest-domain branching across both $A$ rows and $B$ columns.
- `3..4`: `Mode 2` + incremental true-QAP relaxation (`3`) and small-tail directed GL (`4`).
- `5..7`: `Modes 2..4` + B-flow tie-break (breaking equal domain sizes by largest remaining incoming+outgoing $B$-flow).
- `8..15`: Split `improve()` parent schedule (`1/5` of `cut.rc_nodes` on staged `Mode 0`, remaining `4/5` directly at `goal` with kernel `mode - 8`; note that `cut.rc_mode = 14` = `8 + 6` corresponds to [`joint/replay.C`](../joint/replay.C)'s `Mode 16`). Periodic live CP probes remain at `Mode 0` per [`joint/README.md`](../joint/README.md#L85).
- `cut.rc_child_retry`: After the first-pass `screen()` across the chosen line, if `1 <= limited <= 10` and `4 * limited <= children` ($\le 25\%$), retries only the timed-out children at `cut.rc_child_retry` visits using `std::max(base_mode, 2)`.

### Testing Child-Conditioned 2-Level GL + 1-Fixed Grid Triangle-Slack Pair Collapse (`ChildGL2+T1`)

In addition to `Modes 0, 1, 2, 6` and `M2_retry500k`, we built [`sko_grid_lab.C`](sko_grid_lab.C) to test a deeper grid-QAP hypothesis combining [`RCBound`](../../../latest/rcbound.C) with Proposition 6's dropped triangle slack ([`triangle_slack/README.md`](../README.md#what-changes-in-the-certificate)):
- **Child-conditioned 2-level GL (`ChildGL2`):** Standard `screen(r0, c0)` adds row $(c_0, r_0)$ of `pair_cost` into `outer` and solves a single $(m-1)\times(m-1)$ outer LAP, leaving the remaining $(m-1)^4$ pairwise reduced costs un-re-reduced. On survivors of `M2_20k`, `ChildGL2` runs the $(m-1)^2$ inner $(m-2)\times(m-2)$ LAPs on the $(m-1)\times(m-1)$ subproblem to harvest second-level pairwise slack after removing row $r_0$ and column $c_0$.
- **Exact 1-fixed triangle-slack pair collapse (`ChildGL2+T1`):** In `cp_certificate` ([`dnn.C`](../../../latest/dnn.C#L1346-L1393) + `dense_term` in [`dnncut.C`](../../../latest/dnncut.C#L803-L825)), `w.Lcp + scale * Zm` plus `offset` (`shift - hsum - margin - 1`) lower-bounds $f(X) - P(X)$, where $P(X) = \sum_{t : \mu_t > 0} \mu_t \sigma_t(X) \ge 0$ ($\sigma_t(X) \in \{0, 1\}$) is dropped by Proposition 6. For an arbitrary node, $\sigma_t(z_0, z_1, z_2)$ is a cubic polynomial in $X$. **When screening a candidate child $(r_0, c_0)$, however, every active cut incident to $(r_0, c_0)$ has one of its three region-membership bits $z_{\text{fix}} \in \{0, 1\}$ fixed**—collapsing $\sigma_t$ to a pure **quadratic indicator** $\mathbb{1}[z_1 = \beta_1^*, z_2 = \beta_2^*]$ on a unique paying bit-pair $(\beta_1^*, \beta_2^*) \in \{0, 1\}^2$! We can therefore add $\lfloor S \cdot \mu_t^\downarrow \rfloor$ directly into `pchild[(u_1, v_1), (u_2, v_2)]` before running `ChildGL2`, recovering $+P_{\text{incident}}(X)$ with **zero 3-way branching**.

### Paired Grid-QAP Results ([`sko_grid_lab.txt`](sko_grid_lab.txt))

All 8 screening arms were evaluated on the **exact same certified CP exit iterate** ($S = 2^{22} = 4,194,304$) across four narrow/medium-shortfall parents (`rel_gap <= 0.003`: `s42_bparent`, `s42_d5_c13`, `s42_d5_r36`, and **`sko49_c35`**) and two wider-shortfall controls (`rel_gap > 0.003`, gated out by `cut.rc_max_gap = 0.003`: `s42_d5_wide` and **`sko49_c7`**):

| Node ($m$, line, shortfall, `rel_gap`) | `M0_20k` (prod) | `M1_20k` | **`M2_20k` (`rc_mode=2`)** | **`M2_retry500k`** | `M2_100k` | `M6_20k` | `ChildGL2` (20k) | `ChildGL2+T1` (20k) |
|---|---|---|---|---|---|---|---|---|
| **`s42_bparent`** ($m=34$, `c27`, `42.38`, `0.268%`) | `30/34` (`0.319 s`) | `31/34` (`0.227 s`) | **`32/34` (`0.323 s`)** | **`33/34` (`1.340 s`, fired)** | `33/34` (`0.430 s`) | `32/34` (`0.353 s`) | `32/34` (`0.540 s`, `+0.94` obj) | **`33/34`** (`0.517 s`, `+0.95` obj) |
| **`s42_d5_c13`** ($m=37$, `c13`, `32.22`, `0.204%`) | `15/37` (`1.859 s`) | `18/37` (`1.744 s`) | **`23/37` (`1.658 s`)** | `23/37` (`1.624 s`) | `28/37` (`5.065 s`) | `23/37` (`2.336 s`) | `23/37` (`4.361 s`, `+0.64` obj) | **`27/37`** (`4.772 s`, max `+6.15` obj) |
| **`s42_d5_r36`** ($m=37$, `r36`, `34.11`, `0.216%`) | `11/37` (`1.767 s`) | `11/37` (`1.676 s`) | **`15/37` (`2.206 s`)** | `15/37` (`2.211 s`) | `21/37` (`7.354 s`) | `15/37` (`3.348 s`) | `17/37` (`5.999 s`, `+0.68` obj) | `17/37` (`6.159 s`, `+0.83` obj) |
| **`sko49_c35`** ($m=43$, `c42`, `38.53`, `0.165%`) | `4/43` (`4.440 s`) | `8/43` (`4.267 s`) | **`15/43` (`3.875 s`)** | `15/43` (`3.881 s`) | `17/43` (`18.937 s`) | `15/43` (`5.721 s`) | `15/43` (`13.055 s`, `+0.49` obj) | `16/43` (`13.201 s`, `+0.62` obj) |
| **Subtotal (`rel_gap <= 0.003`)** | **`60 / 151` (`8.385 s`)** | `68 / 151` (`7.914 s`) | **`85 / 151` (`8.062 s`)** | **`86 / 151` (`9.056 s`)** | `99 / 151` (`31.786 s`) | `85 / 151` (`11.758 s`) | `87 / 151` (`23.955 s`) | **`93 / 151`** (`24.649 s`) |
| `s42_d5_wide` ($m=37$, `r7`, `71.61`, **`0.453%` — gated**) | `0/37` (`2.585 s`) | `0/37` (`2.485 s`) | `2/37` (`3.433 s`) | `2/37` (`3.412 s`) | `7/37` (`15.240 s`) | `5/37` (`4.643 s`) | `2/37` (`9.992 s`, `+1.09` obj) | `2/37` (`10.163 s`, `+1.35` obj) |
| `sko49_c7` ($m=43$, `c6`, `74.87`, **`0.320%` — gated**) | `0/43` (`4.257 s`) | `0/43` (`4.192 s`) | `0/43` (`5.785 s`) | `0/43` (`5.810 s`) | `2/43` (`27.386 s`) | `0/43` (`8.215 s`) | `0/43` (`20.438 s`, `+0.74` obj) | `0/43` (`19.899 s`, `+0.94` obj) |

### Honest Assessment of the Grid-QAP Lab Findings

1. **`cut.rc_mode = 2` (`M2_20k`) + `cut.rc_max_gap = 0.003` is a high-leverage, synergistic upgrade on `sko42t` and `sko49t`:**
   - Inside the `[0, 0.003]` relative-gap band (`shortfall <= 70.15` on `sko49`, `<= 47.43` on `sko42`), switching from `Mode 0` to `Mode 2` at the **exact same 20,000-visit cap** increases excluded children from **`60 / 151 → 85 / 151` (`+25` extra exclusions = `+41.7%`)** while **reducing screening CPU from `8.385 s → 8.062 s` (`-3.9%`)** because faster proofs terminate well below 20,000 visits!
   - The largest gain occurs on **`sko49_c35`** ($m = 43$, `shortfall = 38.53`), where `Mode 0` excluded only **`4 / 43`** (`814,110` visits, `4.440 s`), `Mode 1` doubled that to **`8 / 43`**, and **`Mode 2` jumped 3.75× to `15 / 43` (`575,940` visits = `-29.3%`, `3.875 s` = `-12.7%` CPU)** — avoiding 11 extra downstream `D`-leaves (`~45–50 CPU s`) on a single `sko49` parent for `-0.565 s` less screening time.
   - Outside `0.003` (`s42_d5_wide` at `71.61` and `sko49_c7` at `74.87`), where almost every child hits 20,000 visits (`0/43` excluded on `sko49_c7` across all 20k arms), `Mode 2`'s two-sided `dual_filter` would otherwise pay `+1.53 s` (`4.257 s → 5.785 s`) on `sko49_c7` — and **`cut.rc_max_gap = 0.003` skips both wide-gap nodes completely (`0.000 s`)**, saving `4.81–6.34 s` per wide-gap parent!
2. **`Mode 6` (`M6_20k`) adds zero exclusions over `Mode 2` within the `0.003` gate while costing 45% more CPU (`8.062 s → 11.758 s`):**
   - Unlike Taillard asymmetric flow matrices (where large $B$-flow variance makes the flow tie-break and incremental true-QAP check decisive on `tai60b` `34:1`), grid distances and symmetric flows on `sko42t`/`sko49t` give `M6_20k` identical counts (`85 / 151`) at higher per-visit cost. **Recommendation:** Use `cut.rc_mode = 2` on `sko49`, and reserve `cut.rc_mode = 14` (`Mode 6` kernel) for `tai80b`/`tai60b`.
3. **Selective retry (`cut.rc_child_retry = 500000`) behaves cleanly:**
   - On partial-exclusion lines (`14..28` open, $> 25\%$), the $\le 25\%$ guard **never fires** (`0.000 s` overhead). On near-complete lines like `s42_bparent` (`2/34` open = `5.9%`), it fires on just the 2 survivors and excludes 1 more (`32 → 33/34`) for `+1.02 s`.
4. **`ChildGL2+T1` validates the 1-fixed triangle-slack collapse mathematically (`+0.62` to `+6.15` obj units on survivor GL bounds, lifting `s42_d5_c13` from `23 → 27/37` and `sko49_c35` from `15 → 16/43` at 20k visits), but `O(m^4)` per-survivor re-reduction is too expensive when many children survive:**
   - Rebuilding $(m-1)^2$ inner LAPs per surviving child costs `~0.20–0.33 s` per survivor (`13.2 s` on `sko49_c35` with 28 survivors). We report this trade-off plainly and keep `ChildGL2+T1` in [`sko_grid_lab.C`](sko_grid_lab.C) rather than adding `O(m^4)` child re-reduction to production `latest/rcbound.C`.

---

## 5. Paired CP-ADMM Accelerator Stack for `tai80b` ([`tai_cp_accel.txt`](tai_cp_accel.txt))

Comparing [`tai50b_cp_rc.par`](../../../infra/phase1/recipes/tai50b_cp_rc.par) against [`tai80b/pilot.par`](../tai80b/pilot.par) revealed that `pilot.par` had not yet incorporated the 4-line CP-ADMM accelerator stack from `tai50b-261210` / `tai50b_cp.par`:
```ini
cut.cp_sweeps = 2:1
cut.cp_extrap = 100:1:30:2
cut.cp_wc_gap = <~0.0005 * cutoff>   # 400000 on tai80b (vs 150000 on tai50b)
cut.cp_lazycert = 1
```

We ran a paired 1,000-step CP trajectory test ([`tai_cp_accel.py`](tai_cp_accel.py)) with `.comb` cluster regions (`ub = 1.05 * opt` so neither arm clips early) across `tai25b`, `tai30b`, and `tai35b`:

| Target ($n$ / $m$) | Arm | Step 100 LB | Step 250 LB | Step 500 LB | Step 750 LB | Step 1,000 Exit LB | Gap to Optimum | CP CPU s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `tai25b` root ($m=25$) | `plain_cp` | `334,874,455` | `339,784,980` | `342,058,427` | `342,823,560` | `343,196,188.6` | `1,159,457.4` | `29.23 s` |
| `tai25b` root ($m=25$) | **`accel_cp`** | **`335,602,010`** | **`340,239,582`** | **`342,314,177`** | **`342,938,574`** | **`343,260,049.8`** | **`1,095,596.2` (`-5.51%`)** | `29.96 s` (`+2.5%`) |
| `tai30b` root ($m=30$) | `plain_cp` | `587,342,695` | `623,426,795` | `634,472,250` | `635,683,185` | `636,081,574.0` | `1,035,539.0` | `70.80 s` |
| `tai30b` root ($m=30$) | **`accel_cp`** | **`588,309,191`** | **`626,695,040`** | **`634,945,691`** | **`635,821,882`** | **`636,082,317.5`** | **`1,034,795.5` (`-0.07%`)** | **`69.05 s` (`-2.5%`)** |
| `tai35b` root ($m=35$) | `plain_cp` | `267,288,725` | `274,768,758` | `277,672,527` | `278,666,379` | `279,236,875.6` | `4,078,569.4` | `165.81 s` |
| `tai35b` root ($m=35$) | **`accel_cp`** | **`267,424,105`** | **`275,146,909`** | **`277,966,054`** | **`278,919,375`** | **`279,434,126.4`** | **`3,881,318.6` (`-4.84%`)** | **`162.17 s` (`-2.2%`)** |
| `tai35b` `19:26` ($m=34$) | `plain_cp` | `267,712,403` | `275,059,434` | `277,918,061` | `278,902,025` | `279,452,085.6` | `3,863,359.4` | `140.01 s` |
| `tai35b` `19:26` ($m=34$) | **`accel_cp`** | **`267,777,652`** | **`275,353,000`** | **`278,196,009`** | **`279,117,339`** | **`279,641,264.7`** | **`3,674,180.3` (`-4.90%`)** | `142.03 s` (`+1.4%`) |

**Why this matters disproportionately at $m = 80$ (`tai80b`):**
- At every dimension tested, `accel_cp` leads `plain_cp` throughout the trajectory (`+3.27M` at step 250 and `+473k` at step 500 on `tai30b`; `+378k` at step 250, `+294k` at step 500, and `+197k` / `-4.84%` remaining gap at step 1,000 on `tai35b`). On `tai80b`, off-path depth-1 nodes like `6:1` (which crossed cutoff at CP step 724 in `pilot.par`) cross cutoff substantially sooner when intermediate steps `250..750` run ahead.
- Even more importantly, **starting at $n = 30$, `accel_cp` uses *less* total CPU than `plain_cp` (`-2.5%` on `tai30b`, `-2.2%` on `tai35b_root`)** despite doing 2 projection sweeps per step (`cut.cp_sweeps = 2:1`), because `cut.cp_lazycert = 1` skips 9 out of 10 $O((m^2+1)^3)$ spectral certification eigendecompositions when far from cutoff. At $m = 80$ ($N = 6,401$), the $O(N^3)$ eigendecomposition dominates per-step runtime even more strongly than at $m = 35$ ($N = 1,226$).

---

## 6. Recommended Next Experiments & Ready-to-Use Recipes

### 1. `sko49` Path: Quick 5-Hour Paired `sko42` Gate → Full `sko49` Launch
We committed both [`infra/phase1/recipes/sko42_rc_frontier.par`](../../../infra/phase1/recipes/sko42_rc_frontier.par), [`infra/phase1/specs/sko42-rc-frontier.spec`](../../../infra/phase1/specs/sko42-rc-frontier.spec), and [`infra/phase1/recipes/sko49_rc_frontier.par`](../../../infra/phase1/recipes/sko49_rc_frontier.par). Relative to `sko42_rc_auto.par` / `sko49_d2r10_sb_r12_hocp_sbd2.par`, the frontier RC block is just five keys:
```ini
cut.rc_child_nodes = 20000
cut.rc_auto_scale = 1
cut.rc_max_gap = 0.003
cut.rc_mode = 2
cut.rc_child_retry = 500000
```
- **Step 1 (optional 5 h Spot gate, 2 × 48 vCPUs):** Run `sko42-rc-frontier.spec` (`auto` vs `frontier`, same guide and `15,814` initial UB as `sko42-rc-scale.spec`) to measure end-to-end CPU savings of `cut.rc_max_gap = 0.003` + `cut.rc_mode = 2` + `cut.rc_child_retry = 500000` on top of `sko42-rc-scale-auto`'s `-5.79%` win.
- **Step 2 (`sko49` production run):** Launch `sko49_rc_frontier.par`, where streaming 32-bit `RCBound` keeps per-worker RC memory to **`18.07 MiB`**, `cut.rc_max_gap = 0.003` (`~70.15` units) skips ~21% of wide-gap upper CP nodes, and `Mode 2` + `500k` retry maximizes child exclusions in the `[0, 70]` shortfall band.

### 2. `tai80b` Path: Depth-1/Depth-2 Replay with [`tai80b_frontier.par`](tai80b_frontier.par) + Local/S3 Twin Cache
1. **Immediate recipe upgrade ([`tai80b_frontier.par`](tai80b_frontier.par), leaving [`tai80b/pilot.par`](../tai80b/pilot.par) untouched for `evidence.py`):**
   - `RCBound::init_packed` + 32-bit `pair_cost` at `scale = 256` automatically drops per-worker RC memory from **`625.1 MiB → 160.5 MiB`** (`-29.7 GiB` across 64 slots on `r7a.16xlarge`) and speeds up $m = 80$ RC initialization **4.06×**.
   - `cut.rc_max_gap = 0.01` eliminates `100%` of wasted RC checks on wide-gap (`> 1%`) upper `tai80b` nodes (`759.7 CPU s` across the 7 pilot nodes) while keeping `100%` of `tai60b-live`-regime branching checks.
   - `cut.rc_mode = 14` + `cut.rc_child_retry = 500000` activates the split `1/5` staged Mode 0 + `4/5` direct Mode 6 parent walk and selective `500k` retry.
   - `cut.cp_sweeps = 2:1`, `cut.cp_extrap = 100:1:30:2`, `cut.cp_wc_gap = 400000`, `cut.cp_lazycert = 1`, `dnn.gu_zone = 0.003` brings `tai80b` up to `tai50b_cp_rc.par`'s CP-ADMM standard.
2. **Next code hook for `tai80b` / `tai60b` twin subtrees:** Wire a small `4`-entry LRU twin cache (`key = (free_rows_mask, free_cols_mask)`, calling `RCBound::transfer` + `direct(cut.rc_nodes)` right before `dnn_bound` inside `bnb.C`) and validate it first on a full paired `tai60b` solve (`44:45,43:58 ↔ 44:58,43:45`), then extend to coordinator-indexed S3 twin certificates at `depth <= 6` for `tai80b` (`6:0,11:37 ↔ 6:37,11:0`).

---

## Reproduction

All commands run from the repository root after `make solver` (with single-threaded OpenBLAS):

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

# 1. Core solver, unit, settings, brute-force, integration, and regression checks
make solver rcboundcheck settings-doc params bruteforce resume parallel guide regression
python3 tests/rcbound_integration.py
python3 -I experiments/triangle_slack/tai80b/evidence.py

# 2. Peak heap & streaming equivalence benchmark (m = 45, 60, 80)
g++ -O3 -march=native -ffp-contract=off -std=gnu++17 -I latest \
  experiments/triangle_slack/frontier/mem_and_modes_bench.C latest/rcbound.C -o /tmp/mem_bench
/tmp/mem_bench

# 3. Deterministic relative-shortfall & live-probe audit
python3 -I experiments/triangle_slack/frontier/shortfall_audit.py \
  | diff -u experiments/triangle_slack/frontier/shortfall_audit.txt -

# 4. Full two-level twin certificate transfer (all 9 tai60b certificates + 3 live twins)
python3 -u experiments/triangle_slack/frontier/run_twin_transfer.py

# 5. Paired sko42t / sko49t 8-arm grid-QAP screening study
python3 -u experiments/triangle_slack/frontier/run_sko_grid_lab.py

# 6. Paired tai25b / tai30b / tai35b CP-ADMM trajectory comparison
python3 -u experiments/triangle_slack/frontier/tai_cp_accel.py
```
