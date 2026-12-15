# A first look at tai100b

**Keep tai80b ahead of tai100b for a solve. Test a regional flow
inequality on both.** We raised the ordinary tai100b root QPB by
39.07 million in a local experiment with the unmodified solver. The
gain persisted at a longer Frank–Wolfe limit. We have no evidence yet
of a gain over the production DNN bound with cutting planes.

All indices below start at zero. The published permutation scores
1,185,996,137 on the directed input. Gaps use that feasible objective
as denominator. These experiments establish no claim of optimality.

## What the geography suggests

Build a minimum spanning tree on the distance matrix. Split at the
largest jump in consecutive edge lengths. In tai100b the jump from
219 to 457 separates groups of 81, 13 and 6 locations. The smallest
group is S = {26, 27, 28, 29, 30, 99}. The nearest external location
is 483 away. Removing its last internal link, of length 120, separates
site 99 from the other five. All sorted row signatures are distinct
in each of the distance and symmetrized flow matrices, ruling out
nonidentity permutations preserving either matrix.

For a set of facilities T, call the sum of flows in both directions
between T and its complement the crossing flow. Minimize that quantity
over sets of a given size. The [exact search](structure.py) adds a
facility at its degree less twice its links to previously selected
members. It bounds future internal discounts by granting each remaining
member its largest available links independently. Any feasible set
supplies an enumeration cap. The QAPLIB solution supplies one such cap
and a comparison set. It does not fix the minimizer.

| Locations | Facilities in the reference | Crossing flow | Rank | Minimum |
|---|---|---:|---:|---:|
| 26–30 | 30, 32, 67, 79, 88 | 193,765 | 1 of 75,287,520 | 193,765 |
| 26–30 and 99 | add 87 | 242,696 | 5 of 1,192,052,400 | 239,965 |

For five facilities the second value is 200,945. For six, the
minimum uses 70 in place of 87. The six-set minimum **excluding 88**
is 258,805. Of the members of a minimizing six-set, excluding 88 has
the largest penalty. The [structural comparison](structure.txt)
reports all those penalties. An independent complete enumeration agreed
on both tai100b minima, both minima excluding 88 and the two ranks.

## A lower bound from that observation

Let p map locations to facilities and F(T) be the crossing flow above.
Every permutation satisfies

$$
F(p(S)) \ge 239965 + 18840\left(1-\sum_{i\in S} X_{i,88}\right).
$$

For any nonnegative weight $w$, subtract $w$ from **both** directions
of each distance crossing S. This removes exactly $w F(p(S))$ from
the QAP objective, with no factor of two left over. In the linear matrix,
add $239965 w$ to column 88 inside S and $258805 w$ outside. A permutation
takes one entry in that column. Therefore the modified objective is
pointwise at most the original. Its lower bound is valid for the original.
An incumbent from the modified problem would require rescoring on the
original input. We use only the root lower bound.

[Method](bound.py) · [Full weight sweep](bound.txt). For each instance
select the smallest geographic group as above and the facility with the
largest exclusion penalty among members of a minimum crossing set.
Use weights 0, 1/8, 1/4, 1/2, 3/4 and 1 times the shortest crossing
distance, rounded down. The table selects the best measured conditional
bound at the usual 150/100 FW limit/give-up settings. The plain variant
pays the unconditional minimum throughout the column. All figures are
in millions of objective units.

| Instance | Best weight | Ordinary QPB | Plain cut | Conditional cut | Gain | Remaining gap |
|---|---:|---:|---:|---:|---:|---:|
| tai60b | 203 | 410.082 | 412.156 | 412.392 | 2.310 | 32.20% |
| tai80b | 301 | 610.181 | 626.979 | 630.314 | 20.133 | 22.98% |
| tai100b | 483 | 889.750 | 924.788 | 928.822 | 39.072 | 21.68% |

At 1,000/1,000 the gains at these same weights are 1.957, 19.796 and
38.276 million. Most of the improvement comes from separating a shared
distance component. The conditional term adds 4.034 million on tai100b.
Weight matters. For example the full distance of 812 on tai60b loses
32.10 million. Always retain the original bound when comparing.

The zero-weight controls use the same root QPB as the
[ordinary lookahead runs](lookahead.txt). Pricing uses rule 2 to
avoid paying for lookahead after measuring the root. On the original
objectives, [rule 4](root.par) with 30 candidates per side and 25 FW
lookahead steps chose c54 on tai60b, c23 on tai80b and r28 on tai100b.
It retained all children in each case. Rule 9 with DNN marginals can
choose a different line. Only the original runs include that rule 4
work in their CPU figures.

## How rigid is the group?

We [enumerated](region.cpp) every rearrangement of S allowing up to two
additional locations to change. Each permutation is counted once, with
both extra locations required to change when two are selected. Of
135,732,960 permutations, none improved the reference. The [minima](region.txt)
illustrate three different questions.

| Required change | Smallest excess within this neighborhood |
|---|---:|
| Change which five facilities occupy 26–30 | 983,943 |
| Change which six occupy S | 372,953 |
| Move facility 88 out of S | 15,765,687 |

The last result holds only in that neighborhood. A broader search
[found a cheaper move](lines.txt) at 15,761,539, or 1.329% above the
reference, using three outside locations. This is an upper bound on
the extra cost of moving 88 out. No fixing follows.

For the broader test, force every assignment in turn by swapping
from the published permutation, hold it fixed, then repeatedly take
the best improving swap elsewhere. Pool distinct results and recompute
each cost on the original matrices. The first pass yielded 9,736 distinct
tai100b permutations. For each possible branching line count how many
children contain at least one such witness within each tolerance.

| Instance | Minimum / median at 0.10% | Minimum / median at 0.20% | Minimum / median at 1% |
|---|---:|---:|---:|
| tai60b | 2 / 8 | 2 / 13 | 8 / 29 |
| tai80b | 2 / 10 | 6 / 17 | 8 / 44 |
| tai100b | 2 / 13 | 5 / 20 | 6 / 79 |

We challenged c12, c88 and r99 with 15 additional starts per child,
perturbing up to five swaps. The sample grew to 10,340. At 0.10%,
c12 still had only two occupied children, at locations 68 and 66.
At 1%, c88 had six, exactly S. The sample is centered on one solution
and the number of starts grows with dimension. An unobserved child
might contain an equally good permutation. Witness counts are neither
predictions of surviving children nor measures of solve CPU.

## Limits and next test

The QPB ordering is unreliable for forecasting a solve. The
[historical full roots](../tai80b/README.md#earlier-root-comparisons)
had gaps of about 0.48% on tai60b and 2.08% on tai80b after CP, despite
the weaker initial relative QPB on tai60b. The priority is to measure
whether the displayed inequality is violated on a late DNN iterate
and whether explicitly adding it improves the **certified** bound at
equal CPU. A good initial target is the analogous tai80b group 74–79
and facility 49. Keep the original objective for the solver.

This pilot used no AWS capacity. The current subspace CP workspace at
100 free assignments with three Y/Z states can require about 18.7 GiB
before other allocations, above this local 16 GiB limit. RC currently
allows at most 80 free assignments. Simply changing that ceiling to
100 would violate the [exact-double objective guard](../../../latest/rcbound.C).
We did not run a 100-free CP or RC solve.

## Reproduction

From the repository root with the solver built, NumPy, C++17 and
Python 3.10 or later, run the following. Use a fresh temporary
directory. The last two steps each take several minutes on one core.
The ordinary root trace includes host-specific CPU time.

```bash
set -e
d=experiments/triangle_slack/tai100b
w=$(mktemp -d)
python3 -IB "$d/verify.py"
python3 -IB "$d/structure.py"
python3 -IB "$d/bound.py"
c++ -std=c++17 -O3 "$d/region.cpp" -o "$w/region"
"$w/region"
python3 -IB "$d/lines.py" "$w"
python3 -IB "$d/bound.py" --lookahead
```

[Verification](verify.py) checks the cut enumeration and both minima
against exhaustive search on 25 random small cases. It compares the
transformed and original objectives on all 231,120 permutations there.
The raw production solver data files and settings are unchanged.
