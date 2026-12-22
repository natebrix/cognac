# Cold DNN solves with inherited exclusions

On the expensive child, the mask raised the new certificate by 133,495
after 300 iterations. **The usable bound did not change.** Both values
were below the existing parent bound of 607,833,730.18. On its cheapest
sibling, masking did change the decision within 300 iterations.
That sibling already falls to the standard 20,000-visit RC branch
screen in [the replay](lines.csv). Neither result demonstrates CPU
savings in the solver.

## Measurement

Take the [held-out](../heldout/) tai60b branch `h60m40` with `34:16`
fixed, at its first CP checkpoint of 1,000 iterations. Of the 22
surviving cells on the archived branching line c10 after the plain
forced-LAP screen, take those with highest and lowest historical
subtree CPU, 3,999 and 5.92 seconds. In separate fresh processes,
run [dnntest](../../../latest/dnntest.C) cold on each 39-free child,
with and without the parent's exclusions. Both use cutoff
608,215,054.05. Only the final certified bound counts.

| Fix | Exclusions | Iterations | Unmasked LB | Masked LB capped at K | Unmasked CPU s | Masked CPU s |
|---|---:|---:|---:|---:|---:|---:|
| 31:10 | 287 | 300 | 606,582,654 | 606,716,150 | 36.57 | 41.02 |
| 21:10 | 277 | 300 / 285 | 608,110,607 | 608,215,055 | 39.48 | 39.63 |
| 31:10 | 287 | 285 | 606,533,418 | 606,669,980 | 35.77 | 39.75 |
| 21:10 | 277 | 285 | 608,059,498 | 608,215,055 | 37.56 | 40.48 |

At 285 iterations, `-E` cost 11% more CPU on the expensive
child and 8% more on the cheap one. The masked sibling reached the
same certified value in both orders. Allowing 500 iterations gave
the unmasked sibling time to reach the cutoff at iteration 336, in
45.33 CPU seconds. The mask saved 51 iterations and about 12% of
the CPU to proof on this single cold comparison, before mask setup.

The table rounds bounds to the nearest unit for display. See the
[300-iteration run](cold.csv), [reverse order at 285](cold_matched.csv)
and [longer control](cold_control.csv) for full precision and for
the effective bound with the inherited parent certificate. CPU is
the solver's single-threaded `RESULT` time on Linux with OpenBLAS.
It excludes generating the mask (0.119 CPU s once in the original
screen), process startup and saving the final iterate. This is a
cold, no-cuts experiment with selected siblings. Projecting the
parent state or inheriting cuts could change both the improvement
and the time to obtain it.

## Checks and scope

* The saved 40-by-40 mask indexes original columns then rows.
  Transpose it into the original zero-based row and column names,
  discarding exclusions in the newly fixed row or column. Use
  `-x` with the entire prefix and `-E` on a single node.
* The [driver](cold.py) checks that the fixed objective constant
  matches a fresh calculation on both directed input matrices. It
  verifies the free dimension, cutoff, solver settings hash and
  certification status. In the final Y, every eliminated lifted
  row and column was zero. All those labels had some nonzero entry
  in the controls. GL penalties for exclusions inflate the reported
  safety margins from about 0.035 to 1,300–1,350. The reported bounds
  already include this deduction.
* For integer objective values below K = 608,215,055, the parent's
  certificate rules out all eliminated labels. A lower bound L on
  the restricted domain therefore gives min(K, L) on the full child.
  The restricted 21:10 bound was 608,218,311.74. Only K transfers.
  This test does not export a restricted RC certificate.

## Repeat

From the repository root with Python 3, NumPy, C++17 and the usual
BLAS/LAPACK setup, use a scratch build of the unmodified solver.
The 285-iteration runs follow the initial 300-iteration comparison.
The sibling control allows up to 500 iterations to measure time
to proof.

```sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1
d=experiments/triangle_slack/global_cells
work=$(mktemp -d)
git archive HEAD latest | tar -xC "$work"
make -C "$work/latest" dnntest
python3 -I "$d/cold.py" --solver "$work/latest/dnntest"
python3 -I "$d/cold.py" --solver "$work/latest/dnntest" --iters 285 --reverse
python3 -I "$d/cold.py" --solver "$work/latest/dnntest" --iters 500 --sibling-control
```
