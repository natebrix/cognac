# Can the positive triangle multipliers pay for a stronger bound?

**December 15, [regional flow inside DNN](regional_flow/)** · The
conditional tai80b inequality separates a fractional point surviving
all side-0 triangles. Fixed pricing gained 6.41 million by CP step 12
at the root. Neither 24-free restriction gained at step 1,000. The
[three full checkpoints](regional_flow/#full-pilot-checkpoints) all
have positive slack, including the child with facility 49 outside.

**December 15, [tai100b pilot](tai100b/)** · A lower bound on the flow
across a six-location region raised the root QPB by 39.07 million on
tai100b and 20.13 million on tai80b at the best tested weights.

**December 15, [two million visits](probe_budget/overnight_results.md)** ·
On tai60b, 48 proofs moved earlier and 37 more nodes closed during
live checks. On sko42, 844 proofs did not cover the cost of misses.
[Independent verification](probe_budget/coverage/) covers the short line.

**December 15, [tai60b at 36%](selective/threshold/p36.md)** · The full
solve took 60.10 CPU hours, down from 63.53. Fourteen shorter lines
removed 119 leaves. The audit checks both proposed live probe budgets
against all 98 successful checks and compares signals within siblings.

**December 14, [live probe budgets](probe_budget/)** · At CP step 250
the fresh certificate weakened in 23 of 23 tai60b cases and improved
in seven of seven sko49t siblings. Two local rules adapt the visit
allowance. The run collector now saves the inputs for replay.

**December 14, [frontier review](frontier_review/)** · Two-sided screening
removed eleven more children on two warm sko49 lines. Four 56-free
tai60b replays compare local probes with transferred certificates.

**December 14, full tai60b solve** · [Selective retry audit](selective/full_solve.md)
records a drop from 71.73 to 63.53 solver CPU hours. The new tree
omitted 145 children and 32 descendants. All 858 shared nodes kept
their outcomes and branch choices. Coordinator wall rose by 5m 45s.

**December 14, matched solves** · [Selective child retries](selective/) cut
total solver CPU from 498.29 to 450.74 seconds on a 40-free tai60b
subtree. The four-way comparison favors retrying limited children and
keeping the staged parent search. Both new controls default to off.

**December 14, certificate replay** · [Joint RC and true-QAP search](joint/) proved two additional
Taillard parents. A fixed-line simulation reduced 13 unresolved children to
two for 12.4 additional search CPU seconds. See the [cell masks and cold
DNN tests](global_cells/), [parent target schedules](stage_trials/) and
[tai80b peak result](tai80b/README.md#peak-analysis).

**Scaling beyond 60 assignments** · [tai80b evidence and pilot plan](tai80b/) records the root gap, memory requirements and the current search limit.

**Child solutions** · [Reusing a completed child search](child_witness/) checks the permutation and can close a child that previously returned to the stack. We compare total solver CPU first and elapsed time second. For nug30 record attempts, elapsed time takes priority.

**Solver implementation** · [Two-level reduced costs after CP-ADMM](production/README.md) includes a full tai25b laptop comparison, selected tai50b and tai60b tests and a matched tai50b cloud spec. Both budgets default to zero.

**Held-out Taillard comparison** · [Two-level bounds and lookahead](heldout/README.md) pruned six of eight selected warm nodes with 40–50 free assignments. The separate lookahead test ruled out 341 of 354 children.

**Pilot** · The [five-second warm-child study](warm/README.md) found a stronger use of the same certificate. Retaining the inner and outer LAP reduced costs pruned five of nine selected open children. See that study for the later comparison against triangle slack alone.

The most promising use in this sample is **a short search over cluster assignments on Taillard b nodes**. In a fresh tai25b root run it closed a 527,061.73 gap in 9.31 additional CPU seconds. At the tai30b root even a 10,000-unit attempt exceeded the ten-second wall limit. On the sko49 depth-three probe it moved the even lower bound from 23,372 to 23,374. The 23,384.05 cutoff was still out of reach.

The original results below are offline checks on matching pools and certificates from Cognac at 5c7231c3. They include a combinatorial search after the DNN+ check. The nodes were selected to probe specific cases.

## Results

[All attempts and timeouts](results.csv) · [Inputs and zero-based fixes](cases.csv) · [Raw CP logs and terminal pools](data) · [Historical tree screen](screen.txt)

| Case | CP check | Before | After | Extra CPU seconds |
|---|---:|---:|---:|---:|
| tai25b root | 2,000 | 343,828,584.27 | **344,355,646** | 9.31 |
| tai25b depth 3, optimum path | 2,000 | 344,322,102.85 | **344,355,646** | 0.11 |
| tai30b root | 2,000 | 636,618,453.52 | timed out | 10 s wall limit per call |
| tai30b depth 3, optimum path | 1,500 | 636,757,047.72 | 636,857,047.72 | 3.94 |
| tai30b depth 3, off path | 1,000 | 636,676,105.09 | 636,776,105.09 | 3.57 |
| tai35b depth 3, optimum path | 1,500 | 281,388,121.53 | timed out | 10 s wall limit per call |
| s42a, depth 8 | 800 | 15,798.20 | 15,799.20 | 3.38 |
| s42b, depth 8 | 1,150 | 15,796.24 | 15,797.24 | 1.57 |
| s42c, depth 9 | 910 | 15,809.115 | **15,810.115** | 0.87 |
| same, higher budget | 910 | 15,809.115 | **15,812.115** | 4.17 |
| sko49 depth 3 | 800 | 23,370.138 | 23,372.138 | 4.21 |

The table shows selected budgets. The two s42c rows clear the even-objective cutoffs for incumbents 15,812 and 15,814 respectively. On sko49 the minimum weighted slack by itself was 0.751926. A follow-up delaying GL until eight regional splits instead of four got +2 in 2.05 CPU seconds and +3 in 14.41 seconds ([log](late.txt)). Both gains give the same rounded lower bound. The +14 attempt required for pruning timed out. The full tai25b root result took 936,233 GL checks and 126,000 direct objective evaluations. The reported time includes both.

**How much does ordinary CP buy for the same time?** The longer controls repeat the same cold starts and reach the same check values. Differences between timestamps within each longer run give the CPU cost of continuing CP. This comparison excludes machine-to-machine timing differences but concurrent jobs and single-run noise remain.

- [tai25b root](data/tai25b-long.log) gained 114,305 in 9.64 s from checks 2,000 to 2,700. Even 3,200 iterations reached only 343,986,499.23. For the shorter run, uncut + CP + slack CPU was about 4.14 + 28.84 + 9.31 = 42.29 s.
- [tai25b depth 3](data/tai25b_f3-long.log) reached a running best of 344,344,917.29 at 3,500 or earlier. The extra 1,500 iterations cost 26.48 s and still left a gap.
- [tai30b depth 3](data/tai30b_f3-long.log) gained 31,293 in 4.42 s after check 1,500. It took 13.53 additional seconds to get +100,215. The full 360,066-unit slack attempt timed out.
- [s42c](data/s42c-long.log) first cleared 15,810.05 at check 980, 4.96 CPU seconds after check 910. The 910 stop was selected to be close to that cutoff.

**Which part matters?** On every Taillard case tested for improvement, a feasible permutation pays zero triangle slack. Run [witness.py](witness.py) for direct evaluations. A tai35b completion costing 11,404,835 more than the optimum pays zero penalty. The exact objective bound on the remaining assignments is essential. Both T=10,000 and T=100,000 timed out on that node. On tai25b depth 3, letting every mask through by setting the slack cap above the sum of all multipliers took 699,010 GL calls and 11.43 CPU seconds to reach the same bound, versus 4,529 and 0.11 s with the slack filter. At the root the unfiltered control exceeded 15 wall seconds. Searching with the slack filter and direct enumeration alone exceeded 15 s on both nodes. See [controls.sh](controls.sh). The enumeration-only arm also uses the original pool order.

## What changes in the certificate

In [Brixius, Proposition 6](https://arxiv.org/pdf/2612.09820), take one certified iterate with value ℓ and multipliers μ. For each integer completion π define

    P(π) = Σ μ_t (h_t − ⟨G_t,Y(π)⟩).

The spectral and GL terms lower-bound the modified objective, hence f(π) ≥ ℓ + P(π) pointwise. For a budget T, it suffices to lower-bound the original cost over permutations with P < T. If that lower bound is Q, the combined lower bound is min(ℓ + T, Q). Take Q = +∞ on an empty set. A timed-out call returns no bonus.

Each triangle pays zero or its multiplier. Flip the apex membership bit for types 0–2, leave type 3 unchanged, and charge when all three resulting bits agree. Enumerate membership masks with the correct cardinality and cost below T. Within each region prune by the penalties already paid and the cheaper of the two forced totals for each undecided bit in otherwise decided clauses. During the join split each membership class into its inside and outside parts. Require equal object and cell counts for every resulting class, including intersections of three or more regions. For large lists generate all compatible extensions directly. The search remains exponential.

### Restricted Gilmore–Lawler check

For each partial join, its membership classes restrict a permutation to bijections between the object and cell sets of corresponding classes. Include fixed pairs as singletons. For each allowed i → a, lower-bound the ordered contribution of i by the oppositely sorted dot products of outgoing flows and distances within each class, excluding i and a, and add the diagonal separately. Solve one integer LAP on these costs in each class.

A useful tightening for highly clustered distances is to subtract a per-column center from each off-diagonal distance block. For origin class H and destination b use the mean distance from the cells of H to b, truncated to an integer. The removed cost is exactly linear. Assigning j to b adds back the center times the sum of flows from H to j. This removes much of the between-cluster variation before rearrangement. For symmetric distances use A + Aᵀ and round the doubled lower bound up after division by two. That transformation preserves the original ordered, possibly asymmetric objective. The unselected assignments inside terminal classes are fully enumerated unless a GL check has already pruned the class.

The optional `--within` flag also centers columns inside the same class. Subtract the mean over all *other* cells and use the incoming flow from all *other* objects in the class for the linear term. Keep the diagonal cost unchanged. A singleton needs no shift.

The [paired follow-up](within.txt) lifted the ten-second limit. At depth three this reduced the number of GL checks for +10,000 on tai35b from 699,136 to 503,512 (13.40 to 8.67 CPU seconds), and for +100,000 on tai30b from 332,806 to 210,654 (4.11 to 2.56 s). At the tai25b root the number of checks rose from 936,233 to 1,186,468 for the full gap (8.94 to 11.33 s). These figures use the same pools and targets as the main table. The default remains centering between classes only.

On a separate follow-up with `--within`, the tai30b root gained 10,000 in 26.53 CPU seconds. The tai35b depth-three attempt at +100,000 still exceeded 65 wall seconds in the exploratory build. The smaller gains do not change the scaling concern.

The GL target is ceil(ℓ) + T. A pruned class contributes its GL lower bound to Q. A lower Q than this target is safe. The implementation retains the minimum across both pruned classes and visited leaves. It sorts regions by descending total weight in GL mode. GL starts after the first split on clustered instances and the fourth split on grids in results.csv.

### Numerical and scope limits

Only combine the terminal **cp it** certificate with the matching P1 pool. An earlier running best with different multipliers cannot be used in its place. There is no extrapolation, lazy CP check or pool inheritance in this probe. The replay checks iteration, active count, orientation and hᵀμ. It trusts the data pairs and Cognac's floating-point safeguards. It does not independently recertify the SDP bound. Positive P1 weights are stepped down before scaling by a million, stepped down again and truncated to integers. For production use the actual multipliers from the same certificate, with directed rounding, an atomic snapshot and a downward final sum. Never use a partial search as a certificate.

The standalone code supports at most 64 original indices per side, integer two-matrix QAPLIB files with magnitudes up to 10⁶, and trusted P1 triangle pools. It does not yet support tai80b. The fixed assignments are included in the original objective. The production solver is unchanged.

## Instance selection and interpretation

The [run history](https://nathanbrixius.com/projects/qap/runs) motivated using real nodes from the solved families. The sko42 cases are selected from infra/phase1/runs/sko42-261202-r12/nodes.txt.gz. A and B historically finished near cutoff. C was selected for a short phase and sampled at the first check above 15,809.1. The sko49 probe uses node 1 of experiments/sko49_feasibility/NOTES.md with pairs reversed for sko49t.dat. All four grid probes use flows first. The Taillard probes use distances first and the existing comb regions. The on-path fixed pairs come from the QAPLIB solutions. The tai30b off-path node is consistent with a permutation only 6,644 above optimum, swapping cells 26 and 29 of that solution. The tai25b off-path control already cleared the cutoff in plain DNN and has no slack budget.

These are cold probes with a 300-iteration uncut start. There are no inherited warm states, live branching decisions or production handover policy. The test driver sets CP parameters separately after the initial settings dump. A full search would encounter different states.

[screen.py](screen.py) measures the CPU in the union of strict descendants of historical branch nodes whose recorded cut bound was within T of cutoff. On sko42-261209-sbd2, T=3 covers only 0.405% of trace CPU. At T=100,000, the corresponding shares on tai50b-261211-cp and tai60b-261205 are 24.50% and 51.70%. These are optimistic opportunity counts. They ignore failed attempts, incumbent changes, nodes containing improving solutions and how often that gain can actually be obtained.

I would prioritize paired warm-node replays on tai50b and tai60b, selecting nodes by the number of low-cost cluster masks and charging unsuccessful attempts. For sko49, test saving the tail of a cut phase. A two-unit improvement at handover alone looks too small to change its economics.

## Reproduction

Use the repository root as the working directory. The saved logs and pools suffice for replay. Results were obtained on Linux x86-64, AMD EPYC 9V74, GCC with -O3 -march=native, one BLAS thread per solver and SciPy's bundled 32-bit OpenBLAS. Independent jobs shared the machine. Each row records one run.

```sh
d=experiments/triangle_slack
g++ -O3 -march=native -std=c++17 "$d/slack.cpp" -o /tmp/tri-slack
python3 "$d/test.py" /tmp/tri-slack
python3 "$d/witness.py"
python3 "$d/screen.py"
python3 "$d/run.py" /tmp/tri-slack tai25b_f3 s42c
python3 "$d/run.py" /tmp/tri-slack sko49-d3 --timeout 20
(cd "$d" && bash controls.sh /tmp/tri-slack)
(cd "$d" && bash within.sh /tmp/tri-slack)
```

Omit case names to replay the entire manifest. Each attempt in results.csv has a 10-second wall limit per standalone call, except sko49 with 20 seconds. CPU is user + system from the subprocess, excluding the separate diagnostic minimum-slack run. The columns checked, gl_calls and pruned count direct objective evaluations, restricted GL calls and GL-pruned partial joins. A timeout gives no bound. Values in bound are truncated downward to three decimal places. CPU load can affect timeouts, particularly the tai25b root. A separate direct attempt at the tai30b root with T=498660 also exceeded 85 wall seconds. The minimum-only diagnostic can time out even with a zero-cost witness, as a larger cap makes initial mask generation more expensive.

To regenerate a pool, copy the source to a scratch directory and patch only its test driver. Have the repo's recommended BLAS installed as described in latest/makefile. Keep the CP log and P1 files paired across machines. The driver writes a dense Y file as well. For example,

```sh
d=experiments/triangle_slack
work=$(mktemp -d)
git archive 5c7231c3 latest | tar -x -C "$work"
git -C "$work" apply "$PWD/$d/probe.patch"
make -C "$work/latest" dnntest
python3 "$d/run.py" /tmp/tri-slack tai25b_f3 --probe "$work/latest/dnntest" --data "$work/fresh"
```

Use a fresh data directory. To recreate the longer CP controls, run the same driver with the cp column in a scratch copy of cases.csv changed to 3200 for tai25b, 3500 for tai25b_f3, 2200 for tai30b_f3 and 1100 for s42c. Their last checks refer to different multipliers. The logs are retained only for the within-run cost comparison. To reproduce the later GL start on sko49,

```sh
/tmp/tri-slack "$d/data/sko49-d3.pool" 46 12 2 qaplib/sko49t.dat 40:36,41:4,10:24 23373 8 1
/tmp/tri-slack "$d/data/sko49-d3.pool" 46 12 3 qaplib/sko49t.dat 40:36,41:4,10:24 23374 8 1
```

The arguments are pool, free count, number of leading regions retained, T, optional QAPLIB file and fixes, then optional GL target, first split depth for GL and frequency. Without an instance the output is the minimum weighted slack capped at T. With an instance the output is Q and must still be combined with ℓ + T.

The standalone suite checks 53 capped slack minima, 50 completion counts and minima, and 200 comparisons with GL enabled against enumeration (100 per centering option). It covers arbitrary overlaps, signed entries, symmetric and asymmetric matrices, both orientations and partial assignments.
