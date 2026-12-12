# nug30 R5 · Depth-two scheduling, selective residual norms and cut projection

## Dec 12, 2026 · Cut projection on the Mac

The four runs at `064c56da`, archived in `cbdb8735`, all finished at 6124 with empty
frontiers. They visited the same 578 nodes and branched at the same 36 nodes.
Matching histories gave identical outcomes and per-node iteration counts, with
21,809 first DNN iterations and 5,776 CP iterations in each proof.

| Run | Wall s | Total CPU s | First DNN CPU s | Cut CPU s |
|---|---:|---:|---:|---:|
| [r5_both-3](../runs/r5_both-3/log.txt) | 49.37 | 360.62 | 255.97 | 93.25 |
| [r5_project](../runs/r5_project/log.txt) | 48.57 | 354.25 | 255.96 | 86.84 |
| [r5_project-2](../runs/r5_project-2/log.txt) | **48.29** | 353.55 | 255.23 | 86.76 |
| [r5_both-4](../runs/r5_both-4/log.txt) | 49.01 | 359.56 | 255.48 | 92.87 |

Compared with the two same-session `both` controls, `project` reduced mean cut CPU
time from 93.06 to 86.80 seconds (6.73%), total CPU from 360.09 to 353.90 seconds
(1.72%) and wall time from 49.19 to 48.43 seconds (1.55%).

## Dec 12, 2026 · Scheduling and residual norms on the Mac

Eight runs on the M2 Pro at `349ed2ee`, archived in `7b4bb18e`, all finished at
6124 with empty frontiers and 36 branching nodes. Each row pairs the two repeats
in chronological order.

| Variant | Wall s | CPU s | Nodes | First DNN iterations | CP iterations |
|---|---:|---:|---:|---:|---:|
| base | [53.44](../runs/r5_base/log.txt) / [52.30](../runs/r5_base-2/log.txt) | 369.00 / 367.37 | 579 | 21,824 | 5,775 |
| order | [50.60](../runs/r5_order/log.txt) / [50.39](../runs/r5_order-2/log.txt) | 370.41 / 370.41 | 578 | 21,809 | 5,776 |
| norms | [52.42](../runs/r5_norms/log.txt) / [51.12](../runs/r5_norms-2/log.txt) | 359.78 / 356.43 | 579 | 21,824 | 5,775 |
| both | [49.25](../runs/r5_both/log.txt) / [**48.91**](../runs/r5_both-2/log.txt) | 359.53 / 360.68 | 578 | 21,809 | 5,776 |

With sibling order held fixed, the norms optimization reduced mean CPU time by 2.74%
in the original order and 2.78% in the new order. Matching the traces by assignments
gave identical per-node iteration counts, outcomes and branching lines within each
order. In the fastest run, 2,548 of 27,585 iterations needed the two norms.

Ordering moved the completion of `23:6,14:24` from positions 429–434 to 12–14 in the
node traces. The only node absent in the ordered runs was the leaf
`23:6,14:24,4:5,0:20`. Its parent produced 15 children instead of 16.

## Reproducing the comparison

From the root of Cognac on `research/triangle-slack`, run a balanced comparison on the Mac.

```sh
caffeinate -i python3 -I experiments/nug30_record/next/run.py \
  base order norms both both norms order base
```

The [driver](run.py) builds temporary copies of `latest/` from HEAD. It leaves the checkout's
solver and objects alone. All variants use [r4_rc20k.par](../par/r4_rc20k.par), eight workers
by default, and the supplied optimum 6124. Build time and trace checks are outside the
coordinator's clock. For each completed proof the driver checks the final objective, empty
frontier and trace count, then runs [tree_check.py](../../../tools/tree_check.py).

The production solver now includes both ADMM optimizations. To reproduce the original
variants, the driver reverses [projection.patch](../../admm_loop/projection.patch)
and [norms.patch](norms.patch) as needed in the temporary control build, then applies
each variant's patches. For the exact historical sources, run the command above from
a checkout of `349ed2ee`.

| Variant | Depth-two ordering | Selective norms | Optimized cut projection |
|---|---|---|---|
| base | No | No | No |
| order | Yes | No | No |
| norms | No | Yes | No |
| both | Yes | Yes | No |
| project | Yes | Yes | Yes |

Results are saved under `experiments/nug30_record/runs/r5_{base,order,norms,both,project}` with
suffixes for repeats. Compare CPU and wall times separately. Use `--jobs 4` for a smaller
host or `--out DIR` for another output directory.

## Testing the cut projection on the Mac

To isolate the cut projection change, run from the repository root on the current
branch. Use a checkout of `064c56da` for the exact sources used in the four Mac runs.

```sh
caffeinate -i python3 -I experiments/nug30_record/next/run.py \
  both project project both
```

Both variants use depth-two ordering and selective residual norms. The `project` build
adds only the cut projection patch in `latest/dnncut.C`. Compare the two new `r5_both`
runs with the two `r5_project` runs, including the cut-phase CPU time in `log.txt`.
The driver assigns fresh suffixes to existing labels.

## Scheduling depth-two work

In the earlier Mac runs `r4_rc20k-3` and `r4_rc20k-4`, the most expensive depth-two
subtree was `23:6,14:24`.
The node at its head completed at positions 427 and 432 of 579 in the traces. In both,
the last branch (`23:6,14:24,4:5,0:12`) completed at position 576. At that point the
coordinator reported three open nodes and zero workers running. That left just three
children to occupy eight workers, and the slowest child took another 1.6 CPU seconds.

The [order experiment](order.patch) pushes siblings onto the stack so the lowest
`predicted_bound` is popped first. It uses the value branching has already calculated,
only when the parent is at depth one. The root split, deeper sibling order and choice of
branching line are unchanged by the rule. The three largest depth-two subtrees in both
Mac runs would all move to the front of their respective sibling groups.

| Fixes in the trace | Subtree CPU s in runs 3 and 4 | Usual local position | By predicted bound |
|---|---:|---:|---:|
| `23:6,14:24` | 25.46 / 25.38 | 15 of 29 | 1 of 29 |
| `23:0,14:24` | 21.60 / 21.47 | 15 of 29 | 1 of 29 |
| `23:1,4:24` | 17.13 / 17.35 | 25 of 29 | 1 of 29 |

The costs sum each node and its descendants in the Mac node traces. The ranks use the
child predictions logged before pushing the stack in a Linux replay. All 225 depth-two
histories match. A local position describes one worker's stack before stealing. The
wall-time effect depends on when workers run out of work.

Across the nine sibling groups, the first three slots in each group account for 29.9 of
322.4 CPU seconds (9.3%) in the current order. The proposed order puts 185.4 CPU seconds
(57.5%) there, using exactly the same Mac costs. This estimates the concentration of
work near the front of the stacks. No CPU savings are assumed.

## DNN residuals

The [norms experiment](norms.patch) keeps the Y and Z updates at every iteration in both
plain and cut ADMM. It computes the two residual norms at regular convergence checks and
on verbose diagnostics. The intervening iterations need neither norm. An extra crossing
check still certifies the bound and tests the cutoff. No certificate or stopping rule is
removed.

The `both` variant applies both patches. Changing the schedule can move a child to a
different worker and send its warm start through `ship.bits = 32`. Small differences in
printed bounds can occur even on repeats of the same executable. Check the tree and
iteration counts alongside the timings.

## Dec 12 Linux pilot

One full proof per variant on the same four-worker AMD EPYC host with OpenBLAS,
using `6bab354b` and the same supplied incumbent as the Mac. All four ended at 6124
with empty frontiers and passed the trace checks. They visited the same 573 nodes
and made the same 36 branching decisions. The order of the runs is shown below.

| Variant | Wall s | CPU s | CPU / wall | First DNN iterations | CP iterations | Finish position of node `23:6,14:24` |
|---|---:|---:|---:|---:|---:|---:|
| base | 192.03 | 746.39 | 3.89 | 21,579 | 5,841 | 203 |
| norms | 184.91 | 718.57 | 3.89 | 21,579 | 5,841 | 206 |
| both | 188.32 | 745.45 | 3.96 | 21,580 | 5,841 | 9 |
| order | 189.99 | 750.84 | 3.95 | 21,580 | 5,841 | 6 |

The first two pilot runs also logged the child predictions and RC search diagnostics.
The second two used the driver above with `--jobs 4`. The base and norms runs differed
in two printed leaf bounds. Both differences coincided with a change in whether the
parent and child ran in the same process. Replaying `23:12,4:3` and `23:13,4:5` with
identical saved inputs gave identical printed bounds and outcomes across the two builds.

The norms run was fastest. The order runs scheduled the largest subtrees earlier
and used more of the four workers on average, with little change in CPU versus base.
The measured gains did not add together in this single four-worker trial.
