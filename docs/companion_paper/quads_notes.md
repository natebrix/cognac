# Reference Notes: Hou, Nguyen, and Toh (2026) — QUADS

**Preprint:** D. Hou, T. P. D. Nguyen, and K.-C. Toh, *QUADS: An SDP-Based Branch-and-Bound Solver for the Quadratic Assignment Problem*, arXiv:2611.37131v1 [math.OC], 27 November 2026 (National University of Singapore).

These notes record the relationship between QUADS and our work (`brixius_goux_dnn_plus.tex`, `brixius_goux_dnn_bnb.tex`, and `natebrix/cognac`) for future literature integration and generous, accurate citation.

---

## 1. Explicit citations and benchmark comparison in QUADS

- **Prior Brixius/Anstreicher/Goux papers cited:** Anstreicher & Brixius 2001 `[4]` (QPB), Anstreicher, Brixius, Goux & Linderoth 2002 `[5]` (ABGL), Brixius & Anstreicher 2001 `[6]` (note: misattributed in QUADS's bibliography as "Anstreicher and Brixius"), and Brixius & Anstreicher 2004 `[7]` (Steinberg).
- **Direct benchmark against J.-P. Goux's public repository:** Section 6.2 (Table 2, p. 23, footnote 2) benchmarks QUADS against `https://github.com/jpgoux/nug30`, **commit `4dbaac3` of 31 October 2026** (an early pre-cut, pre-Rule-9/10/12, pre-strong-branching snapshot).
  - On 4 CPU cores on `nug30`, that Oct 31 snapshot took 421K nodes / 3,932.4 s vs. QUADS's 2,841 nodes / 417.8 s.
  - For comparison, current `cognac` (with $\mathrm{DNN}^+$ regional cuts and Rule 11) solves `nug30` in **856 nodes / 82.8 s on an 8-core M2 Pro laptop (587 CPU s)**—fewer nodes and less wall time than QUADS's 4-core CPU run, and close to QUADS's **67.2 s** on 16 Xeon cores + **2 NVIDIA RTX 6000 Ada GPUs** (2,788 nodes).

---

## 2. Prior art vs. components mirroring our Oct 28–31, 2026 work

**Shared prior art outside both groups:**
- The general trace-penalized any-iterate dual formula $\min_{Y \in \mathcal{P}} \langle L + Z, Y \rangle - (m+1)\lambda_{\max}(V^T Z V)$ is prior art in **Graham et al.** (arXiv:2006.01529 §3.3.1 eq. (3.7); *INFORMS JOC* 2022), who state it is valid at every iterate $Z^k$ over the separable gangster+box set $\mathcal{Y}$, and in **de Meijer, Sotirov, Wiegele, and Zhao** (arXiv:2205.06788 eq. (32); *COR* 2023), who attribute the form to Li–Pong–Sun–Wolkowicz.
- **Graham et al.** also include an unimplemented remark (after Prop. 2.8 in arXiv:2006.01529) noting that the polyhedral set could be strengthened by restricting each row/column (ignoring the first) to be a multiple of a vectorized doubly stochastic matrix—the exact polyhedron that both our code and QUADS realize via Gilmore–Lawler.

**Specific implementation/algorithmic components in QUADS Sections 3 and 5.1 that mirror our Oct 28–31 work (without citing Goux or Brixius there, despite Section 6.2 benchmarking `jpgoux/nug30` commit `4dbaac3` of 31 October 2026):**

1. **Gilmore–Lawler evaluation specifically at the $W$/$R$-step implied multiplier (QUADS Sec. 3.2, eq. (3.8), p. 12; Contribution 2):**
   - Evaluates $\varphi_0(Z) = c_0 + \mathrm{GL}(L + Z) - (m+1)t$ at the $W$-step implied multiplier $Z = Z^k + \beta(Y^k - W^{k+1})$, avoiding an extra NSD projection.
   - Matches `brixius_goux_dnn_plus.tex` Sec. 3.1 (eqs. (8)–(10)): $s + \mathrm{GL}(L + Z') - (m+1)\lambda$ at $Z' = Z + \beta(Y - VRV^T)$.
2. **Mixed-precision certification with Lanczos + Rump's Cholesky criterion (QUADS Sec. 5.1; Contribution 6):**
   - Runs ADMM in single precision and evaluates the certificate in double precision at $\mathrm{sym}(Z)$ using a Lanczos estimate $\hat{\lambda}$ verified by Rump's (2006) Cholesky test on $\hat{\lambda}I - PZP$ plus explicit rounding margin $\rho$, and dual-feasible LAP potentials.
   - Matches `brixius_goux_dnn_plus.tex` Sec. 3.1–3.2 and Appendix A.
3. **Chebyshev-filtered partial subspace iteration on the smaller sign side (QUADS Remark 3.2, p. 10):**
   - Tracks whichever sign side of $PMP$ has fewer eigenvalues, reconstructs $S_+ = S - S_-$ when the negative side is smaller, and refreshes periodically with a full eigendecomposition.
   - Matches `brixius_goux_dnn_plus.tex` Sec. 3.2.
4. **Geometric-tail (Aitken) early termination with confirmation zone (QUADS Sec. 3.3, p. 12):**
   - Uses $\Delta_1 = \max(0, h_k - h_{k-w})$, $\Delta_2 = \max(0, h_{k-w} - h_{k-2w})$, three-branch ratio $\kappa = \min\{\Delta_1/\Delta_2, \bar\kappa\}$ (if $\Delta_2 > 0$), $\bar\kappa$ (if $\Delta_2 = 0 < \Delta_1$), or $0$ (if $\Delta_1 = \Delta_2 = 0$), optimistic factor $\xi > 1$, and confirmation zone $\theta - h_k \le \tau_{\mathrm{gap}}\max(1, |\theta|)$ requiring a second failure near the cutoff.
   - Matches `latest/dnn.C:2094-2112` formula-for-formula (the confirmation zone `dnn.gu_zone` was ported into `cognac` from `jpgoux/nug30` journal item D6 of 31 October 2026).
5. **Parent-to-child dual warm start $Z_c^0 = T^T \hat{Z} T$ (QUADS Sec. 3.4, eq. (3.9)):**
   - Algebraically identical to our dual multiplier transfer (their primal transfer uses a simpler unconditioned principal-submatrix projection onto $K_{2c}$ rather than conditioned rescaling).
6. **QPB + DNN hierarchy and DNN-marginal line refinement at depths $\le 2$ (QUADS Sec. 2.2, 4.5).**

---

## 3. Genuinely novel and distinct contributions of QUADS (to credit generously)

1. **DNN-multiplier dual fixing ($f_a^1, g_a^1$) + perfect-matching propagation + SDP shrinking (Sec. 4.1, Prop. 4.1, Cor. 4.2, Fig. 3):**
   - Overcomes the outer-LAP complementary-slackness zero-elimination barrier by computing two stronger child bounds from $\hat{Z}$: $f_a^1$ (exact residual-LAP minimum with $X_a = 1$) and $g_a^1 = c_0 + \mathrm{GL}(T^T(L + \hat{Z})T) - (m+1)t$ (full inner+outer GL bound on the child's transferred lifted matrix, in $O(m^5)$ via shortest paths on inner LAPs).
   - Propagates exclusions via perfect-matching checks and **deletes excluded assignments from $Y$**, shrinking the SDP cone dimension deeper in the tree (e.g., $10\times$ fewer nodes and $6\times$ less time on `kra30a`). *Worth testing in `cognac` in future work.*
2. **Root-only aggregated level-2 RLT / ST-inequalities via facility $k$-medoids clustering (Sec. 4.2, Prop. 4.4–4.5):**
   - Partitions facilities by $k$-medoids on flow matrix $A$, separates aggregated Jünger–Kaibel ST-inequalities at the root via dual coordinate ascent, and freezes them into $L_\mu$ for the entire tree (leaving below-root separation to future work).
   - Distinct from and much weaker than `brixius_goux_dnn_plus`'s dynamic regional location triangle cuts in CP-ADMM on large clustered and grid instances: QUADS needs **180,000 nodes / 8,129 s** (16 Xeon cores + 2 RTX 6000 Ada GPUs) on `tai35b` vs. `cognac`'s **922 nodes / 1.47 CPU-h** (4 CPU cores), and does not solve `sko42`, `tho40`, `wil50`, `tai50b`, or `tai60b` (its largest non-root solve is `tai40b` in 161 nodes / 272 s).
3. **Broad automated structural reductions for general QAPLIB families (Sec. 4.3–4.4):**
   - Zero-flow facility elimination; automatic automorphism-group detection, orbital branching, and Margot isomorphism/dominance pruning; symmetry block-diagonalization of the PSD cone ($1+m^2 \to 1+Km$, Prop. 4.8); greedy flow-clique decomposition bound (closing `esc16*`, `esc32e/g/h`, `esc64a`, `tai64c`, `esc128` at the root in 0.1–1.7 s); and root level-1 RLT dual ascent (closing `lipa50a`–`lipa90a` at the root).
4. **Matrix-free $O(N^2)$ projector $P$ + formal proofs (Sec. 3.1–3.4):**
   - Avoids explicit Householder basis $V$ by using $P = \frac{1}{m+1}\hat{e}\hat{e}^T + \mathrm{diag}(0, J\otimes J)$ and folds arrow equalities $Y_{pp} = Y_{0p}$ into $K_2$ via closed-form triple averaging.
   - Gives clean formal proofs of **Theorem 3.5** (exact tightness $\varphi_0(Z^*) = v^{\mathrm{DNN}}$ via Fenchel duality) and **Proposition 3.6** (exact KKT fixed-point warm-start property when $Y^*_{aa} = 1$).
5. **Near-threshold binary assignment branching ($X_a = 1$ vs. $X_a = 0$ with orbital exclusion) (Sec. 4.5)** and **adaptive depth-mean bound gating + heuristic rounding/tabu search + best-first search (Sec. 2.2–2.3).**
6. **Hybrid multi-core CPU + batched GPU parallelism (Sec. 5.2):**
   - Batches multiple same-size nodes onto 2 NVIDIA RTX 6000 Ada GPUs in single precision while CPU threads compute double-precision certificates concurrently; solves 104+ QAPLIB instances across all families on one workstation.

---

## 4. Suggested framing when citing QUADS in `brixius_goux_dnn_bnb.tex`

- Position QUADS and `cognac` as **complementary recent advances in certified SDP/DNN branch-and-bound**:
  - Credit QUADS generously for its breadth across QAPLIB (104+ instances on one CPU+GPU workstation), its DNN-multiplier child dual fixing + SDP shrinking, its automated symmetry/block-diagonalization/clique reductions, its formal tightness and KKT warm-start theorems (Thm. 3.5, Prop. 3.6), and its batched GPU architecture.
  - Contrast clearly with our focus on **dynamic regional cutting planes inside CP-ADMM throughout the tree**, **$\mathrm{DNN}$ strong branching and exponential/covariance branching rules**, and **scaling to previously open $n = 40$–$60$ dense grid and clustered instances** (`tho40`, `wil50`, `tai50b`, `tai60b`, plus `sko42`), where root-only frozen facility cuts leave orders-of-magnitude larger trees (e.g., `tai35b`: 922 vs. 180,000 nodes).
  - Note factually that QUADS's benchmark of Goux's code used the early 31 October 2026 `jpgoux/nug30` release prior to regional cuts, Rules 9–12, and strong branching.
