# `sko42` → `sko49` Branching Lab (`sb-continuation-reuse`)

Targeted experiments on `sko42` to design a high-ROI branching recipe for `sko49` (`~37,000–41,000` c7a CPU h `[e]`). `[m]` = measured, `[e]` = estimate.

## 1. Two Solver Upgrades on This Branch

1. **Stage 1 → Stage 2 ADMM Continuation for `sb.screen = I:K` (`latest/bnb.C`):**
   - Stage 1 saves surviving (`retry == 0`, unfathomed) cell ADMM states `(Y, Z)` (`fp64` in RAM when `m <= 20` or `ship.bits == 64`; `fp32` upper triangles spilled to `/tmp` when `m > 20` so extra RAM stays near `0 MB`).
   - Immediately after Stage 1 picks the top `K` lines, all non-surviving cells' states are deleted.
   - Stage 2 continues each unfathomed cell of the top `K` lines for ONLY the remaining `sb.iters - I` iterations (`warm_primal = 1`) instead of restarting from iteration 0, taking the tighter certified bound across both stages.
   - **VM measurement (`tho30 -F 5:0 -d 1`, `m = 29`, `fp32` spill path) `[m]`:**
     - Single-stage `auto150`: `10,240` iters / `> 600 s`
     - Old restart `scr40` (`40:2`): `7,462` iters / `408.6 s`
     - **Continued `scr40` (`40:2`):** **`6,278` iters (`-38.7%` vs `auto150`, `-15.9%` vs old `scr40`) / `340.9 s`**, exact same line `c9` (`open 9`, `20/29` fathomed, `0/0` retries/failures).
2. **Same-Node ADMM State Handoff (`sb.reuse = 2`, `latest/bnb.C`, `latest/assign.h`, `latest/state.C`):**
   - Extends `sb.reuse = 1` (fathom + bound handoff, unchanged) with `sb.reuse = 2`: surviving children of the chosen line inherit their own `sb.iters` ADMM state `(Y, Z)` via per-child `WarmStart` (`dnn_spill` on disk when `m > 20` and `ship.bits != 64`, seamlessly serialized by `state.C` / `QAP_DNN_WARM_DIR` across checkpoints and workers).
   - **VM measurement (`tho30 -F 5:0 -d 2`, `9` surviving depth-2 children) `[m]`:**
     - `sb.reuse = 1`: `122.59 s` depth-2 DNN CPU (`3/9` fathomed)
     - **`sb.reuse = 2`:** **`99.96 s` (`-18.5%` depth-2 DNN CPU)**, `9` states handed on, `0` leftover spill files.

## 2. Offline Audit of `sko42` Depth 1 & Depth 2/3 CPU Concentration `[m]`

### A. Replay of `experiments/sb_depth1/runs/36_*` under `sb.exp = auto` vs. Old `P = 1`
Under old `sb.power = 1` (plain sum), SB mimicked Rule 9 on 11/12 depth-1 nodes (`c0` everywhere). Replaying the exact saved progress files under `sb.exp = auto` flips **5 of the biggest depth-1 nodes (`332.2` of `539.3` CPU h = `61.6%` of `sko42-261120b`!)** away from `c0` to far corners (`c6`, `c35`, `c41`) with `6.5–10.6` units tighter worst-case child shortfalls:

| Node | `sko42-261120b` Subtree | Old `P = 1` | `sb.exp = auto` | Worst-2 Shortfalls (`P=1` vs. `auto`) |
|---|---:|---|---|---|
| `36:9` (#1) | 25,340 nd / 103.3 h | `c0` | **`c6`** | `[195.8, 193.5]` → **`[186.1, 182.9]`** |
| `36:16` (#2) | 20,131 nd / 90.9 h | `c0` | **`c41`** | `[193.9, 193.5]` → `[197.4, 183.0]` |
| `36:15` (#3) | 21,425 nd / 86.8 h | `c0` | **`c35`** | `[190.6, 187.2]` → **`[184.1, 180.2]`** |
| `36:2` | 6,898 nd / 28.9 h | `c0` | **`c6`** | `[158.8, 155.4]` → **`[149.5, 147.4]`** |
| `36:14` | 4,994 nd / 22.3 h | `c0` | **`c35`** | `[150.0, 145.1]` → **`[143.5, 140.7]`** |

### B. Depth-2 & Depth-3 Work Concentration in `sko42-261124` (`326.9` c7a CPU h total)
In `sko42-261124`, **79.5% of total CPU (`259.9 h`) is at depths 3–6**, created by just `243` branching depth-2 nodes (`290.2 h` d2+) and `526` branching depth-3 nodes (`214.8 h` d3+):

- **Depth-2 `sb.gap` sweep:**
  - `sb.gap >= 0.06`: **`34 / 243` nodes** cover **`209.5 h` (`72.2%`)**, avg `6.16` c7a h/node.
  - `sb.gap >= 0.07`: **`18 / 243` nodes** cover **`175.4 h` (`60.5%`)**, avg `9.75` c7a h/node.
  - `sb.gap >= 0.08`: **`9 / 243` nodes** cover **`137.4 h` (`47.4%`)**, avg `15.27` c7a h/node.
- **Depth-3 `sb.gap` sweep:**
  - `sb.gap >= 0.04`: **`48 / 526` nodes** cover **`101.9 h` (`47.5%`)**, avg `2.12` c7a h/node.
  - `sb.gap >= 0.05`: **`15 / 526` nodes** cover **`59.5 h` (`27.7%`)**, avg `3.97` c7a h/node.

## 3. Running the M2 Pro Laptop A/Bs

```sh
git fetch origin && git checkout sb-continuation-reuse
./experiments/sko49_branching/run_laptop.sh --list

# Wave 1 (~2 h wall on M2 Pro 8w): fast canary 22:0,16:41 across all 6 arms
./experiments/sko49_branching/run_laptop.sh wave1

# Wave 2 (~2.5-3 h wall): heavier depth-2 confirmation on 22:0,10:41 and 22:1,21:0
./experiments/sko49_branching/run_laptop.sh wave2

# Wave 3 (~2.5-3 h wall): depth-1 validation (22:9 full candidate stack + 36:14 P=1 vs auto)
./experiments/sko49_branching/run_laptop.sh wave3

# Optional (~35 min single-core): verify Stage 1->2 continuation speedup on wil50 d2
./experiments/sko49_branching/run_laptop.sh wil50_d2_scr50_cont
```

All parallel tags checkpoint every 5 min and resume cleanly after `Ctrl-C`. Push `experiments/sko49_branching/logs/` when done.

## 4. Measured Wave 1 Results (`sko42 -F 22:0,16:41`, `ub = 15812`, M2 Pro 8w, `bdee8af0`) `[m]`

| Tag | Policy | Nodes | Cut Phases | DNN CPU | Cuts CPU | SB CPU | Total CPU | Wall | vs Control |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `d2_16_ctrl` | Current `sko42`/`sko49` (`R10` d2, `R9` d3+) | 1,635 | 109 | 5,394 s | 4,723 s | — | 10,253 s | 1,751 s | `1.000×` |
| **`d2_16_r10_r12`** | `R10` d2 + `Rule 12` d3+ | **1,149** | **74** | **3,372 s** | **2,889 s** | — | **6,353 s** | **1,053 s** | **`0.620×` (`-38.0%`)** |
| **`d2_16_r12`** | Pure `Rule 12` (`xl=2`, auto `la_exp`) | **1,149** | **74** | **3,378 s** | **2,922 s** | — | **6,400 s** | **1,109 s** | **`0.624×` (`-37.6%`)** |
| `d2_16_sb_r12_r1` | d2 SB (`reuse=1`) + `Rule 12` d3+ | 1,133 | 74 | 3,320 s | 3,027 s | 693 s | 7,133 s | 1,621 s | `0.696×` |
| `d2_16_sb_r12` | d2 SB (**`reuse=2`**) + `Rule 12` d3+ | 1,133 | **72** | 3,297 s | **2,774 s** | **675 s** | 6,841 s | 1,671 s | `0.667×` (`-293 s` vs `reuse=1`) |
| `d2_16_d23_sb` | d2 + d3 (`gap>=0.04`) SB (`reuse=2`) + `R12` | **990** (`-39.4%`) | **70** | **2,895 s** | **2,565 s** | 1,394 s | 6,934 s | 1,607 s | `0.676×` |

**Takeaways:**
- **Rule 12 at depths 3+ cut `-29.7%` nodes, `-32.1%` cut phases, and `-38.0%` total CPU** vs. Rule 9, and picked the exact same depth-2 line (`c35`) as both Rule 10 (every line) and Depth-2 SB.
- **`sb.reuse = 2` vs. `sb.reuse = 1`:** Handing off the `24` surviving depth-3 ADMM states fathomed 2 additional depth-3 children at the DNN bound (`3/24` vs. `1/24`, saving 2 full cut phases) and cut total CPU by **`-293 s`** — recouping **43%** of the `675 s` SB firing cost on a line SB agreed on.
- **Depth-3 SB (`d2_16_d23_sb`):** Fired once at depth 3 (`15:35,16:41,22:0`, `gap = 0.0428`), rejected `c6` (`score 8.75`, `16` open) in favor of **`r12`** (`score 2.65`, `10` open, `29/39` fathomed), cutting an additional **`-143` nodes (`-12.6%` below Rule 12)** and recouping `611 s / 726 s` (`84%`) of its own firing cost even on a ~2-hour subtree (strong positive ROI signal for `10–30×` larger depth-3 nodes on `sko49`).

## 5. Measured Wave 2 Results (`22:0,10:41` and `22:1,21:0`, `ub = 15812`, M2 Pro 8w) `[m]`

| Subtree | Tag | Nodes | Cut Phases | DNN Iters | SB Iters | Total Iters | DNN+Cuts CPU | SB CPU | Total CPU | Wall |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `22:0,10:41` | `d2_10_ctrl` (`R10` d2, `R9` d3+) | 3,262 | 184 | 117,771 | — | 117,771 | 16,797 s | — | 17,019 s | 2,704 s |
| `22:0,10:41` | **`d2_10_r12`** (pure `Rule 12`) | **2,481** (`-23.9%`) | 152 (`-17.4%`) | **93,200** (`-20.9%`) | — | **93,200** | 14,499 s | — | 14,690 s (`-13.7%`) | **2,326 s** |
| `22:0,10:41` | `d2_10_sb_r12` (d2 SB `reuse=2` + `R12`) | 2,508 (`-23.1%`) | **149** (`-19.0%`) | 92,814 | 12,546 | 105,360 | 12,063 s | 770 s | 12,997 s* | 2,472 s |
| `22:1,21:0` | `d2_21_ctrl` (`R10` d2, `R9` d3+) | 3,009 | 173 | 111,418 | — | 111,418 | 13,956 s | — | 14,133 s | 2,072 s |
| `22:1,21:0` | **`d2_21_sb_r12`** (d2 SB `reuse=2` + `R12`) | **2,234** (`-25.8%`) | **129** (`-25.4%`) | **83,746** (`-24.8%`) | 14,688 | **98,434** (`-11.7%`) | **11,385 s** | 836 s | **12,370 s** (`-12.5%`) | 2,463 s |

*\*Note on `d2_10_sb_r12` vs. `d2_10_r12` CPU:* `d2_10_r12` ran at `81.7 ms/DNN-iter` vs. `68.2 ms/DNN-iter` for `d2_10_sb_r12` (thermal/background variance on the laptop). On deterministic work metrics (nodes, cut phases, iterations), both `d2_10_r12` and `d2_10_sb_r12` picked the exact same depth-2 line (`c35`, `score 5.25` vs. `c6`'s `11.65`), so Rule 12 already captured the full depth-2 gain on `22:0,10:41` without paying the `12,546` SB iterations.

**Key pattern across Waves 1 & 2:**
- **Rule 12 at depths 3+ is 3-for-3 by a wide margin (`-24%` to `-30%` nodes, `-17%` to `-32%` cut phases)** vs. Rule 9 across `22:0,16:41`, `22:0,10:41`, and `22:1,21:0`.
- **At `sko42` depth 2, Rule 12 already finds `c35` for free** because `c35` wins by a landslide (`score ~5` vs. `10–15` for alternatives), so Depth-2 SB rarely disagrees with Rule 12 on `sko42`.
- **Where SB *does* disagree with Rule 12 / old `P=1`:** (a) **Depth 1** (`sb.exp = auto` flips 5/12 `sko42` depth-1 nodes = `61.6%` of `sko42-261120b` away from `c0` → test in `wave3`), and (b) **Depth 3** (once corners are gone, `d2_16_d23_sb` picked `r12` over `c6` for `-12.6%` more nodes).


