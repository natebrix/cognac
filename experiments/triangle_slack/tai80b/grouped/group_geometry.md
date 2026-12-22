# Which distance groups are worth testing on tai80b?

**Columns 7 and 25 isolate the same 29 rows.** Both are worth testing if
a packet bound becomes effective at this gap. Use the remaining 51 rows
as a source of test packets. The evidence is heuristic and cannot remove
any assignment.

## Construction

Connect rows whose distance in the first matrix is at most 91 and take
connected components. This makes seven groups. Every threshold from 91
through 139 yields the same partition. No property of the objective makes
the rows in a group interchangeable.

For each of the 6,400 assignments, take the lowest objective attained by
forcing it with a single swap in each of the 14,711 archived permutations.
Keep an unchanged permutation when it already has the assignment.
Recompute each winning score from the directed integer data. Count a
group's entire size if at least one row in it has an assignment to the
column with an observed excess of at most 16,454,412 above 818,415,043.
This threshold is the gap from the reference to the wide pilot root.
Smaller counts leave more assignments to try in speculative packets.

Columns 7 and 25 tie for first with 29 rows. Each of these 29 individual
assignments also has a witness within the gap. The same two columns win
when the groups are refined, all the way down to singleton rows. At
distance 140 the first group joins the 21-row group and the count jumps
to 50. Columns 23, 32 and 51 then lead with 44. The ranking depends on
granularity.

## Challenge the two leading candidates

For each of the 160 winning permutations on these columns we tried 1,500
more tabu moves holding the assignment fixed and retained the best
permutation seen. The table gives the smallest resulting excess in
millions for each group. Rows and columns are zero-based.

| Rows | Size | Column 7 | Column 25 |
|---|---:|---:|---:|
| 0–2 | 3 | 13.427 | 11.722 |
| 13–32 | 20 | 7.294 | 0 |
| 74–79 | 6 | 0 | 7.216 |
| 43–60 and 71–73 | 21 | 17.401 | 19.049 |
| 61–70 | 10 | 17.934 | 17.526 |
| 3–12 | 10 | 24.413 | 35.740 |
| 33–42 | 10 | 24.700 | 29.133 |

The split persisted for both columns. As a second heuristic, require
at least 20 rows per packet and take whole groups. Maximize the smallest
witness excess in a packet. Before the tabu challenge, the top three
columns were 25 at 30.952M, 7 at 24.438M and 79 at 23.840M. The minimum
in the winning packet remained 29.133M after the challenge.

If evaluating one speculative packet by this criterion, try column 25
on rows 3–12 and 33–42 first. For a pure
geographical test, use each ten-row group separately. A geometric
partition alone makes no prediction about whether the relaxation can
prove the group.

The existing column 7 probe at 4:7 illustrates the risk. Its best
witness here is 24,533,241 above the reference, yet the individual
child ended 9,576,027 below the cutoff with all 79 grandchildren open.
The absence of a good witness may reflect the starting pool, the short
search or actual cost. The reported excesses are upper bounds on
constrained integer optima. Any pruning needs a separate valid lower
bound. A grouped solve must pay for itself through closures or cheaper
survivors, charging all failed attempts.

## Reproduce

Run from the Cognac root.
The scan and challenge together took about 15 CPU seconds on Linux.
They read the reference-seeded witness pool and do not run Cognac.
The group choice is an offline diagnostic. A production policy would
need a solution-independent way to decide which packets to try.

```bash
set -o pipefail
c=experiments/triangle_slack/tai80b
d="$c/grouped"
out=$(mktemp -d)
c++ -O3 -std=c++17 -I"$c" "$d/group_geometry.cpp" -o "$out/scan"
gzip -dc "$c/c7-pool.txt.gz" | "$out/scan" | diff -u "$d/group_geometry.txt" -
```
