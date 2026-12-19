# Can we use the column information when a row wins?

**Keep the line choice.** On tai35b, one packet on each of three newly
observed column wins saved 19.41% of immediate child CPU. When a row
won instead, we found two cases where the rival column singled out an
assignment on the winning row. Keeping that assignment and bounding
the rest of the row together saved another 10.26 CPU seconds in a
separate offline comparison. All of these nodes belong to one closely
related family. We have no whole-solve estimate from this experiment.

## Where the rule fits

[Rule 9](../../../../../latest/branch.C#L1596-L1607) in this configuration
shortlists one row and one column using concentration of DNN marginals
when both are allowed. It uses QPB lookahead to
[choose the line](../../../../../latest/branch.C#L1743-L1780). Symmetry
can restrict the choice to rows. Other rules have different scoring,
and strong branching can choose a line when enabled.

[Child generation and RC](../../../../../latest/bnb.C#L2067-L2108)
follow the decision. The experimental [screen](geo_screen.h) runs
immediately after RC, before warm starts are attached to the children.
It has no influence on the shortlist, score or decision. Location groups
are convenient on columns because rows index locations in this input.
The proof mechanism works in either orientation.

For a column with at least five survivors, build connected components
of the original locations using edges at most 10% of the maximum distance.
Sum the nonnegative part of the outgoing DNN diagonal over every free row
in this column, including cells eliminated by RC. If one component has
at least 90% of this mass, at least one survivor lies inside it and at
least four lie outside, try one proof covering the outside survivors.
These exploratory settings came from [the first panel](../below.md).

The mask forbids all other entries of this column. Any permutation in
one of the tested children still satisfies the restriction. Warm-start
from the parent's live state and fixed pool with a 200-iteration cap.
Remove the group only if the certified lower bound exceeds the cutoff.
A miss leaves all children untouched. There is no depth test.

## Natural column wins

Complete the original eight root assignments by running all remaining
27 on r19, then all 11 surviving children of the three new branching
parents. Exactly three of the 11 branched. They all chose c5, with
the two fixed locations exchanging roles relative to the first panel.
The in-tree screen also reproduced 18 removals on each of the original
three c5 lines. We exclude those repeats from the totals here.

| Fixes | Share | After RC | Proved | Steps | All child CPU s | Displaced s | Proof s | Net s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 19:8,18:26 | 94.44% | 33 | 18 | 38 | 223.88 | 49.89 | 3.06 | 46.83 |
| 19:12,18:26 | 92.62% | 33 | 18 | 50 | 316.47 | 57.64 | 3.86 | 53.77 |
| 19:33,18:26 | 93.75% | 30 | 17 | 23 | 163.76 | 37.67 | 1.61 | 36.07 |
| Total | | 96 | 53 | | 704.11 | 145.19 | 8.53 | 136.67 |

Each ordinary child was timed once. All 53 removed children closed in
the first DNN solve individually. Replace their node CPU by the timed
screen calls, giving 567.44 CPU seconds for this level. The timer includes
group formation and excludes logging and list compaction. The comparison
holds parent work constant and omits descendants. All surviving checkpoint
node lines, shared warm metadata and DNN payloads matched. The survivors
created 47 grandchildren. Their CPU is unknown.

## What if we override a row win?

At all four branching depth-one nodes, Rule 9 chose r18. The
[second patch](contest.patch) forces its other shortlisted candidate
after measuring both scores. The column then gets its own RC screen
and the same geographic policy. Numbers are children remaining.

| Parent | Row after RC | Column | Column after RC | After packet | Column result |
|---|---:|---|---:|---:|---|
| 19:8 | 4 | c26 | 31 | 1 | 18:26 |
| 19:12 | 6 | c26 | 34 | 1 | 18:26 |
| 19:33 | 1 | c26 | 6 | 1 | 18:26 |
| 19:26 | 14 | c12 | 34 | 34 | 67.4% share, skipped |

For c26 the dominant component consists of locations 18 and 19.
Location 19 is already fixed. A proof excluding all other possible
locations for 26 forces **18:26**. The row branch's child at this cell
has exactly the same checkpoint fingerprint, including its warm start.
The three column proofs therefore displace only 3, 5 and 0 row siblings.
The last proof cost 1.39 s plus 0.17 s extra RC for no gain. In the c12
case we stopped after counting children. We cannot compare its subtree.

A simpler alternative is to keep r18. At the first two parents the
diagonal share of 18:26 on the row was 97.14% and 96.42%. We tested
two masks offline with [group_probe](../group_probe.C) on the saved
32-bit parent and the same cutoff. Both gave whole-group certificates.

| Parent | Ordinary siblings CPU s | Allow only those siblings on r18 | Forbid 18:26 alone | Net via row |
|---|---:|---:|---:|---:|
| 19:8 | 5.923 | 3.458 | 3.188 | 2.465 |
| 19:12 | 16.680 | 8.881 | 8.583 | 7.798 |

These are alternative proofs of the same exclusions. Count only one.
This exploratory row test used all three or five siblings after seeing
the column results. It has a different minimum width from the column
test. A useful next test is to protect one dominant cell on either
orientation and charge every attempt, including misses. Showing a
column bonus pays would require measuring the change in descendant CPU.

## A check on tai60b

[The archived tree](opportunities.txt) has 52 column choices. Only two
split into usable complements at the 10% distance threshold. With hindsight,
the best all-closing complements on those lines cost 0.344 of 58.744 CPU h.
Finer components at 5% expose 3.852 h if cut-phase closures count.
These are costs of children that closed individually. Group success,
marginal concentration and proof costs are unknown.

In the older [same-parent study](../../../../tai60b_lines/README.md) before
RC, all 58 r1 children cost 12,449 CPU seconds. The 20 branching c26
children alone cost 21,719 seconds. Even free proofs of its other 38
children would have left a more expensive immediate level.

## Reproduction

Run these checks at the Cognac root. The compressed JSON contains raw
node, DNN, RC, contest and group records plus hashes of the retained
checkpoint fields. The checks audit trace consistency and accounting.
Recomputing the numerical bounds requires the scratch build.

```bash
d="$PWD/experiments/triangle_slack/tai80b/grouped"
python3 -IB "$d/policy/check.py"
python3 -IB "$d/policy/opportunities.py" | diff -u "$d/policy/opportunities.txt" -
```

To repeat the timing study, use Python 3.10+ and the same single-threaded
BLAS across builds. The archived run used Linux and OpenBLAS with multiple
independent processes. Times vary by load and machine. The replay runs
serially and expects this tree's labels. The zero-context screen patch
is specific to the pinned source.

```bash
set -eu
d="$PWD/experiments/triangle_slack/tai80b/grouped"
work=$(mktemp -d)
git archive c183238e Makefile latest qaplib/tai35b.dat | tar -x -C "$work"
cp "$d"/group.mk "$d"/group_probe.C "$work"
cd "$work"
unzip -q "$d/small.zip" 35.par 35.txt
unzip -p "$d/below.zip" n35/screen.par > screen.par
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
make -j3 solver
make -C latest -f ../group.mk group_probe
cp latest/bnbdrv base
cp "$d/policy/geo_screen.h" latest/
patch -p1 < "$d/policy/screen.patch"
make -j3 solver
cp latest/bnbdrv screened
patch -p1 < "$d/policy/contest.patch"
make -j3 solver
cp latest/bnbdrv contest
mkdir -p n35/warm
QAP_DNN_WARM_DIR="$PWD/n35/warm" ./base -p 35.par -u 283315446 -d 0 \
  -o n35/root.state qaplib/tai35b.dat > root.log 2>&1
python3 -IB "$d/policy/records.py" > replay.json.gz
python3 -IB "$d/policy/check.py" replay.json.gz
```
