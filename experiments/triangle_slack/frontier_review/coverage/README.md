# Would the twin certificate be available?

**A four-entry cache inside one solver process would have had zero
hits on the committed work in both complete tai60b runs.** The solver
processes that might reuse one another's certificates ran separately.
The most useful next test is to replay matched nodes offline before
designing a shared cache.

## Actual trees

Group nodes by the two sets of free indices. Within one instance with
canonical free index order these identify the same reduced quadratic
matrices. The linear matrix and objective shift can still differ.
The [full output](coverage.txt) reports every depth through six.
The unit of CPU here is one hour spent at the nodes themselves.
Each node is counted once. No descendant work is rolled into a parent.

| At depths 2–6 | [live](../../../../infra/phase1/runs/tai60b-live/) | [retry](../../../../infra/phase1/runs/tai60b-retry/) |
|---|---:|---:|
| Repeated mask groups | 196 | 183 |
| Unordered pairs within those groups | 198 | 185 |
| Pairs in different root children | 197 | 184 |
| Distinct nodes in those groups | 393 | 367 |
| Nodes that branched | 47 | 47 |
| CPU hours at all grouped nodes | 34.35 | 32.88 |
| Optimistic upper bound on direct node CPU hours | 17.78 | 17.06 |
| Targets with an earlier merged branching source | 23 | 24 |
| CPU hours at those targets | 6.05 | 6.36 |
| Such sources merged before the target parent | 0 | 0 |

The upper bound (`max_h`) assumes free, successful transfer to every
node except the cheapest in each group. It applies to the fixed
historical node set with one newly computed certificate per group.
It ignores availability and proof cost. None of the figures estimates
solve savings. A proof at a branching node could also avoid descendants.

## Why no local hits

Both runs expanded just the root in the frontier pass, putting 52
children in 52 units across 260 slots. The [worker](../../../../coord/worker.py)
starts a new solver process per unit attempt. The unit logs show 862
completed units for live and 688 for retry. In each tree that equals
the entire number of leaves. Every branch emitted at least one child
and the [tree audit](../../selective/full_solve.py) checks that every
emitted child is present.

A completed unit starts with work and must finish at least one leaf.
Consequently each completed unit accounts for exactly one leaf and
the units returning work to the coordinator account for none. With
[depth-first stack order](../../../../latest/bnb.C), revisiting a depth
requires finishing a leaf and then continuing. That would either
require another leaf to finish the unit or leave a leaf in a returned
unit. Both possibilities contradict the counts. Thus no committed
unit could offer the same free size twice, even with an unlimited
cache. The logs also reproduce the unlabeled node-tree shape exactly
from the unit IDs. This argument excludes discarded work and does
not apply to a serial solve or a different partition.

## Source timing and strength

Both runs used `GUIDE=none`. The [export](../../../../coord/export.py)
gives merge order. It does not give the time when a target started.
Column `B_1` counts distinct targets with an earlier merged branching
node sharing their masks. Column `B_2` requires the source to have
merged before the target's parent. These are availability scenarios
for sharing through the coordinator. Queue delays, concurrent solves
and sending an intermediate certificate could change availability.
Even allowing every cut-phase node as a source under the second test
adds only four targets on live and one on retry through depth six.

Branching (`B`) is a proxy for reaching the end of CP with a residual
that may be useful. A cut-phase leaf (`C`) or first-DNN leaf (`D`)
need not have a saved final certificate. Of the 24 retry targets in
`B_1` at depths 2–6, 22 themselves branched. Try the two cut-phase
targets in [the output](coverage.txt) first. In particular the swap
from `44:29,43:45` to `44:45,43:29` targets a leaf costing over
1,300 CPU seconds in each run. Any shared design should measure
actual proof rate, transfer cost and certificate readiness at target
start.

## The nine archived transfers

Match the exact assignments from [warm](../../warm/cases.csv) and
[heldout](../../heldout/cases.csv) for which a packed certificate is
present, then swap the locations of rows 44 and 43. Ignore the order
in which assignments were fixed. Six cases are already deeper than
either historical tree. Only `h60m40.34:16` has both nodes in retry,
and there the target merged **before** the source. This was the case
that hit the five-million-visit limit in the note. The two additional
pairs present in live targeted first-DNN leaves costing about 12 CPU
seconds each. Proofs on archived twins establish feasibility of the
transfer on those inputs. The runs provide little overlap with those
particular successful examples.

## Reproduce

From the repository root, with Python 3.11 or later and the tracked
logs, run

```sh
d=experiments/triangle_slack/frontier_review/coverage
python3 -IB "$d/coverage.py" | diff -u "$d/coverage.txt" -
```
