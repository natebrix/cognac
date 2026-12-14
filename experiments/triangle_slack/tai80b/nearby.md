# Five hard children of row 6 on tai80b

**The four new siblings cost 2.45 solver CPU hours and kept all 316
grandchildren.** Adding the published-path replay gives 395 survivors
out of 395. The next experiment I would prioritize is sharing work
between `6:0,11:37` and `6:37,11:0`. They leave the same 78 rows
and columns, with an unusually small change in the linear objective.

## What the Mac measured

The [four new replays](nearby.zip) match the [full pilot](full.zip)
on the root record, parameter file and input manifest. Each used its
exported warm start, with no permutation supplied. The first row
below comes from the earlier pilot. Gaps are to the feasible reference
818,415,043. Reported RC time is included in solver CPU.

| Fix | Next row | Final lower bound | Gap | Gain in last 250 CP steps | CPU s | RC s |
|---|---:|---:|---:|---:|---:|---:|
| `6:0` | 11 | 806,012,956 | 12,402,087 | 284,841 | 2,042.75 | 109.90 |
| `6:37` | 11 | 805,972,182 | 12,442,861 | 251,616 | 2,176.84 | 117.09 |
| `6:51` | 11 | 807,516,547 | 10,898,496 | 301,662 | 2,327.98 | 101.17 |
| `6:33` | 9 | 806,263,878 | 12,151,165 | 293,852 | 2,157.21 | 113.28 |
| `6:19` | 9 | 805,651,010 | 12,764,033 | 241,761 | 2,159.29 | 110.13 |

All five used 110 warm iterations and hit the CP give-up rule at 1,000.
CP continued to gain over steps 750–1,000. On the four new nodes all
four frozen probes and all sixteen live probes missed. The five-million
visit parent searches added one stage of about 100,000 at `6:51` and
`6:33`. Every child screen used its 20,000 visits. RC took 441.67
of 8,821.32 CPU seconds (5.01%), including 336.04 at exit and in
screening. This gives little reason to raise these budgets at depth one.

We [selected](neighbors.txt) the four alternatives because each has
a known feasible permutation within 0.05% of the reference. In the
earlier pilot `6:1` closed at CP step 724. The separate `6:49`
[experiment](cp_lines.md#next-measurement) tests the largest marginal.
There is no estimate here of total solve cost or the relative CPU of
branching on column 20.

## Where the feasible permutations went

We projected all 2,635 permutations in the [two-group enumeration](cp_lines.md#two-groups-of-assignments)
within 0.05% onto the solver's actual second choices. The other 64
rows stay fixed to the published permutation in this calculation only.

| Fix | Count | Second assignments and counts |
|---|---:|---|
| `6:0` | 1,273 | `11:37` 730, `11:51` 326, `11:33` 217 |
| `6:37` | 1,049 | `11:0` 615, `11:33` 298, `11:51` 136 |
| `6:51` | 113 | `11:0` 74, `11:37` 39 |
| `6:33` | 197 | `9:0` 101, `9:37` 95, `9:19` 1 |
| `6:19` | 3 | `9:37` 3 |

Only 12 of the 395 grandchildren occur here. Two account for 1,345
permutations (51.0%). This helps pick a test pair. It cannot exclude
the other 383 or predict their CPU. For example, `6:19` had just three
witnesses and the largest remaining gap.

## The swap on the full instance

Write $P$ for `6:0,11:37` and $Q$ for `6:37,11:0`. Give both the
same arbitrary completion $p$ on the other 78 rows. Since the distance
matrix $A$ is symmetric with zero diagonal, let $F=B+B^T$ for the
directed flow matrix $B$. The interaction of the two fixed rows cancels,
as do all free-free interactions. The difference is exactly

$$
Q(p)-P(p)=\sum_{k\ne6,11}
 (A_{6k}-A_{11k})(F_{37,p(k)}-F_{0,p(k)}).
$$

This is a rank-one change in the linear cost matrix. Sorting the two
78-vectors oppositely and alike gives the exact minimum **−103,903**
and maximum **+128,462** by the rearrangement inequality. The check
rescores both extremizers on the full directed matrices. The published
permutation gives +37,478. Both signs occur, so neither orientation
dominates. A certified lower bound $L_P$ gives $L_P-103903$ on $Q$,
and conversely $L_Q-128462$ works on $P$. With additional common fixes,
include their exact contribution and sort the remaining entries again.

## How much could the scalar transfer do?

The [tai60b-live trace](../../../infra/phase1/runs/tai60b-live/nodes.txt.gz)
contains a precedent. The two subtrees `44:45,43:58` and
`44:58,43:45` consumed 64.43 of 71.72 node CPU hours. Matching on
the set of subsequent fixes, regardless of order, gives 273 pairs.
Their nodes used 21.20 and 21.12 CPU hours respectively. Of the 47
pairs that branched on both sides, 38 chose the same next line.

For each direction, take the strongest reported bound at the source,
add the minimum possible swap difference conditional on the common
fixes, and compare with the initial cutoff 608,215,054.05. Use a 0.001
margin for four-decimal traces. Of 219 and 226 source bounds above
that cutoff, only **one and two** transfers respectively cleared it.
They covered two distinct pairs, all closed by the first DNN solve.
This is a retrospective diagnostic. It ignores scheduling and uses the
initial cutoff even on the four nodes with a later incumbent. The
overlap measures work to investigate. It gives no measured saving.

## Next comparison

First measure the two grandchildren independently with their own
inherited states. Compare CP histories, RC outcomes, branch choices,
surviving assignments and combined solver CPU. The separate `6:49` replay
addresses the root choice.

Then test the **full certificate**. For every permutation, the
[RC decomposition](../../../latest/rcbound.C) has a constant, outer
assignment costs and pair costs. Align free indices, add the exact
linear difference in integer ticks to the outer assignment costs
and solve the outer LAP again. The inner reduced costs and pair terms
can be reused. This would retain information about *which* assignments
pay the penalty. Check ranges, update the constant for any additional
fixes, evaluate leaves in the target objective and fall back to an
independent solve on a miss. Test in both directions and charge the
extra search, fallbacks and descendants. This proposal has not been
implemented in the solver.

## Optional paired baseline on the original Mac

After the `6:49` replay, keep the solver in `latest` unchanged. Leave
the original `tai80b-full-*/wide` and `tai80b-nearby-*/6-37` folders
in Downloads with their warm files and logs. From the checkout run

```sh
git switch research/triangle-slack
git pull --ff-only origin research/triangle-slack
caffeinate -i python3 -I experiments/triangle_slack/tai80b/run-pair.py
```

The [runner](run-pair.py) checks both parents against the archives,
verifies the build and inputs, and replays one depth-two node at a
time. It prints the new `pair.zip` path and updates it after each
node. Only that archive is needed for analysis. Allow a few hours.
Use `--check` for verification alone. No rebuild or cloud calls.
This is the independent baseline. Both nodes get their own solves.

## Reproduce the offline analysis

Use Python 3.10+ with NumPy from the repository root. No solver or
Mac checkpoint is needed. These checks audit the reported traces and
integer objectives. The Mac warm states are outside the archives.

```sh
set -o pipefail
d=experiments/triangle_slack/tai80b
python3 -I "$d/evidence.py"
python3 -I "$d/nearby.py" | diff -u "$d/nearby.txt" -
```

[Audit output](nearby.txt) · [Source](nearby.py) · [Data](nearby.zip)
SHA-256 `b95bfb60a702ae19a187acde3d8074d2f673d6a4940fa2061ad410111d9933ae`.
