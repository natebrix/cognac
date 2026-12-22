# tai80b row 11 versus row 75

**Keep the existing shortlist.** At both targeted parents, the stock
choice of row 75 cost slightly more at depth two and generated more
children. Its children were cheap enough to reverse the comparison
one level later.

## Result

The [published report](../../../../infra/phase1/runs/tai80b-rows/rows.txt)
covers all 316 depth-two nodes and all 308 planned depth-three draws.
All 624 DNN starts were warm. All eight repeated decisions matched
on fate, branching line and child count.

| Parent | Row 11 CPU h | Row 75 CPU h | Row 11 minus row 75 | Sampling SE |
|---|---:|---:|---:|---:|
| `6:36` | 2,015.88 | 1,600.13 | +415.75 (+26.0%) | 296.41 h |
| `6:20` | 1,333.20 | 823.47 | +509.73 (+61.9%) | 227.09 h |

These are measured depth-two CPU hours plus estimated depth-three CPU
hours. The first difference is only 1.4 sampling standard errors. Using
the first hash-ranked draw alone at each survivor gives +534 and +578 h
respectively. Using the second gives +297 and +442 h, reusing the only
draw at singletons. This sensitivity check shares data with the main
estimate. Both comparisons exclude selection and screening at depth
one and all work below depth three. The parents were selected deliberately.

### What made the difference?

At `6:20`, row 11 generated 1,982 children against 2,594 for row 75.
Yet **16** of its depth-two survivors were still at least four million
below the cutoff, against **eight** for row 75. Those survivors alone
produced 1,242 versus 623 children. The estimated mean cost across all
children was 37.4 versus 16.5 CPU minutes. The four-million split is a
descriptive choice made after the run.

Across the two parents, row 11 saved 14.73 measured CPU hours at depth
two. Here is where the time went one level later, expanding each
sample by the number of siblings it represents.

| Depth three | Row 11 | Row 75 |
|---|---:|---:|
| Children generated (exact) | 5,075 | 5,762 |
| Estimated share closed by first DNN | 60.42% | 76.28% |
| First DNN, estimated CPU h | 668.68 | 674.02 |
| Cut phase, estimated CPU h | 2,449.31 | 1,505.91 |
| Estimated cut iterations | 1,308,496 | 791,374 |
| Cut CPU seconds per iteration | 6.74 | 6.85 |

The cut phase accounts for essentially the entire difference. The
iteration count rose 65% while cost per iteration was similar.

### What could we have known at the parent?

* Within a line, lower child QPB identified the sibling that generated
  children in 5,816 of 6,116 mixed pairs (95.1%). Higher diagonal mass
  scored 90.1% and higher final xbar 88.3%. Pairs overlap. Comparing
  *lines* is harder. Even at `6:36`, where row 11 improved both mean
  QPB and the weakest ten predictions, it left more expensive work.
* A retrospective [six-child replay](warm/README.md) ranks by child QPB,
  takes the lowest two and matches one rank in each remaining quarter
  across rows. Weight each positive first-DNN shortfall by bin size,
  counting each of the lowest two once. Of 137,180 possible draws per
  parent, the smaller estimated sum favored row 75 only 52.3% of the
  time at `6:36` and 35.5% at `6:20`. Even summing all 79 first-DNN
  shortfalls at `6:20` favors row 11 (300.24M vs 333.98M). These are
  ordinary first solves with variable stopping times. Fixed-length
  warm probes could behave differently.
* No depth-three fix set was sampled in both orders. The records cannot
  isolate the effect of warm-start history on the same subproblem.

Reproduce the checks and phase breakdown from the repository root with
`python3 -IB experiments/triangle_slack/tai80b/choices/row_cost.py`.
The original design and launch instructions follow.

## Why these two parents?

The [QPB replay](study.txt) suggested row 11 under both. The gains in
millions are differences in predicted child bounds. The ten weakest
bounds are selected separately within each line.

| Parent | Recorded row | Mean improvement | Mean improvement among weakest ten |
|---|---|---:|---:|
| 6:36 | 75 | +2.480 | +1.335 |
| 6:20 | 75 | +2.035 | −0.106 |

The question is whether row 11 saves work at both parents, or mainly
at the first where it also improves the tail.

## What gets reused

The source is the stopped fleet's `tai80b-frontier`, which must remain
idle during initialization. The [previous draw](../../../../infra/phase1/runs/tai80b-depth2/sample.json)
recorded all 79 original children pending at each parent. The survey
run `tai80b-depth2` finished and released its copies of the warm states.

The [row sampler](../../../../coord/row_sample.py) checks the original
ledger and prefix, data, settings, incumbent, and source sibling sets.
Missing siblings or warm objects abort initialization. No root or
first-level solve runs. Both alternatives use the same saved parent
assignment, FW point, DNN state, cut pool and inherited bound. The
sample records the parent reference, warm-line digest and maximum
original child prediction. Both sets of children start with the parent
bound in place of any assignment-specific prediction. The earlier
[row replay](study.txt) can be checked against this bound.

We construct all 79 assignments on each row. The depth-one choice
and child screens are bypassed. Row 75 kept all children in the
original run. If row 11 would have screened some, the experiment
charges it their full cost. A production policy would also need to
pay for finding and evaluating each extra candidate. Below that point
the [unchanged recipe](../../../../infra/phase1/recipes/tai80b_frontier.par)
handles each node normally, including branching and screening.
The experiment fixes the incumbent at 818,415,044 with no guide.
The comparison requires the same cutoff throughout.

## Measurement

* Interleave the four groups in one run. Process all 316 depth-two
  nodes once. Repeat the eight previously measured row-75 assignments
  as controls. Report any changes in their fate, line or child count.
* Record the complete list of surviving depth-three assignments before
  drawing. From each such list take the two lowest SHA-256 values of
  `20261220:<ordered path>`, or every assignment if fewer than two.
  This samples uniformly without replacement, independently by
  parent and arm under the usual random-hash model. Store the frame
  on the measured unit and export it in the manifest. The full path
  distinguishes equal assignments reached in different orders.
* Each child starts from its own depth-two parent's saved warm state.
  Stop after its normal decision. Record its CPU and generated depth-four
  count. No depth-four work is requested.
* At each depth-two node with N children and k draws, estimate the
  next level's CPU by N times the sample mean. Add zero for a closure.
  Sum the per-node variance estimates N(N−k)s²/k, using zero for a
  census. Add exact depth-two CPU and report depth-four counts with
  the same expansion. The standard errors describe draw variation
  alone. Two draws can miss rare expensive continuations.
* As a secondary check of [experiment C](inheritance/README.md),
  record the saved primal matrix's diagonal and first-row entry for
  each assignment before starting workers. Test whether higher values
  or lower QPB lookahead better identify the branching sibling in each
  mixed pair. The scores have no effect on the draw. Pairs overlap.

## Launch

From the repository root on `research/triangle-slack`, use the
[single spec](../../../../infra/phase1/specs/tai80b-rows.spec) below.
It requests eight r7a.12xlarge Spot workers (384 vCPUs, 192 solver
slots) and two additional slots on the on-demand coordinator. The
14-hour limit includes setup. The maximum is 948 decisions before any
repeated attempts. A time limit can leave a partial run.

```bash
git pull --ff-only origin research/triangle-slack &&
aws sso login &&
infra/phase1/start.sh --spec infra/phase1/specs/tai80b-rows.spec
```

## Collect and publish

```bash
git pull --ff-only origin research/triangle-slack &&
aws sso login &&
python3 -I experiments/triangle_slack/tai80b/choices/rows.py --collect --push
```

Omit `--push` to inspect progress. Use `--collected --push` to retry
publication after a successful collect. The [checker](rows.py)
withholds estimates and publication until coverage is complete. Use
this checker for the survey because the two partitions deliberately
overlap. To reproduce from published records, run

```bash
python3 -I experiments/triangle_slack/tai80b/choices/rows.py infra/phase1/runs/tai80b-rows
```

## Local checks

```bash
python3 -IB tests/row_sample_test.py
python3 -IB experiments/triangle_slack/tai80b/choices/test_rows.py
```

The first test requires a DNN-enabled solver. It exercises a small
local ledger, compares source snapshots, checks the saved signals and
repeats both the initialization and the descendant draws. The second
tests the analysis against synthetic traces, including two histories
leading to the same fixed assignments.
