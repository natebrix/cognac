# Adaptive spectral accuracy during CP

**Start at degree three and test switching to two later.** This was the
only cheaper schedule to retain exactly the control's survivors across
the original six replays. The default remains fixed degree three.
On two smaller nodes a reduced-cost (RC) proof was available very early.

## A shallow node from a full root replay

A33 is tai60b with `44:58,43:45,1:33` fixed. The [from-root replay](../../triangle_slack/tai60b/from_root/)
left a checkpoint with the parent matrices and 8,583 cuts. The frozen solve
retained 8,074 cuts and reached 607,048,656.82 in 110 iterations. All
four CP runs started from exactly the same saved Y, Z, scale, first bound,
primal value and pool. The degree-three trajectory reproduced the earlier
replay's printed CP bounds through iteration 220.

At 220 iterations the [results](results.csv) were

| Degree | CP CPU s | 5% CPU s | 10% CPU s | CP bound | Bound after RC | Row 6 survivors |
|---|---:|---:|---:|---:|---:|---:|
| 3 | 237.44 | 196.15 | 235.16 | 607,177,571 | 607,477,572 | 21 |
| 2 → 3 | 216.18 | 185.14 | — | 607,149,484 | 607,499,484 | 23 |
| 2 | 198.42 | 188.29 | — | 607,142,495 | 607,492,496 | 22 |
| 3 → 2 | 207.06 | 182.06 | 205.97 | 607,171,686 | 607,471,687 | 21 |

Here `23` starts at degree two and finishes at three. `32` does the
reverse. Each switches after a regular check where the running estimate
has recovered the incoming bound and closed 5% of its gap to the cutoff,
or halfway through the budget, whichever happens first. Both A33 switches
were triggered by the budget at iteration 110. Estimates only choose the
degree. The production certification and cutoff tests remain intact.

A33's cutoff is 608,215,054.05. The table's two milestone times are CPU
seconds to the first **certified** CP bound closing 5% and 10% of the
initial gap, before RC. A dash means the target was missed. The capped
RC search works in stages, so a higher post-RC node bound can coexist
with a weaker screen on the chosen line. The screen uses the underlying
certificate, and individual forced assignments have different costs.
The results describe the CP handover only. They omit the tree's scalar
inherited bound and QPB screening, and use a shorter budget than the
1,000-iteration handover and five million parent visits in the full replay.

The best candidate here was **three then two**. It kept exactly the same
21 assignments as fixed degree three. On all five deep nodes it also
matched degree three on the RC decision and the surviving assignments.
The final A33 CP bound was 5,885 lower and the observed CP cost was
12.8% lower. The [timing trace](a33-trace.csv) shows that the common
first 110 iterations already ran 6.2% faster in the second test.
Dividing the two times to 10% by their respective times to iteration
110 suggests a more conservative 6.6% saving. A same-host repeat
should alternate the order and run each arm alone.

The opposite schedule kept two extra assignments, `6:20` and `6:47`.
Both were leaves in the [historical data](../../triangle_slack/tai60b/from_root/children.csv),
costing 33.05 and 29.93 CPU seconds on that run. Fixed degree two kept
just the first extra assignment. All four kept both expensive branches,
`6:24` and `6:59`. None of these short profiles can tell us how the
different inherited pools and warm starts will change descendant work.

## Two more shallow nodes

After A33, we selected B33 and B39 from the [historical subtree
costs](../../triangle_slack/tai60b/from_root/depth3.csv). They accounted
for 443.22 and 34.47 CPU hours below depth three in the archived CP tree.
B39 had the heavier of the two remaining `1:39` subtrees. This selection
deliberately favors expensive branches. Both nodes descend from the same
`44:45,43:58` checkpoint and its 8,540 active cuts.

The new captures fixed `1:33` and `1:39` respectively. The frozen solves
each took 110 iterations, retaining 8,010 cuts on B33 (92.25 CPU s)
and 8,112 on B39 (95.34 CPU s). We replayed each saved CP input twice,
to 220 iterations with 100,000 RC visits at the node and 20,000 per
assignment. B33 ran fixed degree three first. B39 ran the switch first.
The two branches ran concurrently, each with one BLAS thread.

| Node | Degree | CP CPU s | Exit RC CPU s | CP bound | Bound after RC | Survivors |
|---|---|---:|---:|---:|---:|---:|
| B33 | 3 | 224.31 | 3.09 | 607,175,077 | 607,475,078 | 23 |
| B33 | 3 → 2 | 214.03 | 2.98 | 607,171,727 | 607,471,727 | 23 |
| B39 | 3 | 233.82 | 4.38 | 607,291,660 | 607,741,661 | 33 |
| B39 | 3 → 2 | 204.45 | 4.08 | 607,269,305 | 607,719,306 | 34 |

The [traces](expansion-trace.csv) agree exactly on the reported
certificates and estimates up to both switches. B33 switched at the
halfway cap of 110 iterations. B39 closed 5% of its initial gap at
iteration 90. Fixed degree three reproduced all 44 checks in the earlier
from-root logs to their printed precision, taking the maximum with the
incoming frozen bound. On B33 the switch just missed the 10% milestone,
closing 9.96% by iteration 220 compared with 10.25% at fixed degree.

CP used 4.6% less CPU on B33 and 12.6% less on B39. The common prefix
ran 5.3% slower in B33's switched run and 6.6% faster in B39's. Dividing
each CP time by its own time to the switch gives estimated reductions
of 9.4% and 6.4%. This adjustment assumes the same relative machine
speed throughout the run.

**One extra child could cost more than the savings.** The [masks](expansion.csv)
on B33's row 6 matched, including the published solution at `6:24`.
On B39's row 22 the switch also kept `22:2`. This was the only difference
across the 114 assignments. That one [historical leaf](../../triangle_slack/tai60b/from_root/children.csv)
used 76.00 CPU seconds, exceeding the 40.06 seconds saved across both
nodes including the exit screens. Its cost in a fresh tree could be
different. Both policies kept every historical child with descendants.
Before changing the default, test the 1,000-iteration handover and full
RC budget and measure the actual cost of any extra children.

## Two proof opportunities

The deep children were selected from archived Taillard paths. For these
cases we regenerated a cold parent, transferred the state through fp32
and solved each child with its inherited pool frozen. Three of eight children
closed before CP. Of the five left, three follow published solutions and
two are off-path tai60b children. None of the five was pruned by CP alone
within the pilot budget. At exit, all four policies closed both off-path
children via RC. On the three controls every policy preserved the published
assignment and left exactly that one child on the selected line.

After observing the first cheap RC closure, I restarted each case with
[10 and 50 iteration caps](early.csv). These are separate solves with the
normal exit certificate, so no paused process is needed. The following
figures use degree three. CPU includes the exit search.

| Child | Longer run + RC | Earliest tested proof | Visits for that proof |
|---|---:|---:|---:|
| tai60b, 23 free, 39:1 | 1,000 it, 37.76 s | 10 it, 0.51 s | 16,338 |
| tai60b, 25 free, 30:16 | 400 it, 13.74 s | 50 it, 1.77 s | 22,724 |

In both early proofs the best bound before RC was still the incoming
frozen bound. Increasing the 10-iteration parent search to [five million
visits](visits.csv) did not close `30:16` at either degree. Both closed
it within 23,000 visits at 50 iterations. The sibling `30:7` contains the
published optimum. Both degrees preserved it. At 50 iterations the
parent RC bound reached 608,215,054 and the screen left one child.

These selected observations suggest testing a **proof-only** probe for
small warm nodes at the first regular check and again at iteration 50.
Continue CP on a miss without touching the ADMM state. Score the time
spent on failed probes against the remaining CP time avoided on successes
over a larger, independent sample. A33 stayed open on the early probes.

## Reproduction

From the repository root, use a new output directory for each invocation.

```sh
study=experiments/admm_loop/adaptive
python3 -I "$study/run.py" t60m23 t60m25 t50m23 t50m26 --out /tmp/cp-degree
python3 -I "$study/run.py" t60m23 t60m25 t50m23 t50m26 --early --out /tmp/cp-early
python3 -I "$study/run.py" t60m25 --early --rc-visits 5000000 --out /tmp/cp-visits
```

The last command also runs the 50-iteration caps. The archived follow-up
contains only its 10-iteration comparison. For A33 see the regeneration
instructions in [capture.py](capture.py). It needs the original local
state and its referenced warm file, or a new root replay that can take
hours. Given the captured input, run

```sh
python3 -I "$study/run.py" a33 --a33 "$out/real.bin" --out /tmp/cp-a33
python3 -I "$study/run.py" a33 --a33 "$out/real.bin" --early --out /tmp/cp-a33-early
```

For the B33 and B39 expansion, start with the checkpoints from the
same root replay. If a child state is missing, pass
`"$out/path/b/parent.state"` in its place. Keep the warm files in place.

```sh
python3 -I "$study/capture.py" --case b33 "$out/path/b/33.state" "$out/b33.bin"
python3 -I "$study/capture.py" --case b39 "$out/path/b/39.state" "$out/b39.bin"
python3 -I "$study/run.py" b33 b39 --b33 "$out/b33.bin" --b39 "$out/b39.bin" --out /tmp/cp-expand
python3 -I "$study/expansion.py" --run /tmp/cp-expand
```

Omit `--run` to check the committed expansion data. The replay driver
builds temporary executables using the production source at `bb7a5592`.
For deep cases, [cases.csv](cases.csv) identifies each archived path via
a unique CP-fathomed anchor at its depth. [save.C](save.C) uses 300 plain
iterations, then up to 2,400 parent CP iterations on tai50b or 1,000 on
tai60b, and up to 300 frozen child iterations. Local binary snapshots
use native formats. Their [hashes](snapshots.csv) can vary across BLAS
builds. The three shallow-node hashes are in [capture.py](capture.py).
An independent rerun of `39:1` regenerated the same snapshot byte for byte.

The [study patch](study.patch) affects only the replay executable.
Each arm starts afresh. Runs on Linux AMD EPYC 9V74 used GCC 14.2 and
one OpenBLAS thread per process, with concurrent jobs. Each timing is a
single observation. The reverse schedule was added after the first three
arms. The CPU measurements include load variation. No complete Taillard
tree was solved in this study.

In the CSV files, `seconds` covers CP including RC matrix generation.
`rc_seconds` is subsequent search and screening. The parent visit budget
is 100,000 unless stated otherwise. `visits` counts parent visits only.
Each child has 20,000 visits. `mask` has a one for each survivor, in
ascending free index order on the other side of `line`. An empty mask
means the node closed before the screen. The screens use fixed archived
branching lines, or a designated free row for historically closed nodes.
`switch` gives the iteration after which the degree changes, zero for a
fixed degree. Empty milestone fields mean a miss at the in-loop checks.
