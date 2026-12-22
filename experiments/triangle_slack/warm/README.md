# A five-second test at the Taillard cut-phase handover

**Keep the reduced costs of both levels of the Gilmore–Lawler certificate.** On these selected warm children a search using them pruned five of the nine nodes still open. Spending five more CPU seconds on CP-ADMM pruned none. The original regional triangle-slack search also pruned none. The test with 40 free assignments gained 200,000.83 before the deadline, leaving a gap of 54,021.05.

## Results at handover

[Staged search and paired CP controls](staged.csv) · [Repeated 40-free test](repeats.csv)

Two of eleven children were pruned by the frozen pool before comparison. No arm gets credit for them. The [staged search](residual.py) used 6.04 additional CPU seconds across all nine remaining nodes, including the timed-out final stage. The five prunes cost 0.84 CPU seconds in total. All three known-solution-path controls reached the known objective and stayed open.

| Instance | Free | Child fix | Initial gap to cutoff | CP gain in 5 s | Staged gain | Extra CPU s | Result |
|---|---:|---|---:|---:|---:|---:|---|
| tai50b | 20 | 43:45 | 2,523.61 | 0 | 2,523.56 | 0.045 | optimum path |
| tai60b | 21 | 37:22 | 26,784.11 | 0 | 26,785.06 | 0.051 | pruned |
| tai60b | 21 | 37:14 | 24,685.16 | 0 | 24,685.11 | 0.051 | optimum path |
| tai60b | 25 | 30:16 | 16,421.25 | 1,696.26 | 16,422.20 | 0.092 | pruned |
| tai60b | 25 | 30:7 | 33,459.40 | 0 | 33,459.35 | 0.094 | optimum path |
| tai60b | 30 | 25:9 | 28,449.57 | 19.53 | 28,450.52 | 0.200 | pruned |
| tai60b | 30 | 21:9 | 32,893.98 | 1,031.13 | 32,894.93 | 0.179 | pruned |
| tai50b | 34 | 38:44 | 32,865.92 | 611.10 | 32,866.87 | 0.318 | pruned |
| tai60b | 40 | 34:1 | 254,021.88 | 754.90 | 200,000.83 | 5.010 | open |

**Why use stages?** The 40-free case timed out when targeted directly at the cutoff. After seeing that result, I tried intermediate targets on that same case and then ran a single shared five-second budget. Start at the smaller of the pruning target and the ceiling of the baseline plus 100,000. Raise the target by 50,000 each time, capped at the pruning target. Each stage reuses the same LAP reductions. Only a completed search emits a bound. The other eight nodes have small enough gaps to take one stage.

On the largest node all three timed runs completed targets of 608,061,033, 608,111,033 and **608,161,033**, then timed out trying 608,211,033. The largest completed stage evaluated 608,931 permutations. Reversing the assignment sides and recomputing all LAPs gave the same count and bound. Stage counts in the CSV refer to the last completed stage. Times include the interrupted work and process cleanup. The step sizes were chosen on this example, so the repeats test timing stability only.

**Which terms matter?** The original mask search had eight timeouts and one gain in 41.19 CPU seconds. In the direct reduced-cost comparison, outer costs alone closed the same five nodes. On the eight completed targets, adding the inner pair terms cut the number of visited search nodes from 1,166,384 to 1,257. Input conversion and LAP setup dominated much of the elapsed time. Adding explicit triangle penalties to the pair terms changed none of those eight search counts. All direct variants timed out on the largest target.

**What to test next.** At handover, try a short reduced-cost search using the existing CP certificate before branching. Measure it on a held-out sample with 40–50 free assignments using the real warm ancestry, including nodes far from cutoff. The archived off-path screen at a 100,000 gap covers only 0.62% of tai50b CPU and 0.31% of tai60b CPU with at most 34 assignments free. With up to 45 free those shares rise to 14.76% and 10.06%. These are historical descendant costs, not speedup estimates. This experiment measures extra work at selected nodes and does not measure total tree time or establish feasibility for tai80b.

## What the experiment measures

[Cases](cases.csv) · [Historical coverage](screen_sizes.txt) · [Triangle search](masks.csv) · [Reduced-cost search](results.csv) · [Independent checks](verification.txt)

The first ten children are five sibling pairs from the archived `tai50b-261211-cp` and `tai60b-261205` runs. Both siblings had historically reached branching. I chose pairs with 20, 21, 25, 30 and 34 free assignments, including known-solution controls. After seeing the first small-node results I added one harder off-path `tai60b` child at 40 free assignments. This is a deliberately selected sample. Every row uses the original zero-based location-to-facility orientation. The published permutation is only used to label cases and check the result.

There were no archived warm states. The [scratch driver](collect.patch) starts each selected parent cold with 300 DNN iterations and a cut phase. Siblings share its final state rounded to fp32 and its pool. Each child uses `dnn_warm_child(...,2)`, a maximum of 300 iterations of `dnn_pool_bound` with the surviving cuts frozen, then `dnn_cut_cp` with the remapped parent pool. It honors the recorded cutoff, best known value plus 0.05. Any child containing that solution **must** stay open. The reported pruning threshold is the next integer above the cutoff. A result at that threshold states that no improving completion is possible. It need not be the child's exact minimum.

The parameter files supply the regions and motivate the schedules. The probe uses their 2,400-iteration handover for tai50b and 1,000 for tai60b, `w=0.36,wc=2.88`, separation every 100 iterations, and tai50b's two sweeps, 150,000 switch and extrapolation. The diagnostic settings in the patch take effect after the driver's initial settings dump. Full certification every ten iterations and exact inner assignments are intentional. Lazy certification, early give-up, retries, QPB and inherited information from above the selected parent are absent. Regenerated gaps differ from the archived ones.

**Paired controls.** At the scheduled check the driver saves the current certificate, its own cut multipliers and its polyhedral cost matrix before any extrapolation guard restores an earlier state. It then continues the same solve for at least six more CPU seconds or until it terminates. The baseline is the maximum of the parent bound, the child's frozen-pool solve and the child's running CP best at handover. Using the current certificate alone would overstate gains on several children.

Each postprocessor gets a separate five-second wall limit. A timeout discards the incomplete stage and retains only previously completed bounds or the baseline. CPU totals charge failed attempts. The CP control uses the last available running best within the actual CPU spent (`cp_used`) and within five CPU seconds (`cp_limit`). Both fields are gains. The checks are discrete, so a very quick search can finish before the next CP certificate. There is no interpolation. The common cost of reaching handover and the diagnostic snapshot writes are excluded. Reported reduced-cost times include reading the dense matrix, preparing the subprocess input, recomputing all assignments and searching. Compressed replay skips the assignment work. Times are single observations with one BLAS thread on the shared Linux machine.

## From one certificate to a search

Take the polyhedral part of the DNN+ certificate in [Proposition 6](https://arxiv.org/pdf/2612.09820). Let `M` be the matrix read by `cert_poly` in [dnn.C](../../../latest/dnn.C), including the current cut term and scaled dual. Let `s` be the current shift after subtracting the cut right-hand sides, `d` the full certificate margin, and `y` the lifted permutation vector including the leading one. For every completion,

    f(π) ≥ s − d + yᵀ M y + P(π).

`P` is the nonnegative triangle slack from the [original experiment](../README.md). For an integer calculation set `A = floor(256 M)` entrywise and `b = floor(s − d − 1)`. The additional one-unit reserve is conservative. The entries selected by a permutation have nonnegative coefficients. Rounding them down preserves the inequality.

For each assignment r solve the inner LAP on the compatible entries of row r of A. Let its minimum be hᵣ and its reduced costs be vᵣₜ. The outer LAP has costs `A[r,0] + A[0,r] + A[r,r] + hᵣ`. Write uᵣ for its reduced costs and G for its minimum plus A[0,0]. If S is the set of selected assignments, each inner and outer permutation consumes each dual potential exactly once. Consequently,

    yᵀ A y = G + Σ(r ∈ S) uᵣ + Σ({r,t} ⊂ S) (vᵣₜ + vₜᵣ).

All individual and pair terms are nonnegative. The two directions both matter, even for symmetric costs. For integer target K only completions paying at most `256 (K − 1 − b) − G` in reduced costs need an exact QAP evaluation. The search takes the object with the fewest affordable cells, charges its current cost and transfers its pair costs to remaining candidates. A sum of minima over unassigned rows and a check that every cell is still reachable give cheap pruning. The result is the smaller of K and the cheapest survivor. The integer GL value divided by 256 must be within `(m+1)²/256` of the matching floating point polyhedral value, allowing a small check tolerance. The code checks this separately.

- `both` uses outer and inner reduced costs.
- `outer` drops the pair terms. This isolates how much the inner costs reduce the search. It still pays the same LAP setup in this diagnostic.
- `both+triangles` also charges the down-rounded triangle slack once a second member fixes its penalty as a function of the last member. All three arms use the CP-modified objective. Dropping the explicit slack does not remove the cuts from that objective.
- [replay.py](replay.py) runs the original region-mask search with within-class centering, one GL check per split and an integer slack target sufficient to clear the cutoff, measured from the matching current certificate.

The integer search depends on the validity of Cognac's existing floating point certificate, including its margin and matrix orientation. There is no independent SDP recertification. A production implementation would need to bind the matrix and margin to the same fully certified iterate, account for rounding of any reused LAP potentials and fail closed on interruption. The original scratch code supported up to 40 free assignments. The [held-out test](../heldout/README.md) extends that to 50, still for trusted inputs. It leaves production pruning untouched.

## Reproduction

From the repository root, with Python, NumPy, GCC and C++17, the archived cases can be replayed directly.

```sh
d=experiments/triangle_slack/warm
work=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
g++ -O3 -march=native -std=c++17 "$d/residual.cpp" -o "$work/rc"
g++ -O3 -march=native -std=c++17 "$d/../slack.cpp" -o "$work/slack"
python3 "$d/check_residual.py" "$work/rc"
python3 "$d/../test.py" "$work/slack"
python3 "$d/residual.py" "$work/rc" t60m30
python3 "$d/residual.py" "$work/rc" t60m40 --staged
python3 "$d/replay.py" "$work/slack" t60m30
python3 "$d/verify.py" t60m30 --compare "$d/results.csv"
python3 "$d/screen_sizes.py"
```

Omit the case names to run the whole manifest. When checking the complete set with `verify.py`, use `--compare "$d/results.csv"` to skip enumeration of the timed-out full target. The direct Python check branches on cells, re-evaluates the original QAPLIB objective, checks surviving leaf counts and recovers the known permutations on their paths. Its raw mode also samples 128 random completions per matrix. The separate test suite covers 126 small synthetic cases by enumeration. The small `.rc.gz` files store G, every outer reduced cost and the relevant pair costs for that goal. Pairs whose two outer costs already exceed the budget are omitted. Pair costs above budget are capped at budget plus one. Replay these files only with their matching inputs and goals. The CSV records the full runs, including dense input processing.

For fresh certificates and full timings, use a disposable build of Cognac with its usual BLAS configuration (see [makefile](../../../latest/makefile)). Collection can take several minutes per parent. The dense files are native little-endian signed 64-bit integers and are kept outside the repository. The additional raw check uses SciPy to recompute every LAP and directly evaluates the dense quadratic form on completions.

```sh
git archive fc6f60b1 latest | tar -x -C "$work"
git -C "$work" apply "$PWD/$d/collect.patch"
make -C "$work/latest" dnntest
python3 "$d/collect.py" "$work/latest/dnntest" "$work/fresh" t60m30
python3 "$d/residual.py" "$work/rc" t60m30 --raw --data "$work/fresh"
python3 "$d/residual.py" "$work/rc" t60m30 --raw --data "$work/fresh" --save-cache
python3 "$d/verify.py" t60m30 --raw --data "$work/fresh"
python3 "$d/residual.py" "$work/rc" t60m40 --staged
python3 "$d/replay.py" "$work/slack" t60m30 --data "$work/fresh"
```

To recheck the large intermediate target, collect `t60m40` into the same fresh directory, run `residual.py` with `t60m40 --staged --raw --data "$work/fresh"` and save its CSV. Pass that CSV to `python3 "$d/transpose.py" "$work/rc" "$work/fresh" path-to-staged.csv`. This is an independent ordering check with a separate verification budget.
