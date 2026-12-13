# Root branching on tai80b

**Column 20 is a candidate to test against row 6.** Row 10 is a second candidate.
The distinction is how near-optimal permutations distribute among children.
A child can contain many feasible permutations just above the cutoff and
still be cheap to prove. Only a matched solver comparison can measure CPU.

All indices start at zero. A row fixes its image. A column fixes its
preimage. All gaps use the published feasible objective as denominator.

## What is unavoidable?

Exchanging one pair in the published permutation is enough to find a
different assignment for **every** row of tai80b within 0.05% of the
reference. This also changes the preimage of every column somewhere in
the sample. Thus every possible root line puts known permutations this
close to the reference into at least two children.

| Instance | All swaps | Within 0.01% | Within 0.05% | Rows touched at 0.05% |
|---|---:|---:|---:|---:|
| tai60b | 1,770 | 24 (1.36%) | 87 (4.92%) | 55/60 |
| tai80b | 3,160 | 35 (1.11%) | 191 (6.04%) | 80/80 |

The relative frequency reverses between these two thresholds. These
counts alone cannot separate instance hardness from dimension.

## What can the line change?

In the [ten-row enumeration](neighbors.txt), hold the other 70
assignments at the published values. Project the **same** set of
permutations onto each candidate line. Entries count distinct children
containing at least one of those permutations.

| Line | Split of the 129 at 0.05% | Children at 0.05% | At 0.10% (1,357) | At 0.20% (25,213) |
|---|---|---:|---:|---:|
| Row 6 | 47, 46, 26, 9, 1 | 5 | 6 | 10 |
| Row 10 | 124, 5 | 2 | 4 | 8 |
| Column 20 | 74, 55 | 2 | 2 | 10 |

At 0.10%, column 20 goes to row 7 in 736 permutations and row 4 in
621. The 70 fixed rows would look artificially perfect on this test,
so we also looked for alternatives throughout both matrices.

## A broader search for counterexamples

For each of the 6,400 assignments, start from the published permutation,
put the chosen assignment in place with a swap, and hold just that pair
fixed. Repeatedly take the most improving swap among the other 79 rows.
Break ties in row order. Recompute each final cost on the original
directed integer data. Pool distinct permutations across all searches,
so each contributes to every line. This is a local search with a common
starting point. Counts depend on that choice and carry no probability
interpretation.

For each line, take the smallest observed excess over the reference
in each child, then sort these 80 excesses. The third entry measures
how far above the reference we had to go to see a third child. Column
20 had the largest third entry among all 160 lines, 973,197. We then
challenged the three candidates with 15 additional starts per child,
perturbing the starting permutation by up to five swaps while keeping
the selected assignment. This lowered the third entry for column 20 to
838,767, only 20,352 above the 0.10% threshold.

| Line | Children at 0.05% | At 0.10% | At 0.20% | Third-smallest observed excess |
|---|---:|---:|---:|---:|
| Row 6 | 4 | 6 | 11 | 176,417 |
| Row 10 | 2 | 4 | 10 | 487,672 |
| Column 20 | 2 | 2 | 13 | 838,767 |

The two experiments sample different neighborhoods. For example, the
ten-row enumeration finds a fifth child for row 6 at 0.05% that the
local searches miss. Both experiments put column 20 on rows 4 and 7
at 0.10%. At 0.20% its apparent advantage is gone. These are feasible
upper bounds on child minima. No exclusion follows from a missing witness.

For comparison, on tai60b the first pass on all 3,600 assignments
gave row 44 a third excess of 2,710,479 (0.446%), tied for largest with
row 43 and columns 45 and 58. Its first two children by this measure
are the two that [consumed 66.44 CPU hours](../../admm_loop/early_rc/dec13/frozen-check.txt)
in the live solve. This retrospective comparison is one observation.

## Implications for Cognac

The [pilot](pilot.par) used rule 9. With DNN marginals available the
[shortlist](../../../latest/branch.C#L1596-L1605) takes the highest sum
of squared marginals on each side by default. The effective shortlist
is one row and one column even with `candidates = 30`. The lookahead
compares them with 25-step child QPB and grandchild information.
[The marginals](../../../latest/bnb.C#L1894-L1912) came from the first
DNN solve. The shared warm state contains the later CP iterate.

The [follow-up replay](cp_lines.md) ranks column 20 at 71 and row 6
at 1 on the CP-final iterate. The QPB comparison still favors row 6
even when column 20 is explicitly added to that shortlist.
The following command reads the original Mac pilot's saved root,
checks its SHA-256 against the wide record and prints the top five
rows and columns plus the three candidate ranks. Pass the original
`tai80b-full-XXXXXX` directory if it moved. No solver run or rebuild
is needed. The 32-bit values approximate the ranking that
`cut.xbar = 1` would use. They cannot recover the original shortlist.

```sh
python3 -I experiments/triangle_slack/tai80b/root_marginals.py
```

For a controlled comparison, hold the root certificate, warm start,
cut pool, cutoff and downstream policy fixed. Change only the root
line, applying the usual screening to each line and charging its CPU.
Compare all first-level CPU and survivors, then follow the expensive
branches at least one more level. A line can keep many witnesses in
one child while scarcely improving its bound, leaving the hard split
for the next level. A decision to change policy should depend on total
CPU through those levels and remaining work. The published permutation
is for this retrospective experiment only.

## Reproduce the two searches

From the repository root with Python 3 and a C++17 compiler, run

```sh
set -o pipefail
d=experiments/triangle_slack/tai80b
python3 -I "$d/neighbors.py" | diff -u "$d/neighbors.txt" -
out=$(mktemp -d)
c++ -O3 -std=c++17 "$d/line_probe.cpp" -o "$out/line_probe"
"$out/line_probe" | diff -u "$d/line_probe.txt" -
```

The [C++ program](line_probe.cpp) exploits the symmetric zero-diagonal
first matrix to evaluate a swap with the sum of the two flow directions.
It checks every returned permutation's objective from scratch. The
[output](line_probe.txt) separates the initial and additional searches.
