# Geographic packets after branching

The [Mac c25 comparison](replay.md) ran at depth **zero**. The parent
had all 80 rows and columns free. Restricting c25 was a temporary test
of 20 alternatives at once. No branch on row 6 or column 25 had yet
been followed. The separate [tai40b proof](replay.md#tai40b-after-the-existing-row-screen)
also used a root, on the actual branching row after RC had kept 13 of 40
assignments. That root's 0.168% gap was much smaller than tai80b's 2.01%.

The [peak](../peak.txt) and [c7 comparison](../c7.md) include ten
distinct tai80b children on r6 after removing duplicates. One closed.
Nine kept all 79 assignments, leaving 711 grandchildren under those
nine parents. Their gaps ranged from 1.01% to 1.67%. The sample is
selected and these grandchildren were counted, not solved. The c7
alternatives overlap the r6 partition and must be kept separate.

## A below-root test on tai35b

**One geographic group proved 18 of 33 children at each of three
depth-two nodes.** Each line had survived a 20,000-visit RC screen
per child without a single exclusion. The three nodes shared a parent
and the same geographic division. Count this as one example of a
repeated pattern. The question is how much the solver can save when
many siblings need similar proofs.

We used the [small pilot](README.md#small-root-experiments) with one
BLAS thread per process, an initial objective one above the reference,
and no guide. The root used the earlier pilot settings. At depth one
and below we enabled the child RC screen, with parent RC search off.
We kept the original branch choices and the saved 32-bit warm states.
This is an exploratory replay on Linux, with short CP budgets.

1. At the root the solver selected r19. Order its 35 alternatives by
   decreasing nonnegative diagonal marginal. Take ranks 1, 6, 11, 16,
   21, 26, 31 and 35, with index as tie-breaker. Seven closed at the
   first DNN bound. The top-ranked assignment, 19:26, branched on r18.
2. At 19:26, RC eliminated 20 of 34 children. Test **all 14** survivors
   individually. Eleven closed and three branched. The three all chose
   c5. Their two prior fixes were 19:26 and 18:j in the table below.
3. The distance components were 0–17, 18–19 and 20–34. The second
   component had just been fully assigned. At each node rows 20–34
   held most of the c5 marginal mass. Test the complement, rows 0–17,
   from the parent's warm state and frozen cuts. Compare with the 18
   smallest individual c5 marginals. Both arms used a cap of 200.
4. Independently process all 33 ordinary children of each line one
   level further. Compare both arms against these same child timings.
   Only charge or credit work on this level. Do not combine savings
   across overlapping arms.

| j | Gap | Mass on 20–34 | Geographic steps | Proved | Group CPU s | Displaced CPU s | Marginal control steps / proved |
|---|---:|---:|---:|---:|---:|---:|---:|
| 8 | 0.722% | 0.9489 | 30 | 18 | 3.06 | 41.82 | 200 / 0 |
| 12 | 1.086% | 0.9331 | 60 | 18 | 5.36 | 60.36 | 200 / 0 |
| 33 | 0.628% | 0.9367 | 30 | 18 | 2.64 | 40.41 | 64 / 18 |

Across all 99 ordinary children, the replay cost **722.16 CPU s**.
Substituting the three geographic proofs for the corresponding child
work gives **590.64 s (18.21% saved)**. The equal-size marginal controls
give 709.33 s (1.78% saved). These are common-time comparisons. We
measured every child once and changed only the work replaced. Both
policies leave the same 65 grandchildren below these lines. Their cost
is unknown and excluded here.

All 54 geographic members closed in the first DNN phase when processed
individually. The geographic proof calls cost 11.06 CPU s against 142.58 s
displaced, saving 131.53 s. The marginal controls cost 38.08 s including
the misses and displaced 50.92 s, saving 12.84 s. The mass sums are
approximate iterates. Only the certified bounds can remove assignments.

### Counterexamples and cost of deciding

At the preceding r18 line, only row 18 remained in its geographic
component. The row rule grouped 13 of the 14 survivors and proved none
in 200 steps (18.36 CPU s). Splitting into the other two components
proved none either. The **seven lowest marginals**, by contrast, closed
in 48 iterations, costing 4.30 s against 15.25 s of individual work.
A policy that tried the geographic union here before the three c5
attempts would have to subtract this 18.36 s from their saving.
Charging exactly one geographic attempt on each of the four lines
leaves 113.17 s saved across 831.26 s of ordinary child work (13.61%).

Also, in the [tai30b study](README.md#cpu-and-the-surviving-tree) RC
had been off. We replayed every depth-one node that branched in those
three alternative partitions with the same child screen as above.
The 14 lines originally retained 29 children apiece. With screening,
nine lines kept none, four kept one and one kept two. A packet operation
designed for broad lines would have little to do in that sample.

## How often does a broad line survive at a small gap?

In [tai60b-next-base](../../../../infra/phase1/runs/tai60b-next-base/),
26 of 169 nonroot branching records had at least four children and a
relative gap no larger than the tai40b example. The cutoffs here are
descriptive. Four was the size of the successful tai40b packet.
The tai35b results above would be missed by such a strict gap rule.

| Parent set | Parents | Children | Total child CPU h | First DNN closures | Cut-phase closures | Branch records |
|---|---:|---:|---:|---:|---:|---:|
| All 26 | 26 | 383 | 31.23 | 3.61 h | 15.39 h | 12.23 h |
| Depths 3–4 | 13 | 167 | 19.70 | 1.74 h | 11.28 h | 6.68 h |
| At least 13 children | 8 | 271 | 15.17 | 3.13 h | 6.00 h | 6.04 h |

These rows overlap. Immediate child work in the first row is 53.2% of
the tree's 58.74 node CPU hours. Of that, the 332 independent DNN or
cut-phase closures accounted for 19.00 h (32.3% of tree CPU). The latter
includes many expensive cases whose joint bound could be weak. All 13
depth 3–4 parents share the prefixes exchanging 44:45 with 43:58. The
[other runs and thresholds](width.txt) are sensitivity checks.

**What to try next.** Retain the ordinary branch line, screen with RC,
and look for an entire remaining distance component with very little
marginal mass on a column line. Count actual CPU after every failed test.
Keep row and column decisions separate. The latter have a direct
geographic partition. A fixed depth or a universal 0.168% gap threshold
would miss the structure observed here. The next useful measurement is
the frequency of such opportunities on a large tree, including the cost
of tests in nodes where individual children were already cheap.

## Verification

From the repository root, these commands make no solver calls.

```bash
d=experiments/triangle_slack/tai80b/grouped
python3 -I "$d/below.py"
python3 -I "$d/width.py" | diff -u "$d/width.txt" -
```

[Records](below.zip) include the settings, literal requests, trace
lines, nonnegative Y diagonals and hashes of their warm tokens. The
audit reconstructs both group selections and charges every attempt on
the three c5 lines. The [diagnostic](group_probe.C) reads the original
fixes from a single shared parent, reduces the QAP, keeps the cut
indices in original coordinates and converts masks to local indices.
It reads the checkpoints without modifying them. The tiny enumeration check now
exercises both axes and depths 0, 1 and 2. It compared 1,220 member
bounds with exact constrained minima, with no violation.

For a numerical replay, complete the [small study scratch setup](README.md#reproducing-the-small-study)
through `lines.py`. Use the same scratch directory and run
`python3 -I "$d/below.py" --replay` once. This creates a new `below/`
and replays the recorded requests. The archived run processed up to
four independent tasks at a time. It resumed the union of the members
proved by either arm and the remainder in separate batches at each c5
line. The serial reproduction processes the whole line at once. The
timings are node CPU and CPU inside the group bound, excluding process
startup, reading states and selecting the masks. They do not measure
a complete solve or include deeper descendants.
