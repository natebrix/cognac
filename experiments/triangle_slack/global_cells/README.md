# Can global RC elimination help on Taillard nodes?

**The two 40-free elimination counts reproduce exactly.** Plain forced
assignment LAPs removed 1,250 cells on `34:46` and 984 on `34:1`.
Neither mask contained a singleton. A more aggressive procedure closed
five of 17 cases before enumeration, all cheap by direct search. The
same three nodes still exhausted five million visits. In a separate
[matched cold DNN test](cold.md), inherited masks improved two child
certificates. They helped to close only the cheaper sibling, one the
existing RC branch screen already prunes.

[Parent data](results.csv) · [Line comparisons](lines.csv) · [C++](shave.cpp) · [Driver](run.py)

## Masks and parent searches

For each cell, force the assignment, add its incident pair charges
to the outer costs and solve the remaining LAP. Delete a cell only
when the result exceeds the integer budget. Repeat with the surviving
mask until no cell disappears. This is the proposed basic screen
(`cells`). Rows and columns refer to original zero-based QAPLIB labels.

| Case | First pass left | Stable | Cheapest line by count | Archived line | After repricing |
|---|---:|---:|---:|---:|---:|
| h60m40 34:46 | 430 | 350 | c38, 3 | c10, 5 | 237 |
| t60m40 34:1 | 727 | 616 | r51, 8 | c10, 11 | 420 |
| h60m40 34:16 | 1,300 | 1,295 | c54, 19 | c10, 22 | 1,052 |

The final column is the **total** remaining support in the stronger
`reprice` experiment below. Basic masks stabilized in 5, 7 and 3
passes respectively, using 0.080, 0.094 and 0.119 CPU seconds in
this run. The first case acquired a forced cell only with repricing.

On the [warm](../warm/) and [held-out](../heldout/) fixtures, apply
the resulting masks to the same direct walk at the ultimate cutoff.
Each variant receives five million visits per node. All four finished
the same 14 cases, including all three known optima. They missed
tai60b `34:1`, tai60b `34:16` and tai50b `25:48`.

| Variant | Cells left across all 17 | Parents closed by mask alone | Visits on 14 completed | CPU s on 14 | CPU s on 17 |
|---|---:|---:|---:|---:|---:|
| Original walk | 22,866 | 0 | 307,020 | 0.31 | 10.04 |
| Cells | 5,246 | 0 | 165,049 | 0.73 | 9.44 |
| Plus forced assignments | 4,977 | 2 | 164,908 | 0.72 | 9.21 |
| Plus pair tests and repricing | 3,109 | 5 | 146,727 | 1.66 | 8.94 |

CPU is one local single-threaded run of the [warm diagnostic](../warm/residual.cpp),
starting from its cached integer costs. It includes extra filtering, cost
copies and enumeration, excluding archive reads, the original GL reductions,
CP and downstream work. These are selected cases. The apparent aggregate
CPU improvement comes entirely from the three interruptions, where the
same visit cap can reach very different depths. On completed walks, every
filter cost more than the time it saved. For example, `34:46` took 262,813
visits originally and 155,158 with the basic mask. Both evaluated **31,421**
leaves and used about 0.13 seconds in total. The five mask-only closures
each needed at most 14,650 visits without filtering.

## Branch choice

Separately, start from each variant's own costs and screen the archived
line with the usual 20,000 visits per candidate. Try the smallest surviving
non-singleton line too, breaking ties by row before column, then index.
The following entries count unresolved candidates **after** the capped
walk. The basic and repriced columns on each side use the same masks.

| Case | Archived, original | Archived, cells | Smallest, cells | Archived, repriced | Smallest, repriced |
|---|---:|---:|---:|---:|---:|
| h60m40 34:46 | 1 | 1 | 1 | 1 | 1 |
| t60m40 34:1 | 2 | 4 | 3 | 1 | 2 |
| h60m40 34:16 | 10 | 7 | 11 | 7 | 9 |
| h50m42 19:48 | 0 | 0 | 0 | 0 | 0 |
| h50m42 25:48 | 1 | 1 | 1 | 1 | 1 |

On `34:16`, c54 starts with 19 possibilities against c10's 22 but
finishes with 11 unresolved against seven. Changing the domain can also
change visit order and weaken capped results on the same line. The
three extra c10 closures on `34:16` represent only 19.36 seconds of
historical subtree CPU. The dominant `31:10` (3,999 seconds) and
`19:30` under `25:48` (4,299 seconds) survived every test on their
archived lines. Alternative lines have no corresponding historical
subtree totals. A count of surviving cells alone gives little reason
to replace rule 9. All line comparisons here are separate from the
parent experiment.

## Certificate argument

In integer ticks, any permutation better than the cutoff must pay at
most $B$ in nonnegative unary charges $u_a$ and unordered pair charges
$p_{ab}$, with $B$ from the [existing certificate](../heldout/method.md).
The forced LAP for label $a$ uses $u_b+p_{ab}$ for allowed labels $b$ on
the other rows and columns. Call its minimum $L_a$. Every such
completion pays at least $u_a + L_a$. Since the remaining pair terms
are nonnegative, removing a label above budget preserves every qualifying
permutation. A stable nonempty mask gives a necessary condition only.
At a singleton, charge its unary to the budget once and move its
incident pair terms into the remaining unary costs (`force`).

The additional `reprice` test uses two operations.

1. If the LAP after forcing $a$ gives reduced cost $r_b$, the pair
   $(a,b)$ requires at least $u_a+L_a+r_b$. Mark it incompatible in
   both directions when this exceeds $B$. Repeat with these restrictions.
2. Split each unordered charge as $p_{ab}=h_{ab}+h_{ba}$ by halving
   and assigning the odd tick to the lower label. For each active $a$,
   reduce the LAP with entries $h_{ab}$ over compatible labels. Add
   the LAP minimum to $u_a$. The new pair charge is the sum of the two
   directed reduced costs. Each selected inner LAP consumes its row and
   column potentials exactly once, so the total charge is preserved.
   Reduce the outer LAP and subtract its minimum from the budget.
   Repeat shaving and singleton propagation. We tried four such rounds.

A forbidden term or an entry above the entire budget can use the finite
penalty $B+1$. It cannot occur in a budget-feasible permutation. The
cache also omits pairs already unaffordable from their unary costs.
All transformations are for this cutoff or a tighter one. Even a
singleton only constrains qualifying completions. The masks cannot
justify unconditional variable fixes for a future higher cutoff.

### Scope of child inheritance

No state files or solver settings change here. A child would have to
inherit the mask in the correct free-row and free-column order and
retain its cutoff validity through shipping and resume. The
[DNN certificate](../../../latest/dnn.C) adds penalties to inner and
outer LAPs for eliminated cells. The [integer RC check](../../../latest/rcbound.C)
compares against the GL value of its packed matrix. Removing the
`!par.elim` guard alone would mix the penalized floating GL with the
unpenalized matrix. The [cold trial](cold.md) checks objective bounds
and mask orientation. Projected warm data and total CPU cost in
branch and bound remain untested.

## Reproduction

From the repository root, use Python 3, NumPy and a C++17 compiler.
The driver compiles the diagnostic in a scratch directory using the
LAP, archive reader and walk from `warm/residual.cpp`. Eleven post-LAP
caches are committed, including all three 40-free cases. The checks
ignore only timing fields.

```sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1
d=experiments/triangle_slack/global_cells
python3 -I "$d/run.py" --search --check
python3 -I "$d/run.py" --lines --check t60m40 h60m40
python3 -I "$d/run.py" --sanitize
```

For all 17, first regenerate the eight held-out dense inputs as in
[the collection instructions](../heldout/method.md#commands). Using
the same `work` directory and the resulting `rc` binary, run

```sh
python3 -I experiments/triangle_slack/heldout/bench.py cache "$work/rc" "$work/data"
python3 -I "$d/run.py" --held "$work/data" --search --check
python3 -I "$d/run.py" --held "$work/data" --lines --check t60m40 h60m40 h50m42
```

Recollection can change floating-point checkpoints, so use `--check`
only for matching inputs. The C++ self-test enumerates 5,547,840
permutation/variant combinations over 280 seeded residuals of sizes
2–8. Every affordable permutation must retain its exact budget slack,
including equality, and no over-budget permutation may become
affordable. On the saved fixtures the driver checks GL loss, every
known-optimum assignment against every mask, and agreement of completed
values and leaf counts. The original SDP certificates are assumed.
