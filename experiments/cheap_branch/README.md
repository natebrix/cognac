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
| `nug30` (`6124`) | `g5e` Rule 9 record (Nov 16) | 1,302 | — | — | 722 s | 103 s | `../nug30_record/README.md` |
| `nug30` (`6124`) | `nug30_r15` (`c4a8c08c`, `logs/nug30_r15.log`) | **1,043** | 406 s | — | **626 s** | **90.4 s** | `-19.9%` nodes, `-13.3%` CPU, `-12.2%` wall vs `g5e` record |
| `kra30b` (`18284`) | Rule 9 baseline (Nov 8) | 1,686 | 644 s | — | 651 s | 110 s | `../kra30_solve/kra30b_rule9_j8_m2pro.log` |
| `kra30b` (`18284`) | `kra30b_r15` (`c4a8c08c`, `logs/kra30b_r15.log`) | **1,646** | **579 s** | — | **587 s** | **86.2 s** | `-2.4%` nodes, `-9.8%` CPU, `-21.6%` wall vs R9 |
| `tai35b` (`283315445`) | `tai35b_r15` (pre-gate `8cc39725`, ungated) | 1,669 | 1,638 s | — | 5,941 s | 1,031 s | Regression (`90` cut phases): `U_dB` injected `c5` at d1 (`18:26`) at 42.4% QPB gap |
| `tai35b` (`283315445`) | `tai35b_r15` (gated `c4a8c08c`, `logs/tai35b_r15.log`) | **857** | **909 s** | — | **3,005 s** | **809 s** | `-48.7%` nodes, `-50.0%` cut phases (`45`), `-49.4%` CPU vs ungated |
| `tai50b` (`458821518`) | Nov 16 M2 Pro solve (`runs_tai50b`, R9 d0–6 / R2 d7+) | 8,206 | 89,890 s | — | 247,515 s (`68.8 h`) | 11.0 h (10w) | `571` cut phases (`154,893 s`), found & proved `458,821,517` |
| `tai50b` (`458821518`) | `tai50b_r15` (gated `6e90f417`, `logs/tai50b_r15.log`) | **7,167** | **77,049 s** | — | **204,378 s (`56.8 h`)** | — (8w, resumed) | **`-12.7%` nodes, `-17.4%` CPU (`-12.0` core-h), `-19.4%` cut CPU (`516` phases)**; found & proved `458,821,517` |
| `tho40` d2 (`26:10,8:0`) | Nov 16 `comb` (Rule 9, ref) | 877 | — | — | 3,894 s | — | `tho40c` cuts baseline |
| `tho40` d2 (`26:10,8:0`) | `tho40_d2_r15` (`../sb_lab/logs/tho40_d2_r15.log`) | **809** | **1,863 s** | — | **3,372 s** | 598 s | **`-7.8%` nodes, `-13.4%` CPU** vs Rule 9 (`63` cut phases) |
| `sko42` d1 (`36:0`) | Rule 9 (`sko42-261120b`, ref) | 242 | — | — | — | — | `sko42` cuts baseline |
| `sko42` d1 (`36:0`) | `sko42_36_0_r15` (`../sb_lab/logs/sko42_36_0_r15.log`) | **202** | **919 s** | — | **1,693 s** | 361 s | **`-16.5%` nodes** vs Rule 9 (`13` cut phases) |

## Porting Recommendation for `cognac`

- **Rule 15 (`BRANCH_HYBRID_LA`) is 7 for 7** across every tested family (`tho30`, `nug30`, `kra30b`, `tai35b`, `tai50b`, `tho40` d2, `sko42` d1) and is the **only** cheap branching rule recommended for porting to `cognac`.
- Rules 12 (`BRANCH_U_DB`), 13 (`BRANCH_Y_COV`), and 14 (`BRANCH_UDB_LA`) were experimental stepping stones that Rule 15 supersedes; when porting cleanly to `cognac` (which currently ends at Rule 11, `BRANCH_SIZE_XBAR_LOOKAHEAD`), drop public Rules 12–14, keep their `u_db`/`y_cov` scoring helpers `static` inside `latest/branch.C`, and number `BRANCH_HYBRID_LA` as **Rule 12**.
- See [`docs/strong_branching_findings.md`](../../docs/strong_branching_findings.md) for the full porting plan and strong-branching review.

