# Grouped branching with warm bounds

**Try grouping as a way to prove several children at once on a good branch line.**
On tai30b column 19, a single proof replaced 20 children and saved 35.0%
of immediate child CPU on that line. The same column left 145 grandchildren,
versus 58 on Cognac's chosen row. That difference matters more than a
count of assignments removed. Keep the existing branch choice on tai80b
where [neither c25 group pruned anything](replay.md). In a tighter
tai40b replay, a geographic packet saved 19.34 CPU seconds on four
children of the existing branch row.

**[Below the root](below.md)**, three related depth-two nodes on tai35b
each kept 33 children after RC. One geographic packet per node closed 18
children. The three calls saved 18.21% of immediate CPU across the 99
children. The follow-up also examines where broad lines occur on tai60b.

**[Which line should get the packet?](policy/README.md)** The experimental
screen kept Rule 9's choice intact and saved 136.67 CPU seconds on the
96 immediate children of three more tai35b columns. On two row wins,
the competing column suggested a smaller packet on the winning row itself.

[One rule for both axes](policy/README.md#one-rule-for-rows-and-columns)
saved 8.71% of CPU through depth four in a fixed-tree tai35b replay.
The new depth-four proofs also closed on c34. An equal-size control
saved slightly more CPU there.

## What is being bounded?

For a column j and a set of rows S, the branch is the disjunction
“some i in S maps to j”. The assignment equations make it equivalent to
setting every cell (i,j) outside S to zero. For a row, transpose the rule.
A partition covers all assignments on the line. A single packet also works,
with the untested assignments kept as ordinary children.

[The diagnostic](group_probe.C) warm-starts Cognac's DNN bound with the
parent's Y, Z and cut pool. It passes these zeros through the hard
elimination mask, with no penalty or new constraint format. It keeps the
cut pool fixed. Every integer solution belonging to a member remains
feasible in this relaxation. A certified lower bound above the solver
cutoff therefore rules out all members. If the group stays open, a
certificate for a restricted member can still rule out that member.
Marginals, witness scores and the primal objective never prune.

Two ways to use this distinction in tree search are worth separating.

* **Screen a line.** Restrict, bound, discard the mask, then issue ordinary
  surviving children. If RC already screened a line, intersect the proposed
  sets with its survivors. Skip empty and singleton tests. A failure costs
  CPU but preserves the original children. No change to depth, checkpoints,
  work distribution or the estimator is needed. For a warm packet policy,
  try a geographic component as the initial packet, then consider splitting
  at a component boundary before cutting a score-sorted list in half.
* **Keep a group as a node.** This could postpone choosing the exact row
  while the next branch acts on another line. It also keeps all n rows
  and requires every descendant path to preserve the restrictions through
  reduction, symmetry handling, incumbent checks and restart. A group proof
  on c19 cannot simply delete children from r22. Defer persistent nodes
  unless the single-line screen leaves substantial value on the table.

## Small root experiments

These are exploratory, zero-based, single-threaded Linux replays. The
QAPLIB objective plus one was supplied, without a permutation. The integer
cutoff was the objective plus 0.05. The shared roots used 60 first DNN
iterations and up to 250 cutting-plane iterations, 32-bit warm data and
no RC. The root gaps on tai25b, tai30b and tai35b were 1.15%, 1.87% and
3.17%. Similar percentage gaps need not imply similar difficulty.

[The draw](design.py) joins rows connected by distances at most one tenth
of the maximum distance. Rank columns by squared norm of the nonnegative
part of the final Y diagonal. For each of the first three columns, sort
components by increasing total marginal mass. Compare each component with
a disjoint slice of the same size from the individually sorted marginals,
using the same warm state and iteration cap. Components partition a column.
Different columns cover the same permutations in different ways.

| Root | Members closed in 60 steps, geography | Matched mass | Original row | Row complement at 200, geography / mass |
|---|---:|---:|---:|---:|
| tai25b | 61/75 | 61/75 | 18 | 20/20 and 20/20 |
| tai30b | 14/90 | 0/90 | 22 | 0/11 and 0/11 |
| tai35b | 20/105 | 18/105 | 19 | 0/33 and 0/33 |

The last column tests a different question. For each label, predict the
component with most aggregate mass. On the original branch row, group the
labels predicted to lie elsewhere. Compare with the same number of
lowest-mass entries on that row. Splitting by the predicted component
also failed to close any of those entries on tai30b and tai35b.

### Which sets can be proved together?

On tai30b the components are 0–9, 10–25 and 26–29. Leave out the one
with most mass and test the union of the others against the same number
of smallest marginals. With 150 steps none of the unions closed.
With a fresh 200-step allowance for both methods, two closed. Values below
are certificate minus cutoff, rounded to objective units.

| Column | Rows in union | Members | Geo steps | Geo slack | Control slack | Geo CPU s |
|---|---|---:|---:|---:|---:|---:|
| 24 | 0–25 | 26 | 200 | −3,784,391 | −3,784,391 | 11.16 |
| 19 | 10–29 | 20 | 170 | +6,633 | −2,926,000 | 8.33 |
| 12 | 0–9, 26–29 | 14 | 180 | +7,913 | −2,730,835 | 10.10 |

On c24 the masks were identical. On c19 they shared 16 rows. **Both**
sets consisted of 12 first-DNN closures and eight cut-phase closures in
the individual replay. On c12 they shared ten rows and both had ten
first-DNN and four cut-phase closures. All the controls on these two
columns would close individually. The distinction was whether they
could be proved together cheaply. Even at 350 iterations the c19 and c12
mass controls remained 2.42M and 2.11M short, respectively.

Trying the two components separately from the same parent, with a cap of
150 **each**, closed c19 in 20 + 113 iterations (6.11 CPU s), c12 in
28 + 130 (8.74 s). The matched slices closed neither. On c24 both
geographic attempts failed and cost 13.13 s together. These are fresh
alternatives to the union test. An actual retry after a failed union
would need to pay for the initial miss too.

### CPU and the surviving tree

| Line on tai30b | Full child CPU s | First DNN | Cut | Branch | Grandchildren | CPU s displaced | Group CPU s | Net saving on line |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r22, original | 159.02 | 8 | 20 | 2 | 58 | — | — | — |
| c19 | 157.65 | 12 | 13 | 5 | 145 | 63.45 | 8.33 | 35.0% |
| c12 | 176.50 | 10 | 13 | 7 | 203 | 26.39 | 10.10 | 9.2% |

The percentage uses the ordinary child trace for both sides, subtracting
only work on proved members and charging the 200-step union probe. We
also replayed the ten c19 survivors alone. Their node fields matched
exactly except time. This measured 89.53 + 8.33 = 97.86 CPU s, 37.9%
below the full c19 replay. Prefer the common-time 35.0% comparison to
avoid taking credit for the faster survivor timings. The c12 estimate
uses subtraction alone. If choosing c19 incurred **all three** geographic
union probes, charge 29.58 s against the same 63.45 s, leaving 21.5%.

Timings are summed child node CPU and CPU around the native group call.
They exclude root preparation, selection, process startup and subsequent
levels. The column frontiers share the parent bound and warm state with
neutral predictions. The original row retains its QPB predictions. No
full solve speedup follows from this table. Selecting the best arm here
is retrospective.

### Can the survivors reuse the group's state?

On the top column of each root, try the component with most mass for
60 iterations. It stayed open in each case. Contract either the original
parent or the group's Y/Z into each member, with the same cut pool and
60-step child allowance, alternating order. The column restriction is
satisfied by the fix, so clear the mask before reducing dimensions.

All ten bounds improved with the group start. Both methods closed the
same two children. Child CPU fell from 24.81 to 21.90 s but the three
group calls cost 10.16 s, bringing the total to **32.06 s**. A failed
probe already paid for might help, but paying solely for a new start
looks unattractive. Keep the original child starts for now.

## What translates to larger problems?

* [Historical traces](group_history.md) put the opportunity on existing
  lines in perspective. At two related tai60b c31 parents the 27
  outside children each time all closed. Together they cost 1.39 CPU
  hours. That is the work at stake, before proving either group. The
  analogous retrospective signal was less convincing on tai50b.
* [tai80b geography](group_geometry.md) compares all 6,400 assignments
  against the existing feasible pool. Columns 7 and 25 both isolate the
  same 29 rows within the root gap by this test. Among unions of whole
  components covering at least 20 rows, c25 on rows 3–12 and 33–42 had
  the strongest minimum observed excess. After additional local search it
  was still 29.13 million. A witness gives an upper bound on a constrained
  optimum. Even a large excess provides **no pruning guarantee**.
* These are different exploratory grouping rules. The archive uses
  complete linkage, the small test uses a relative distance threshold,
  and the 80-row scan uses the stable partition at distances 91–139.
  The last scan uses a reference-seeded pool, so it is a way of finding
  a promising test case only. The small-root rule needs no known solution.

### Replaying the pair on the original Mac

Keep the wide pilot and the c7 lab in place. The first command checks
the original saved root and warm hashes and compiles in a separate
temporary directory. It performs no DNN iterations. The second runs
one process at a time, at most 200 iterations each on c25 for the
geographic group and the 20 lowest marginal masses. If the sets are
identical it runs only once. No NumPy dependency for this pair.

```bash
cd ~/dev/cognac
p=experiments/triangle_slack/tai80b/grouped/probe80.py
python3 -I "$p" --check &&
caffeinate -i python3 -I "$p" --run
```

Default input is `~/dev/tai80b-c7/root/root.state`. The launcher
checks its external warm file too. It builds the solver objects at
`b50b6aad` and the original root diagnostic at `3f099b47`. It caches completed
arms under `~/dev/tai80b-groups`. Rerun the same command after an
interruption. The summary is printed and the requests, state hashes,
member bounds, CPU and wall times are in `results.json` there.
The [completed pair and follow-up](replay.md) compare CPU, bound gains
and member closures. No repeat is required to read the records.

## Reproducing the small study

[small.zip](small.zip) holds settings, region lists, root traces, literal
probe requests, member and group records, and all four depth-one traces.
From the Cognac checkout, `python3 -I experiments/triangle_slack/tai80b/grouped/audit.py`
checks the archived counts, the reference assignments, surviving children
and CPU calculation without running the solver. The historical and geometry
notes give their own reproduction commands.

To rerun the native diagnostic, work in a fresh directory. Use the same
BLAS for both builds. Linux here used single-threaded OpenBLAS. The
optional synthetic test needs NumPy. It checks 1,220 member bounds in
298 row and column masks at depths zero through two against exact
constrained minima over the 40,320 permutations of one seeded size-eight
instance. All passed, including 1,049 above cutoff.
This exercises numerical certificates on one example.

```bash
set -eu
d="$PWD/experiments/triangle_slack/tai80b/grouped"
work=$(mktemp -d)
git archive b50b6aad Makefile latest 'qaplib/tai*b.dat' 'QAPSOLN/tai*b.sln' | tar -x -C "$work"
cp "$d"/group.mk "$d"/group_probe.C "$work"
cd "$work"
unzip -q "$d/small.zip" -d records
cp records/*.par records/*.txt .
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
make -j3 solver
make -C latest -f ../group.mk group_probe
python3 -I "$d/tiny.py"
for n in 25 30 35; do
  v=$(awk 'NR==1 {print $2+0}' QAPSOLN/tai${n}b.sln)
  mkdir -p n$n/warm
  QAP_NODE_TRACE="$PWD/n$n/trace" QAP_DNN_TRACE="$PWD/n$n/dnn" \
    QAP_DNN_WARM_DIR="$PWD/n$n/warm" latest/bnbdrv -p "$n.par" -u "$((v+1))" \
    -d 0 -o "n$n/root.state" "qaplib/tai${n}b.dat" > "n$n/log" 2>&1
  python3 -I "$d/design.py" "$n" | diff -u "records/n$n/groups" -
  for run in groups handoff row combined combined200 long extend; do
    test -f "records/n$n/$run" || continue
    ./group_probe "qaplib/tai${n}b.dat" "n$n/root.state" "$v.05" \
      < "records/n$n/$run" > "n$n/$run.txt"
  done
done
python3 -I "$d/lines.py"
for line in r22 c19 c12 c19kept; do
  QAP_NODE_TRACE="$PWD/n30/$line.node" QAP_DNN_TRACE="$PWD/n30/$line.dnn" \
    latest/bnbdrv -p 30.par -d 1 -r "n30/$line.state" -o "n30/$line.end" \
    qaplib/tai30b.dat > "n30/$line.log" 2>&1
done
```

Each request is a tag, zero-based line, iteration cap, child handover cap
(zero skips handover) and member indices. A tag beginning with `row-`
selects a row. Each group output gives tag, line, size, iterations,
certified lower bound, members proved, cuts retained and CPU seconds.
The `long` file is the component test at 150, `extend` the 350-step
control. Reproduction can differ with the numerical library and host.
