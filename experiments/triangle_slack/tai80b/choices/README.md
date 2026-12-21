# Which branching decisions save work below the next level?

The [NBEST experiment](panel.md) estimated **2.80% more CPU** with paid
DNN selection and **5.47% less** with wider QPB alone. Both differences
are smaller than one sampling standard error. On the two disagreements
the methods chose rows 9 and 11 in opposite orders. All 44 sampled
continuations came from assignments reachable in both orders.

**Keep the current tai80b shortlist in production.** Changing the QPB scoring rule
on the same lists moved only one of 13 choices. Offering a wider panel
favored row 11. The [downstream comparison](rows.md) found that row 11
generated fewer children at both parents but left much more cutting-plane
work at depth three.

[When to pay for a second look](shortlist.md) compares how often
different shortlists retain the cheapest measured line, estimates
probe cost by parent gap and replays early stopping on tai80b.

All indices are zero-based. `r11` means row 11. Rule 11 is a scoring
algorithm that can choose any candidate row or column.

## A. Score the same alternatives two ways

[Replay](replay.py) uses the production QPB and lookahead routines in a
temporary build at `69f029be`. At the root we use the [previous twelve
lines](../replay_lookahead.txt). Force row 6, carry the FW state down,
and use the recorded parent bounds to initialize the weighted line sums.
The recipe allows 150 FW steps at the root, 100 at the next level and
25 per lookahead. The replay does no new DNN solves.

The [depth-2 archive](../../../../infra/phase1/runs/tai80b-depth2)
gives us the selected lines and their sampled children. It does not
give us every losing candidate or its descendants. We took the first
four parents by SHA-256 of `tai80b-lines:6:j` in each parent gap band
(below 5M, 5M to below 10M, at least 10M). This draw uses no child
outcome. The alternative lists are retrospective. We offered the three
rows seen in the archive (9, 11, 75) and the first three free columns
from the root marginal ranking (49, 79, 59 on this draw). The normal
recipe takes one per side when DNN marginals are available. These six
lines need not be the top three per side at a given child.

* Rule 9 maximizes the lookahead line sum, including the best prospective
  next line. Rule 11 minimizes the sum of exponentials of child QPB
  shortfall divided by parent QPB shortfall, with multiplier L. All
  candidate shortfalls here are positive. A common exponential rescaling
  leaves the ranking unchanged.
* [Results](study.txt) give row 6 at the root for both scores. At the
  twelve first-level parents, Rule 9 takes row 11 twelve times. Rule 11
  at L=32 takes it eleven times, switching to row 9 at `6:20`. At L=16
  and L=64 the rules differ zero and three times respectively.
* The actual run chose row 11 once on these twelve parents. The gap
  between that count and twelve tells us which rivals to measure. It
  provides no evidence that a wider list would save CPU by itself.
* [Thirty small whole solves](small/README.md) give mixed results.
  At width one on tai20b, Rule 11 saved 9% CPU with a starting incumbent
  one above optimum. With the optimum supplied, the two rules chose
  exactly the same lines. Switching just the first disagreement with the
  looser incumbent saved six nodes and no measurable CPU.

### What can QPB predict?

The [6,726 cell records and 84 line sums](scores.gz) include the sampled
cells on the original lines. The [audit](study.py) reproduces all twelve
old root scores and the parent QPB bounds for six previous Mac probes.
It also reproduces the depth-2 estimates of 6,276.8 CPU hours and 142,912
generated children, counting known nodes once and weighting fresh draws
by inverse inclusion probability.

At the root, the negative of each child's Rule 9 contribution correlates
with its observed exit gap (Spearman 0.883, ten closures assigned zero).
Consider only the 55 parents that each produced **all 79 children**.
The 18 hardest by this score account for an estimated 2,292 CPU hours
at depth two and 59,334 generated depth-three nodes. The easiest 18
account for 1,504 hours and 27,596 nodes. This is a comparison within
one selected line, with sampling uncertainty in both groups.

For the 270 fresh depth-two draws, predict the positive shortfall of
the first DNN bound from the cutoff, in millions. Refit least squares
with an intercept, withholding all siblings of each test parent together.
Each draw gets one vote in this prediction exercise. The gain is the
child's lookahead QPB bound less the parent QPB bound, available before
descent. The next term is the best prospective line sum in U1 divided
by 80, the solver's original dimension here.

| Predictor | Mean absolute error, M | Rank correlation with node CPU | Correct sibling comparisons |
|---|---:|---:|---:|
| Parent exit gap | 2.406 | 0.544 | 70/140 |
| Add QPB gain | 1.686 | 0.861 | 131/140 |
| Also add next line | 1.697 | 0.860 | 132/140 |
| First DNN shortfall itself | — | 0.911 | 138/140 |

Each comparison asks which of two siblings generated children when
only one did. Ties count half. Pairs overlap. When both reached CP,
the gain model got 66/75 and first DNN got 73/75. Withholding each
entire chosen row in turn also reduced prediction error with QPB gain.

**Transferring across lines is the unresolved step.** As a separate
check, fit exit gap against child QPB on the 74 row-6 children outside
the earlier [six-pair Mac comparison](../c7.md). The predicted weighted
gaps favored row 6 over column 7 (8.45M vs 11.70M). The observed gaps
went the other way (10.79M vs 9.31M). The reversal persists with equal
weights, though one pair has large influence. Six pairs cannot settle
the CPU ranking.

## B. Sample warm children before committing to a line

Probe the two hardest QPB predictions and one child from each quarter
of the rest. Match ranks across finalists and weight each sampled
shortfall by the number of children it represents.

* [Archived alternatives](sampled/README.md) cover six parents with
  eight complete rival subtrees apiece. On the three tho30 parents with
  warm traces, 30 steps on six children per finalist selected 1,239.5 s
  of descendant CPU and cost 53.6 s of probes. Rule 11 on all eight
  selected 1,234.1 s without DNN probes. The narrow Rule 9 baseline
  selected 1,337.8 s. These estimates combine different runs and omit
  QPB selection time. The tho40 traces are cold.
* [Four full rival solves and warm probes on tai20b](warm/README.md)
  let us evaluate all 400 matched draws. At 30 steps the sampler
  selected the cheapest line 64% of the time. At 50 steps it reached
  80%. Charging probe CPU raised the estimated totals to 8.31 and
  8.84 s against 6.34 s for the default line. Even perfect selection
  could only have saved 0.89 s before probe cost. The trees are small
  and probes were not reused.

## C. Reverse two fixes

[Full runs and path controls](order/README.md) force rows 6 and 9 in
both orders, then return to Rule 9. Both orders partition tai20b into
the same 380 possible pairs. Both kept all 20 children at the root.
Taking row 9 first reduced the number of pairs actually reached from
57 to 19 and mean process CPU from 16.67 to 13.36 s. Only three pairs
were reached both ways. Count eliminated pairs at zero downstream cost
and charge all prefix work.

Even a common pair can behave differently. At `6:13,9:8`, one path
generated 18 children while the reverse path closed. Removing inherited
cuts alone preserved this result. With cuts and the dual retained,
removing the primal start or replacing conditioning by restriction left
both paths open. With no DNN inheritance, the two printed cut bounds
were identical. This is a finite-iteration effect on one pair. The
small controls gave no consistent improvement, and neither these rows
nor the measured saving can be transferred to tai80b by label.

## [Paired row comparison](rows.md)

At `6:36` and `6:20`, the estimated CPU through depth three was 26%
and 62% higher respectively for row 11 than for the original row 75.
The [results and limits](rows.md) include an analysis of sibling rankings,
a retrospective test of B and a breakdown of the depth-three work.
The experiment covers two selected parents with a common starting
state for the two alternatives at each parent.

## Check the stored results

From this directory, with Python 3.10+, NumPy and SciPy installed, run

```bash
python3 -IB study.py | diff -u study.txt -
python3 -IB small/whole.py
python3 -IB sampled/replay.py | diff -u sampled/replay.txt -
python3 -IB warm/live.py
python3 -IB order/order.py
python3 -IB row_cost.py
python3 -IB shortlist.py
```

To regenerate `scores.gz`, run `python3 -IB replay.py` with the usual
Cognac build tools. This replaces that file and takes several minutes.
The linked studies describe their own temporary builds and controls.
No solver or production parameter file changes are required.
