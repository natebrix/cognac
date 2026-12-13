# What drives the tai80b root choice?

**Keep row 6 as the baseline.** The final cutting-plane (CP) marginals
still favor row 6. Feeding the reported top five rows and columns to
Cognac's QPB lookahead also selects row 6 at every shortlist width
from one through five. The main question now is what happens to
`6:49`, the strongest marginal on that row, when the child is bounded.

## Root diagnostic

The [reader](root_marginals.py) matched the saved Mac token to the full
pilot's SHA-256. These are the reported 32-bit values. Coordinates
start at zero. The token remains on the Mac.

| Rank | Row | Sum of squares | Column | Sum of squares |
|---:|---:|---:|---:|---:|
| 1 | 6 | 0.151870 | 49 | 0.205238 |
| 2 | 75 | 0.143961 | 79 | 0.125266 |
| 3 | 79 | 0.104116 | 59 | 0.118878 |
| 4 | 9 | 0.078259 | 63 | 0.087858 |
| 5 | 74 | 0.071545 | 7 | 0.082222 |

| Line | Rank | Sum of squares | Four largest entries, index and value |
|---|---:|---:|---|
| r6 | 1 | 0.151870 | 49=0.28761, 59=0.16735, 63=0.12026, 0=0.12012 |
| r10 | 16 | 0.042045 | 19=0.12071, 58=0.08310, 44=0.07643, 34=0.03989 |
| c20 | 71 | 0.018370 | 15=0.03544, 7=0.03252, 46=0.03237, 34=0.03142 |

The shared entry contributes $0.28761^2$ to both scores, or 54.5% of
r6 and 40.3% of c49. Removing only that term, without reoptimizing,
leaves 0.06915 and 0.12252 respectively. Both lines lose first place.
Marginals come from a fractional iterate. Their magnitudes cannot
establish the frequency of assignments in good integer solutions.

The [lookahead replay](replay_lookahead.py) builds a temporary
QPB-only executable from the checkout. It checks the root QPB against
610,181,274.1633, supplies the archived wide bound of 801,960,631 for
the initial weights, and scores a supplied union of lines. Rule 9 uses
the marginals to **select** lines. After that, each cell's contribution
depends on its QPB lookahead and grandchild information. This lets us
compare subsets of the scored lines without rerunning CP. The original
pilot used the earlier first-solve marginals.

The [scores](replay_lookahead.txt) favor r6 over c49 by 0.641%.
Even adding r10 and c20 explicitly leaves r6 ahead. The margin over
r9 is only 0.00344%. This is a Linux reconstruction with the reported
shortlist. Measuring subtree cost requires a separate solve.

## Two groups of assignments

All five leading columns belong to rows 74–79 in the published
permutation. Those rows have diameter 38 and are the six farthest
from row 6. In particular the first three entries of r6, accounting
for 82.4% of its score, correspond to columns assigned to rows 75,
77 and 76 at distances 1,469, 1,463 and 1,456 from row 6.

We expanded the [earlier enumeration](branching.md) to rows 3–12
and 74–79. **The other 64 rows stay fixed to their published values.**
Allow every assignment of the 16 remaining columns, including exchanges
between the groups. Count distinct permutations within each excess
over 818,415,043.

| Tolerance | First group alone | Second alone | Both free | r6 children | c49 children | c20 children | Distinct (r6, c49) assignment pairs |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.05% | 129 | 174 | 2,635 | 5 | 6 | 2 | 20 |
| 0.10% | 1,357 | 601 | 73,576 | 6 | 6 | 2 | 33 |

Every permutation counted preserves the two original sets of columns.
None uses `6:49`. The results show substantial diversity *within*
each group even though the dominant marginal points across them.

### Exact check of the restricted problem

The [integer calculation](two_groups.py) considers each of the 8,008
ways to allocate six columns to the second group. Fold the fixed exterior
into a constant and linear costs. For each proposed assignment take a
Gilmore–Lawler bound on its partners separately within each group by
oppositely sorting distances and symmetrized flows. Solve both outer
assignments by integer subset dynamic programming. Double the linear
term before adding the row contributions, then halve and round up.
The smallest lower bound across the 8,007 changed allocations is
830,933,896, already 12,518,853 above the reference.

To combine permutations within one allocation, let $i,j$ be the original
rows of two labels from different groups, and $u,v$ their new rows.
Add the changes from moving each group alone, then correct each such
pair by

$$
(B_{p_i p_j}+B_{p_j p_i})
(A_{uv}-A_{uj}-A_{iv}+A_{ij}).
$$

The sum of maximum absolute corrections bounds the error before this
last step. It is 18,568 for the published allocation. Enumerate all
720 permutations on the smaller side, retain every larger-side
permutation that could still meet the threshold using this error bound,
and evaluate their exact joint costs. To minimize with a pair fixed,
skip allocations whose lower bound already reaches the best solution.
Within a surviving allocation the sum of the two separate minima plus
the error bound is an upper bound, so a larger-side excess more than
twice that error above its own minimum cannot win.

| Fixed pair | Exact minimum with 64 other rows fixed | Feasible cost with only that pair required |
|---|---:|---:|
| 6:49 | 837,339,155 | 827,589,794 |
| 6:59 | 835,092,969 | 826,207,309 |
| 6:63 | 845,241,716 | 836,513,825 |

Cognac independently solved each restricted child with the other 64
pairs and the indicated pair passed via `-F`, using QPB150, rule 9,
25 lookahead steps and 30 candidates, starting one above the direct
swap value. All three runs ended with an empty frontier and the same
restricted minima as the integer calculation. The [records](crossings.json)
also include feasible permutations from the earlier full-matrix local
search. The script rescores all six on the original integer matrices.
The lower costs in the last column show exactly why the restricted
bounds cannot prune a full child.

## Next measurement

Run this on the original Mac from the checkout with the pilot solver
unchanged. It reuses the verified wide root and processes only the
actual exported child `6:49`. Share the resulting `peak.zip`.
The original four-sibling command still works.

```sh
caffeinate -i python3 -I experiments/triangle_slack/tai80b/run-nearby.py --peak
```

Compare first bound, CP steps, closure mechanism, solver CPU and
surviving children with the published-path and nearby siblings.
A cheap closure would support branching on the fractional assignment.
A large surviving subtree would motivate testing a different line.
Conclude on a change of policy only after a comparison charging all
children and measuring work below the root.

Reproduce the offline checks from the repository root with NumPy,
Python 3.10+ and a C++17 toolchain. The Mac checkpoint is unnecessary
for these two checks.

```sh
set -o pipefail
d=experiments/triangle_slack/tai80b
python3 -I "$d/replay_lookahead.py" | diff -u "$d/replay_lookahead.txt" -
python3 -I "$d/two_groups.py" | diff -u "$d/two_groups.txt" -
```
