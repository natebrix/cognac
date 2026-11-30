# Cheap Branching Rules (Rules 12–15) and `sb.shortlist`

Investigation on branch `cheap-branch`: zero-cost and 2-stage cheap branching rules (Rules 12–15) plus `sb.shortlist` for DNN strong branching. `[m]` = measured.

## Rules Implemented

- **Rule 12 (`BRANCH_U_DB`):** Zero-cost smooth exponential parent-`U` score, $\sum_{b+U_{ij}<\text{cut}} \exp(-k_U U_{ij})$ with $k_U = 0.5\ln(m)/\operatorname{median}(U_{\text{open}})$. Works with or without DNN.
- **Rule 13 (`BRANCH_Y_COV`):** Zero-cost full-$Y$ squared covariance energy $\sum_{(i,j)\in\ell}\|Y_{(ij),:} - \bar{x}_{ij}\bar{x}\|_2^2$ (falls back to Rule 12 without DNN).
- **Rule 14 (`BRANCH_UDB_LA`):** 2-stage lookahead — `U_dB` shortlist + exponential QPB lookahead with self-calibrating $k = \ln(m)/\operatorname{median}(\Delta\text{QPB})$ when `branch.la_exp = 0`.
- **Rule 15 (`BRANCH_HYBRID_LA`):** 2-stage lookahead — rank-interleaved union of `y_cov` and `U_dB` (`branch.xbar_lines` per side; top-1 `y_cov` + top-1 `U_dB` at `2`) + self-calibrating exponential QPB lookahead. When the cheap bound is loose (relative gap `> 28%`) and DNN marginals are available, falls back at that node to Rule 9's 1-per-side `xbar` shortlist + 2-step lookahead so a weak QPB/GLB bound cannot override the DNN lines.

## Laptop Runner & Saved Logs

Use `run_laptop.sh` to build `latest/bnbdrv`, run one or more comparison tags with `bench/parallel.py`, and save logs under `logs/<tag>.log` (plain text, small enough to commit and push):

```sh
./experiments/cheap_branch/run_laptop.sh --list
./experiments/cheap_branch/run_laptop.sh nug30_r15 kra30b_r15 tai35b_r15
git add experiments/cheap_branch/logs && git commit -m "cheap-branch: add laptop logs" && git push
```

## Measured Laptop Runs (M2 Pro, 8 workers) `[m]`

| Instance | Tag / Recipe | Nodes | DNN CPU | SB CPU | Total CPU | Wall | Notes |
|---|---|---:|---:|---:|---:|---:|---|
| `tho30` (`149936`) | Rule 9 `xl=1` (Nov 8 baseline) | 14,822 | 4,683 s | — | 4,733 s | 653 s | `../tho30_solve/tho30_rule9_j8_m2pro.log` |
| `tho30` (`149936`) | `tho30_r15` (Rule 15 Hybrid `xl=2`) | **10,196** | 3,911 s | — | **3,953 s** | 590 s | `-31.2%` nodes, `-16.5%` CPU vs R9, no cuts |
| `tho30` (`149936`) | `tho30_r15_sb` (R15 + d1 SB `hybrid/exp=5/early=2/reuse=1`) | **8,436** | **2,882 s** | 1,176 s | 4,091 s | **562 s** | `-43.1%` nodes, `-38.5%` DNN CPU, beats R10 every-line (`8,581`) |
| `tai35b` (`283315445`) | `tai35b_r15` (pre-gate `8cc39725`, ungated) | 1,669 | 1,638 s | — | 5,941 s | 1,031 s | Regression (`90` cut phases): `U_dB` injected `c5` at d1 (`18:26`) at 42.4% QPB gap; fixed by 28% loose-bound gate |
