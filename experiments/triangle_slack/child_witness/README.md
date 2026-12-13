# Recovering an exact solution from child screening

A forced child can finish its reduced-cost search **below** the cutoff.
Previously the screen kept that child on the stack and discarded the
permutation. The outer solver could then spend many more CPU seconds
rediscovering the same solution.

Use `cut.rc_child_witness = 1` together with a positive
`cut.rc_child_nodes` budget. The default is off. This reuses the
existing traversal and adds no search visits. It works with or without
staged parent search. See [RUNNING.md](../../../RUNNING.md) for the
settings, trace fields and checkpoint compatibility.

## Why the child can be omitted

Fix a pair on the chosen branching line. The reduced costs bound the
remaining assignments from below. Each surviving complete assignment is
scored with the exact reduced QAP objective. A finished traversal either
rules out every improving assignment or proves the least value among
them. In the latter case the solver restores the original indices, checks
the forced pair and recomputes the objective on the full instance.

All siblings see the old cutoff. After the line finishes, the solver
publishes the best verified solution once. This gives a feasible **upper**
bound for the parent. The parent's lower bound stays unchanged. Each
verified child can be omitted because it cannot beat that solution.
An interrupted search stays open even if it visited a leaf. Failed
validation also leaves the child open. With the option off, a trace still
shows the best verified solution, and that child stays open.

## Complete small solves

Mean **total solver CPU seconds** over two runs per cell. Each pair used
the same executable, with the order reversed on the second repetition.
One worker, one OpenBLAS thread, Linux, no guide, initial upper bound
one above the published optimum. The child cap was 20,000 per candidate.
The paired runs shared the machine with other work. Wall seconds appear
in the CSVs as a secondary measure.

| Instance | Parent visits allowed | Off CPU s | On CPU s | Nodes off → on | CPU saved |
|---|---:|---:|---:|---:|---:|
| [tai20b](tai20b.csv) | 0 | 13.541 | 1.120 | 18 → 1 | 91.7% |
| tai20b | 200 | 3.347 | 1.074 | 2 → 1 | 67.9% |
| tai20b | 5,000,000 | 0.958 | 1.016 | 1 → 1 | Screen unused |
| [tai25b](tai25b.csv) | 1,000 | 69.059 | 36.761 | 3 → 1 | 46.8% |
| tai25b | 5,000,000 | 39.605 | 38.168 | 1 → 1 | Screen unused |

For tai20b the experiment deliberately shortens CP to 40 iterations and sets the
give-up check to 20 where enabled. For tai25b it uses 2,000 and 1,000.
Both inherit the no-give-up rule at the root. On the smaller parent
budgets the screen had already proved the optimum in both arms.

| Instance | Zero-based forced pair | Objective | Visits across line | Leaves |
|---|---|---:|---:|---:|
| tai20b | 16 → 4 | 122,455,319 | 185 | 6 |
| tai25b | 18 → 7 | 344,355,646 | 1,181 | 68 |

At five million visits the parent alone finished after 591 and 3,504
visits respectively. The timings in those rows show run-to-run variation.
These data give no evidence of a speedup over the full parent budget.

## tai40b at 39 free assignments

The [December 13 Mac run](../../admm_loop/early_rc/dec13/) with screening
alone left one child at the assignment 23 → 31. All subsequent branches
also kept just one child. The 36 nodes below that assignment cost
1,414.61 CPU seconds. The old traces record only the aggregate 10,328
visits and 351 leaves at the parent. They cannot establish why that
child survived.

We repeated the root on Linux with exactly the archived screen-only
policy, a 637,250,949 upper bound and no guide. The 13 surviving root
assignments matched the laptop set exactly. Each child was run separately
from the saved root, without sharing incumbents. We switched adoption on
for all 13. For 23 → 31 we also ran a control with adoption off. The two
input states were byte-identical. The parent budget was zero and the
screen had 20,000 visits per child.

| At 23 → 31, after 2,400 CP steps | Off | On |
|---|---:|---:|
| Visits across 39 children | 10,367 | 10,367 |
| Exact leaf evaluations | 352 | 352 |
| Best verified value at 27 → 2 | 637,250,948 | 637,250,948 |
| Open children | 1 | 0 |
| Updated incumbent | No | Yes |
| Total node CPU s | 526.42 | 527.78 |

The two runs had the same incoming bound of 636,966,482.23 and
returned the same minimizing permutation from the screen. Recomputing
the objective on the original matrices gave 637,250,948. With adoption
on, the outer solver recorded a branch with zero children. The other
12 root children all closed, ten in the first DNN solve and two in CP.

The [root and 13 treated nodes](tai40b.csv) consumed **2,441.29 solver
CPU seconds** in total, including 1,466.63 at the root. This sum omits
the extra control. It is a split replay with a common cutoff. The
control stops with an open child, so the table measures no subsequent
subtree cost on Linux. The 1,414.61 seconds above belong to the Mac
screen-only run. The original combined run already closed this node
through parent search. No full-budget speedup is implied.

## How early could the node close?

We replayed 23 → 31 with a [1,000-iteration CP cap](early40.csv).
All three tests started from the same saved child. Each reached the
same 636,803,430.67 bound before RC. Adoption was on in all three.

| Parent cap | Cap per child | Visits used | RC CPU s | Total node CPU s | Result |
|---:|---:|---:|---:|---:|---|
| 0 | 20,000 | 20,000 | 0.263 | 214.08 | One child still open |
| 5,000,000 | 20,000 | 147,352 | 0.296 | 234.00 | Parent proved 637,250,948 |
| 0 | 1,000,000 | 87,878 | 0.353 | 235.89 | Screen proved 637,250,948 |

At 20,000 visits, 38 children were ruled out but one ran out of visits
after the line saw 579 leaves. Increasing the screen budget on this
selected node let it finish. The parent route closed the node before
any child screen. Fewer visits did not translate into less CPU for the
screen. Both successful runs cost about 55% less total node CPU than
the later screen proof. Each ran once, with other work on the machine.
This experiment changes the CP exit limit. It measures a single node
selected after seeing the tree and does not test continuation after a miss.

## Implications for CPU time

Keep the full parent search in the comparison. In the [combined laptop
runs](../../admm_loop/early_rc/dec13/) all 13 screened nodes on tai35b
and the lone screened node on tai40b exhausted the five-million-visit
parent budget. At the nodes that produced the incumbent, parent search
finished before screening began. Total post-CP RC time, including the
screens, was just 30.75 of 1,868.7 CPU seconds on tai35b and 1.66 of
586.2 on tai40b. Cutting the budget globally has little direct upside on
those two runs and can lose proofs.

A larger opportunity is to find proofs while CP is still running. In
[tai60b-frozen](../../../infra/phase1/runs/tai60b-frozen/) the 188 nodes
with cut-phase outcome `C` at depths 1–9 accounted for 38.16 of 80.86
solver CPU hours. This includes the first DNN solve and other unavoidable
work. These nodes have 51–59 free assignments, outside the default
`cut.rc_probe_max` limit of 30. An experiment at those sizes should
charge **every** failed visit and certificate check, include nodes that
ultimately branch, and compare total CPU on matched warm inputs. A live
check has to preserve CP continuation state on a miss. A successful
early exit on one known solution path cannot establish a family-wide gain.

## Reproduction

Solver source [75616bc7](https://github.com/natebrix/cognac/commit/75616bc7be3e28e78eeb781e674026a015467236).
The saved root was produced by the earlier solver at `5d0eb82c`.
Both builds used the same SciPy OpenBLAS on Linux, with one BLAS thread.
The solver tests included the forced pairs checked by exhaustive enumeration,
interruption after a feasible leaf, guide and restart behavior, and 100
integration solves. The experimental timings are separate from the
repository's standard merge benchmarks.

From the repository root, the following checks the [trace archive](traces.zip)
and CSVs using Python's standard library. It recomputes objectives from
QAPLIB, compares solver CPU with the state summaries, checks which children
were retained and reproduces the historical totals above. The archive
contains parameter files, node and RC records, the tai40b DNN records and
the incumbent, counters, times and open-node count from each final state.
These checks do not independently reconstruct each numerical bound.

```sh
d=experiments/triangle_slack/child_witness
python3 -I "$d/check.py"
```

For fresh runs use an empty output directory. The first two commands
after the build run the paired solves. The last two reproduce the depth-one
frontier and test the earlier CP exit on the same warm child.

```sh
make solver
d=experiments/triangle_slack/child_witness
out=$(mktemp -d)
python3 -I "$d/pairs.py" "$out/t20" --size 20
python3 -I "$d/pairs.py" "$out/t25" --size 25
python3 -I "$d/replay40.py" "$out/t40" --jobs 3
python3 -I "$d/early40.py" "$out/t40"
```

To skip the expensive root, use the [saved checkpoint](tai40b-warm-root.zip)
instead. Keep the `warm/` directory alongside the state file. The script
verifies the archived root policy and uses `--allow-settings-change` for
these controlled comparisons. Different BLAS implementations can change
the iterates, the visit counts or even the survivors. The replay checks
the observed outcomes and reports a mismatch if they change.

```sh
d=experiments/triangle_slack/child_witness
out=$(mktemp -d)
unzip -q "$d/tai40b-warm-root.zip" -d "$out"
python3 -I "$d/replay40.py" "$out/tai40b-warm-root" --jobs 3 --reuse-root
python3 -I "$d/early40.py" "$out/tai40b-warm-root"
```
