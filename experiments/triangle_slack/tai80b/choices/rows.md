# tai80b row 11 versus row 75

We compare **total node CPU** through depth three, separately
under `6:36` and `6:20`. Report row 11 minus row 75 with sampling error.
A negative value favors row 11. Compare the direction at both parents
before generalizing. This is a targeted experiment with overlapping
partitions. It cannot prove the optimum or predict whole-tree CPU.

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
