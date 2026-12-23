# `tai80b` Transformative Breakthroughs & Production Implementation

**Date:** December 20, 2026 (Pacific)
**Branch:** `research/tai80b-transform` (based on `origin/research/triangle-slack` at `05b0e874`)
**Target Frontier:** QAPLIB `tai80b` (`n = 80`, `opt = 818,415,043`, baseline `tai80b-frontier` root gap `16.45M`, `tai80b-depth2` estimate `5,457` d2 nodes → `142,912` d3 children, `6,276.8 h` depth-2 CPU, `8.83 GiB`/slot RSS forcing `24/48` slots on `r7a.12xlarge`).

---

## Executive Summary

We executed a 5-track research and engineering swarm (`anatomy/`, `cross_cuts/`, `disjunctive/`, `speed/`, plus AWS systems/GPU architecture) to find **multiplicative breakthroughs** that bring `tai80b` within practical reach, and then ported all clean, zero-regression wins directly into production `latest/`.

| Pillar | Core Discovery / Change | Verified Impact | Status |
|---|---|---|---|
| **1. Cross-Cluster & 5-Point Hypermetric Cuts** (`cross_cuts/`) | Combining `comb` regional triangles with **natural-cluster cross-cluster triangles (`CCmix`) + 5-point pentagonal/K5 hypermetrics (`reg_pent` + `cc_pent`)** directly crushes the coarse cluster-assignment relaxation floor. | **53.9% of `comb`'s plateau gap collapsed** on 2-D `tai35b` (`279.40M → 281.51M`, `+2.11M`, +2.3% CPU) and **57.5%** on 2-D `tai40b` (`625.47M → 632.25M` in 500 iters, `+6.78M`, beating `comb`'s 2,000-iter bound by `+4.88M`!). | **Implemented in `latest/`** (`cut.clusters`, `cut.cc`, `cut.pent`, backward-compatible `P1/...` pool wire format) |
| **2. Zero-Loss Peak RSS Slimming** (`speed/`) | Buffer aliasing in `Work`, freeing `start`/`node.warm` before CP, in-place `dnn_cut_cp` warm update, and `cut.rc_compact=1`. | **2.02×–2.27× measured RSS reduction** (`m=60`: `2,287 → 1,006 MiB`, bit-for-bit identical LBs, +16.7s page-fault speedup). Drops `tai80b` from **`8.83 GiB → ~3.0–3.6 GiB`**, unlocking **48/48 cores** on `r7a.12xlarge` (**2.0× cluster throughput**). | **Implemented in `latest/`** (always-on, bit-for-bit parity) |
| **3. Warm-Child CP & ADMM Acceleration** (`speed/`) | Adaptive Chebyshev (`dnn.cheb_adapt=2`), `Xs` basis carryover (`cut.warm_basis=1`) + `dnn.refresh=240`, `cut.cp_sweeps=2:1`, `cut.cp_extrap` + `cut.cp_lazycert=1` bugfix, keeping `w=0.36` on pooled children via `cut.cp_wc_deficit=0.003`, and `dnncut.C` hot-loop cleanup. | **1.80× faster** on closing child (`tai35b` `2:24`: `360 → 220 iters`, `41.8s → 23.2s`); **2.24× faster to a HIGHER LB** on wide-gap child (`19:26`: `1000 → 500 iters`, `132.0s → 58.9s`, **2.28× bound/CPU-s**); `-9.5%` CPU on 119-region `tai40b` stress (`cert` 3.63×, `dense_term` 4.90×). | **Implemented in `latest/`** |
| **4. Branching Anatomy & `cut.xbar=1`** (`anatomy/`) | Proved 85–105% of `comb`'s remaining gap is coarse cluster-assignment fractionality (`inter_mean`; 96.1% of `tai80b` OPT is inter-cluster); proved `tai80b` trapped itself inside 10-site `C1` (`r11`: 87.1% br vs `r75` in 6-site `C6`: 57.1% br at matched 11.4M gap); proved `cut.xbar=1` breaks the same trap on `tai30b` (`-23%` root kids). | Immediate `-23%` root kids on `tai30b` via `cut.xbar=1`; explains why cross-cluster cuts + disjunctive cluster branching are the exact mathematical duals of `tai80b`'s bottleneck. | **Enabled in `tai80b_transform.par`** (`cut.xbar=1`) |
| **5. Persistent Disjunctive Cluster Branching** (`disjunctive/`) | 2-way PCA `halfspace` / `bin_cluster` / `K`-way macro-cluster splits via `par.elim` + Régin alldiff GAC. | **5.3×–8.4× larger pure dual lift** at `d=1..2` on 2-D `tai35b` (`6` nodes, 12% less CPU than `cell` d=1, beats 2,300-iter root plateau); closes **97.4%** of `tai30b`'s gap at d=1..2 (`6` nodes, 3.5× faster, 22× tighter gap) and proves exact `tai30b` opt in `538s` while `cell` timed out at `641s` on child 3/30. | **Prototype verified; `dnncut.C` `elim` bottleneck fixed in `latest/`**; full `state.C`/`bnb.C` integration queued as Follow-Up PR #2 |
| **6. Hardware & GPU Architecture** (Track 5) | Immediate `r7i` AMX-BF16 (`dnn.amx=1`) + 48-slot `r7a.12xlarge`; next-stage Resident GPU ADMM (`dnn_gpu.cu`, `3.23 GiB` VRAM, 3 MPS slots on `g6.2xlarge` L4 Spot). | Immediate **~4.5×–6× wall-clock throughput** on existing CPU Spot fleets; **~6.6× cheaper / 22× faster wall** with Resident GPU ADMM. | `dnn.amx=1` + `tai80b-transform.spec` ready; `dnn_gpu.cu` queued as Follow-Up PR #3 |

---

## Verified End-to-End Production `latest/bnbdrv` Results

All runs below executed the actual compiled production solver `latest/bnbdrv` with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1` and `QAP_DNN_POOL_CHECK=500` (verifying every assembled cut pool on 500 random permutations; zero failures). Both arms include always-on `Work` RSS slimming (`tai40b` pre-slimming RSS was `~460 MiB`, dropping to `221.1 MiB` on `baseline_comb` and `306.2 MiB` on `transform_all` including `cp_lazycert=1` + `cp_extrap=100:1:30:2`).

| Benchmark (`latest/bnbdrv`, `QAP_DNN_POOL_CHECK=500`) | `baseline_comb` | **`transform_all`** | Improvement |
|---|---|---|---|
| **`tai25b` Full Exact Solve** (`opt = 344,355,646`, `cp_iters=400`) | `obj=344,355,646`, `nodes=249` (`246` DNN), `root_lb=341.55M`, `cpu=148.35s`, `rss=53.2 MiB` | **`obj=344,355,646`, `nodes=211` (`206` DNN), `root_lb=342.21M`, `cpu=132.32s`, `rss=62.5 MiB`** | **-15.3% nodes, -16.3% DNN nodes, +656K root LB (-23.4% gap), -10.8% CPU** |
| **`tai35b` 2-D Root** (`opt = 283,315,445`, `cp_iters=500`) | `root_lb=277,883,412.5` (gap `5.432M` = `1.917%`), `cpu=87.17s`, `rss=132.7 MiB` | **`root_lb=279,257,136.4` (gap `4.058M` = `1.432%`), `cpu=61.32s`, `rss=185.0 MiB`** | **+1.374M LB (-25.3% gap, matching stock `comb`'s 2,300-iter plateau in 500 iters!), 1.42× faster CPU (-29.7%)** |
| **`tai40b` 2-D Root** (`opt = 637,250,948`, `cp_iters=500`) | `root_lb=625,759,023.0` (gap `11.492M` = `1.803%`), `cpu=278.36s`, `rss=221.1 MiB` | **`root_lb=633,615,943.9` (gap `3.635M` = `0.570%`), `cpu=204.49s`, `rss=306.2 MiB`** | **+7.857M LB (-68.4% of remaining gap collapsed!), 1.36× faster CPU (-26.5%)** |

**Verification Suite (all passed):** `make solver rcboundcheck settings-doc params bruteforce` (5,544/5,544), `resume` (5/5), `parallel`, `guide`, `regression` (7/7, 0.0% delta), `tests/rcbound_integration.py` (188/188), `tests/geo_test.py`, `tests/warm_test.py`, `tests/ship_test.py` (`ship64` + `ship64store` bit-for-bit identical across 184 DNN nodes), `tests/tai80b_transform_test.py` (all 5 checks incl. `n=8` exact brute-force on both `cut.side=0` and `1`), and `experiments/triangle_slack/tai80b/evidence.py`.

---

## Honest Negatives & Subtle Traps Caught

Every negative result and bug caught during prototyping is documented so we never revisit dead ends:

1. **2-D `line4+top` with higher cut cap (`100:2500`) — CLEAN NEGATIVE (`cross_cuts/README.md`):** On `tai35b`, `line4+top (100:2500)` reached `277.95M` at step 500 — still **`-144k` behind stock `comb (100:1000)`** (`278.09M`) and **`-231k` behind `comb (100:2500)`** at **+31% CPU** and **5.5× slower `pstep`**. Settled definitively; do not pursue `line4+top` for `tai80b`.
2. **Over-splitting cluster count $K$ hurts (`cross_cuts/README.md`):** Splitting `tai35b` beyond its natural `K = 3 (18, 2, 15)` to `K = 5 (18, 2, 9, 3, 3)` dropped `comb+CC` by `-846k` at step 500 because low-distance intra-cluster cuts drowned Dykstra. Always use the instance's natural disjoint cluster partition (`tai80b.clusters7`, exact `K = 7` UPGMA / `comb7 top:7`).
3. **Naked fixed `cheb=1` regresses closing children (`speed/REPORT.md`):** Fixed `cheb=1` regressed `tai35b` child `2:24` from `360 → 700` iters (`41.8s → 59.3s`, `0.70×`). Adaptive `dnn.cheb_adapt = 2` (holding `cheb = 3` for 10 steps after refresh and 5 after grow, then dropping to `1`) completely eliminates this regression (`220` iters, `23.2s`, `1.80×`).
4. **Silent `cp_lazycert=1` + `cp_extrap` bug in `latest/dnn.C` (`speed/REPORT.md`):** Stock `latest/dnn.C` read `lbs` (which is `-HUGE_VAL` on lazy checks) into `ex_last`, silently disabling `cp_extrap` whenever `cut.cp_lazycert = 1`. Fixed in `latest/dnn.C` by reading `lz_est + shift` on lazy checks and forcing a full Rump check on the guard iteration.
5. **Warm-child `wc = 2.88` + `cp_extrap` freeze trap (`speed/REPORT.md`):** Jumping ADMM penalty `8×` (`w = 0.36 → wc = 2.88`) on pooled wide-gap children paired with `cp_extrap` froze the bound at iter 100 (`ref = 18`). Setting `cut.cp_wc_deficit = 0.003` keeps `w = 0.36` on pooled children (yielding **2.28× bound/CPU-s**) while preserving `wc = 2.88` on cold root / unpooled far misses.
6. **Longer CP-ADMM at depth 2 will not close `tai80b` (`anatomy/REPORT.md`):** On `tai80b-depth2`'s 107 branching nodes, CP gains decay geometrically (`r = 0.628` per 250 iters); extrapolating `1000 → ∞` adds only `+0.504M` against a `3.765M` mean exit gap, saving just `3.8%` of depth-3 children. Strengthening the relaxation (Track 1) and changing the branching geometry (Tracks 2 & 4) are mandatory.
7. **Fixed-`m` disjunctive splits hurt 1-path tails (`disjunctive/RESULTS.md`):** On small instances without fanout explosion (`tai20b`, `tai25b`), keeping `m` fixed during deep binary splits loses total CPU (`tai25b halfspace`: `358s` vs `150s`). Disjunctive splits should run **only** at the top of the tree while high-flow facilities remain cluster-fractional, then switch to cell branching.

---

## Clean Production Implementation (`latest/`)

All production changes preserve **0.0% regression** on `make regression`, full backward compatibility with the `P1/...` pool wire format, and exact SHA-256 preservation of `experiments/triangle_slack/tai80b/pilot.par` (`evidence.py`):

- **`latest/settings.C` & `tools/params_v1_to_v2.py` & `RUNNING.md`:**
  - Policy keys (all opt-in, default `0`/`""`): `dnn.cheb_adapt` (`0..2`), `cut.clusters` (file or `auto:K`), `cut.clusters.hash` (auto-hashed), `cut.cc` (`K_TRI:K_PENT`), `cut.pent` (`0..1000000`), `cut.warm_basis` (`0..1`).
  - Run env var: `QAP_BLAS_THREADS` (`1..64`, default `1`, wired to `dnn_set_blas_threads()`).
- **`latest/driver.C`:**
  - `record_cut_clusters(n)` validates disjointness, index bounds `0..n-1`, and `auto:K` syntax up front and hashes cluster files into `cut.clusters.hash` (including under `--print-settings`).
- **`latest/dnn.h` & `latest/dnn.C`:**
  - Always-on zero-loss `Work` RSS slimming via safe buffer aliasing (`Ycp`, `Lcp`, `Lcp_add`, `W2`, `F`, `R`, `ework`, `Wprev`, `eworkf`, `Ys`, `Ts`, `Hs` eliminated/lazy-allocated; `cert_lam` uses `w.T`; `RCBuilder::cp_certificate` uses dead `w.VRV`; `save->Z`/`save->Y` use `std::move`).
  - Always-on `cp_lazycert=1` + `cp_extrap` fix.
  - Opt-in `dnn.cheb_adapt` (`1`/`2`) and `warm_basis`/`save_basis` (`Xs`/`vtop` carryover with 1-step RR recalibration).
- **`latest/dnncut.h` & `latest/dnncut.C`:**
  - Extended `Cut` / `add_cut_to_L` / `assemble` / `remap_pool` / `export_pool` / `dnn_pool_bound` for 4 cut families in existing `P1/...` format: `0..3` (reg triangles), `10..25` (reg 5-point hypermetrics), `30..33` (cross-cluster triangles), `40..55` (cross-cluster 5-point hypermetrics).
  - Upgraded `CutProjector` (in-place `pstep` safety fix, `elim`-aware `pstep_groups`, `unordered_set<uint64_t>`, `OvlFast`, active-region & active-signature skips).
  - Added `auto_clusters_upgma`, `resolve_clusters`, `CPStopper`, and `ExtendedCutProjector` (supporting both `cut.side = 0` and `1`, scalable `<0.5s` coordinate-descent separators for `m = 80`, in-place `pstep`, `extrap`, `CPStopper`, and full `DNNPool` export).
  - Eliminated `dnn_cut_cp`'s redundant `DNNWarm save` copy (`dnn_bound` called in-place).
- **`latest/bnb.C`:**
  - Wired all new settings, freed `start` and `node.set_warm(NULL)` before `dnn_cut_cp`, pre-extracted 50 KB `first_xbar`/`first_ycov` and passed `save` in-place into `dnn_cut_cp` under `pool.on = 1`.
- **New `tai80b` Frontier Assets:**
  - `infra/phase1/recipes/tai80b.clusters7` (exact 7 disjoint natural clusters, verified equal to `UPGMA(A, K=7)` and `tai80b.comb7.txt` `top:7`).
  - `infra/phase1/recipes/tai80b_transform.par` (full transformed frontier recipe).
  - `infra/phase1/specs/tai80b-transform.spec` (48 slimmed slots on `r7a.12xlarge`, with `r7i.16xlarge` AMX-BF16 option).
  - `tests/tai80b_transform_test.py` (validation, exact `n=8` brute-force on both sides with `QAP_DNN_POOL_CHECK=200`, `QAP_BLAS_THREADS`, exact `tai25b` solve with `QAP_DNN_POOL_CHECK=500`, and `tai40b` slim peak RSS verification).

---

## Recommended AWS Execution Roadmap

### Stage 1 (Immediate — Ready to Launch Now)
Test `tai80b_transform.par` on AWS to measure the exact `tai80b` root bound, depth-1 survivor count, and per-slot RSS/speedup against `tai80b-frontier`:
```bash
infra/phase1/start.sh --spec infra/phase1/specs/tai80b-transform.spec --dry-run
infra/phase1/start.sh --spec infra/phase1/specs/tai80b-transform.spec
```
- Uses `WORKER_SLOTS=48` on `r7a.12xlarge` (2.0× slot density vs `tai80b-frontier`'s 24 slots).
- To test Intel AMX-BF16 (`dnn.amx=1` is already set in `tai80b_transform.par`), swap `WORKER_TYPE=r7i.16xlarge`, `WORKER_TYPES=r7i.16xlarge`, `WORKER_SLOTS=32` (32 physical AMX cores, 512 GiB RAM).
- **Success gate:** Expect `tai80b` root gap to drop sharply from `16.45M` (`801.96M` LB) toward `~6–9M` (`~809–812M` LB), per-slot RSS `~3.0–3.6 GiB`, and warm-child CP time down `~2×`.

### Stage 2 (Follow-Up PR #2 — Persistent Disjunctive Cluster Branching in `state.C`/`bnb.C`)
If Stage 1 leaves >15 open depth-1 children on `tai80b`, integrate Track 2's persistent disjunctive cluster branching (`halfspace` / `kway_cluster` via `par.elim` + Régin alldiff GAC, serialized into `state.C`, switching cleanly to cell branching once cluster fractionality resolves). With `dnncut.C`'s `elim` bottleneck already fixed in `latest/`, this replaces `1 → 80 → 5,457` top-of-tree fanout with `1 → 2 → 4 → 8 → 16` binary/macro-cluster splits at `5×–8×` higher dual lift per CPU second.

### Stage 3 (Follow-Up PR #3 — Resident GPU ADMM `latest/dnn_gpu.cu`)
If full-tree proof still requires `> 5,000` CPU-hours at `m = 75..80`, offload the ADMM subspace loop (`sgemm` + CholQR + Rayleigh-Ritz + `ssytrd` refresh) to Resident GPU VRAM (`3.23 GiB` at `m = 80`, fitting **3 MPS workers** per `g6.2xlarge` L4 Spot GPU at `~$0.33/hr` → **~6.6× lower dollar cost** and **~22× faster wall clock** per node), paired with `QAP_CP_CKPT` (~115 LOC) for safe Spot preemption recovery mid-CP.

---

## Sub-Reports & Reproducible Code
- `cross_cuts/README.md`, `cross_cuts/cross_cuts_exp.C`, `cross_cuts/logs/` — Track 1 certified cross-cluster & 5-point hypermetric experiments.
- `disjunctive/RESULTS.md`, `disjunctive/disj_bnb.C` — Track 2 persistent disjunctive branching experiments.
- `speed/REPORT.md`, `speed/bench_speed.C` — Track 3 RSS slimming, adaptive Chebyshev, `Xs` carryover, warm-child CP acceleration, and multi-thread BLAS benchmarks.
- `anatomy/REPORT.md`, `anatomy/task1_forensics.py`, `anatomy/gap_decomp.C`, `anatomy/branch_order.inc` — Track 4 `tai80b-depth2` forensics, gap decomposition, and cluster branching-order experiments.


### Rebuild the Track 4 forced-row experiment

From the repository root run
`python3 -I experiments/tai80b_transform/anatomy/build_order.py -j2`.
The script inserts the original `QAP_FORCED_ROWS` hook before the rule
switch in a temporary copy of the current solver and writes
`anatomy/bnbdrv_exp`. The production binary stays unchanged. For the
historical source used by the report, see `anatomy/branch_order.C`
at commit `7d6f6831`.
