# C. Do two branching decisions commute?

**On tai20b, both orders kept all 20 root children.** Forcing row 9
before row 6 then reached 19 doubly fixed nodes versus 57 in reverse.
The full search used 19.9% less process CPU on these two repeats.
This is an experimental control for order effects. The rows were chosen
to match the proposed tai80b example. Their labels carry no special
meaning on these smaller problems.

## Complete solves

A fixes row 6 then row 9, B the reverse, zero-based. All solves run
serially in ABBA order per problem. We check the published permutation
against each input and use its value as the starting incumbent. The
cutoff stays fixed, removing solution discovery as a confounder.
[demo.par](demo.par) is a deliberately short diagnostic configuration
with a warm DNN solve, inherited cuts, 40 CP iterations and Rule 9
from depth two. It omits the RC search and geographic packets. The
pilot used Cognac at `912f84db`, Linux and single-threaded OpenBLAS.
These small instances were selected for tractable complete solves.

| Problem | Nodes A / B | Both reached | A only | B only | Neither | Mean process CPU s A / B |
|---|---:|---:|---:|---:|---:|---:|
| tai20b | 211 / 144 | 3 | 54 | 16 | 307 | 16.67 / 13.36 |
| tai15a | 252 / 252 | 210 | 0 | 0 | 0 | 6.745 / 7.665 |
| tai12b | 34 / 34 | 1 | 10 | 10 | 111 | 0.475 / 0.500 |

Every depth-two DNN solve in these records started warm with an inherited
pool. The repeated arms reproduced the tree and printed depth-two bounds.
Timings on this shared machine vary, particularly on the shorter runs.
A fresh build repeated tai12b and tai15a, reproducing their decisions
and depth-two bounds. On tai15a the timing advantage reversed. The
tai20b difference warrants an order experiment on larger problems, but
we have no measured speedup for tai80b.

## What to match

Two distinct rows partition the solutions into the same `n(n-1)` assignments
regardless of order. Match by the two sorted fixes. Include prefix CPU for
both orders and charge **zero** additional subtree cost to any pair already
eliminated in that order. Compare total CPU over the entire partition.
Only for the separate question of path dependence should we restrict
attention to pairs reached in both arms.

| tai20b mean node CPU s | Root and depth 1 | Common pairs and descendants | Exclusive pairs and descendants |
|---|---:|---:|---:|
| A | 7.215 | 6.328 | 3.109 |
| B | 6.957 | 5.130 | 1.257 |

The common pairs alone would miss 1.85 CPU seconds of the difference.
Even on the same remaining mathematical problem the path matters.
For `6:13,9:8` the cut bound was 122,441,883.51 in A and 122,461,685.84
in B against a cutoff of 122,455,318.05. A created 18 children and B
closed the node. The intervening FW, DNN and pool states can all change.
We cannot attribute this difference to any one of them.

For an expensive instance one could sample pairs from the union reached
by either order and replay each reached side with its own inherited
state. Weight both sides by the same inverse inclusion probability.
A forced second row answers a narrower question than letting each
child choose its own second split. A row and a column would also need
a separate shared-cell case. The runner covers two distinct rows.

## Reproduction

From the repository root, audit [the records](records.json.gz) with

```bash
d=experiments/triangle_slack/tai80b/choices/order
python3 -I "$d/order.py"
```

To repeat the solves, the following command builds a temporary solver
from the checkout and writes a fresh file. Use an unused output path.

```bash
python3 -I "$d/order.py" --run /tmp/row-order.json.gz
```

The file stores all node traces, the depth-two DNN records, process CPU
and elapsed seconds separately. The report checks parent paths, child
counts, forced lines, warm starts and repeated trees. It reports both
process times and mean node CPU split two ways. The depth and membership
columns overlap. Optional `--rows 6 9` and `--cases tai20b` select an
order and problem for a fresh run. The runner assumes no symmetry
restrictions and a pair of free rows at the root.

## One-path diagnostic on tai20b

[Path replay](path.py) keeps only the path through `6:13,9:8`, in
each order. It discards siblings and ends at depth two, so this
diagnostic cannot prove a solution. The change to the inherited state
applies only to the doubly fixed node. We check the root and first-child
bounds and lines, and the target node's QPB bound and cutoff against the
complete traces for the same order. The unmodified controls also have
to reproduce the final decisions.

[Records](path.txt) use Y for the primal matrix conditioned on the new
assignment, R for the restricted primal matrix, Z for the transferred
dual matrix and P for the inherited cut pool. The pool column counts
inherited cuts kept. Iterations are first solve / cut phase.
A run without P can still generate fresh cuts in the cut phase.

```bash
python3 -I "$d/path.py"
```

Removing the pool alone preserves the split decision. Removing Y
while keeping Z and P leaves both orders open. Removing all DNN
inheritance gives both orders identical printed first and cut bounds,
even though their QPB bounds differ.

With the pool retained, replacing conditioned Y by restricted R also
leaves both orders open. With the pool removed, R and Z together close
the reverse order again. Every closure here used an inherited primal
matrix. Conditioning mattered with the pool in this example, and the
pool could either help or hurt at the fixed budget. These effects
describe one matched pair under a short solve.
