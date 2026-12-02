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
