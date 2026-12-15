# How wide a line should we retry?

**The [full tai60b comparison](p36.md) supports keeping 36% for tai60b.**
The trial reduced solver CPU from 63.53 to 60.10 hours. The original
rationale and working settings follow.

Keep the 20,000 first visits and the additional 500,000 visits per
interrupted search. Remove the separate count limit for this test.

```ini
cut.rc_child_nodes = 20000
cut.rc_child_retry = 500000
cut.rc_child_retry_pct = 36
cut.rc_child_retry_cap = 0
```

The general defaults preserve the original behavior. Retries are off
unless requested. When enabled, the default limits are 25% and ten
children. Both must allow the **whole** group. A zero count limit
removes that limit. A zero percentage disables retries. These are
[policy settings](../../../../RUNNING.md) usable globally or per DNN
block. Changing the decision to spend CPU never changes the proof
required to exclude a child.

## A CPU criterion

On one branching line let $R$ be the total CPU time spent retrying
all the interrupted searches, including every failure. Let $S$ be
the solver CPU for the subtrees the retries actually remove. Retry
when the expected value of $S-R$ is positive. For example, if the
retries cost 21 seconds and remove four children, those four must
average more than 5.25 seconds to pay for the decision. Pricing them
at the average cost of **all** children can be badly misleading.
The expensive children are often the ones left open.

At decision time the fraction interrupted is observable and the
counterfactual subtree cost is unknown. We use a simple calibration
rule for a single percentage. Require a gain on each paired test,
check that it survives doubling the cost of every retry, then choose
the smallest integer setting admitting the widest profitable line
tested at a normal branch. A wider losing observation limits how far
we can plausibly extrapolate. This is a conservative way to choose
a setting for a prospective test. It cannot locate a unique optimum
from a few deliberately selected lines.

For $k$ interrupted searches on a line with $m$ free assignments, the
first eligible integer percentage is `ceil(100*k/m)`. The solver checks
`100*k <= pct*m` exactly. At 57 free, 35% allows 19 and **36% allows
20**. The next change here is at 37%, which admits 21. Both caps apply to the first pass, before any retry.

## Measured decisions

| Instance and line | Interrupted | First eligible | Excluded on retry | Retry CPU s | Avoided CPU s |
|---|---:|---:|---:|---:|---:|
| tai60b A29 | 13/57 | 23% | 8 | 19.68 | 1,347.24 |
| tai60b B29 | 14/57 | 25% | 9 | 21.13 | 1,486.64 |
| tai60b B24 | 15/57 | 27% | 9 | 23.24 | 926.89 |
| tai40b root | 13/40 | 33% | 8 | 8.75 | 123.57 |
| tai60b A24 | 20/57 | 36% | 11 | 31.19 | 895.20 |
| tai35b root | 24/35 | 69% | 4 | 21.00 | 6.57 |

The [earlier study](../quarter/) removed the absolute cap on A29 and
B29. The new comparison holds the cap at zero and changes 25% to
40% on B24 and A24. At those two parents, 36% and 40% trigger
identical work. The two orderings of the first fixes are related,
so four observations do not constitute four independent samples.
All four use the staged parent search with five million visits,
frozen and live probes, an initial incumbent of 608,215,055 and no
child witness adoption.

## Paired total CPU on tai60b

| Case | At 25% | At 40% | CPU saved | Reduction |
|---|---:|---:|---:|---:|
| A24 | 6,353.19 s | 5,495.97 s | 857.22 s | 13.49% |
| B24 | 5,745.74 s | 4,839.70 s | 906.04 s | 15.77% |
| **Both** | **12,098.93 s** | **10,335.67 s** | **1,763.26 s** | **14.57%** |

Both policies ran each parent from the same warm checkpoint. They
chose row 22 and matched on the parent bound, first-pass counts
and retained child inputs. We solved each of the 35 distinct children
once and charged the same CPU to both policies for each retained leaf.
Every child terminated before any further branching decision. These
totals include the parent and all descendants. They exclude the
common work of building the starting checkpoints.

The 20 omitted children cost 1,822.09 seconds. Total parent CPU
increased by 58.83 seconds, including 54.43 seconds in retry searches.
The 57% reduction in children saved 14.57% of total CPU because all
ten leaves requiring cuts survived. On both lines those leaves were
assignments of row 22 to columns 9, 12, 30, 31 and 48.

Even doubling the retry cost and keeping adverse parent timing
variation leaves a gain of 826.03 seconds on A24 and 880.40 seconds
on B24. The [sensitivity check](audit.txt) also removes the single
largest avoided child from each line. Each still saves over 680 seconds.
Only 25% and 40% were run on these parents. The intermediate settings
in the check replay the decisions on the observed counts.

The [earlier cloud tree](../full_solve.md) provides a separate check.
All 20 omitted A24 and B24 children closed in their first DNN phase
there. Together they cost 1,629.25 CPU seconds on those hosts. We
keep the cloud and local CPU measurements separate.

## Independent root checks

On tai35b and tai40b we ran the actual root under the December 13
staged policy at 25% and 100%, with no count limit. This policy has
no during-CP probes. The first passes, branching choices and retained
child states matched. We solved each omitted child from its control
checkpoint. All 12 closed in their first DNN phase.

At 13/40 on tai40b, retrying saved **114.82 CPU seconds** after
charging every retry. Even at twice the retry cost it saves 106.08
seconds. At 24/35 on tai35b, retrying **lost 14.42 seconds**. The
four saved children averaged only 1.64 seconds. These figures isolate
the marginal work at the root. Shared subtrees were outside this
comparison. See the [individual prices](roots.txt) and [traces](roots.zip).
The result on tai35b gives a reason to impose a limit. It leaves
the interval between 36% and 69% largely untested.

## What the fraction misses

On one [tai50b certificate](tai50b/), all eight alternative lines
with one interruption gained nothing on retry. All twelve with more
than a quarter interrupted gained exclusions. The actual historical
line was in the first group. Alternative rows and columns overlap
and only one can be chosen. We have no measured descendant savings
for the alternatives.

On [two early tai60b certificates](stress.csv) with 57 free assignments,
retrying all 49 interrupted searches on A33 cost 156.35 seconds and
excluded five. Retrying all 57 on B39 cost 204.57 seconds and excluded
none. These are deliberately weak snapshots after ten CP iterations.
The [original line checks](../validation/stress.md) match on every
first-pass outcome and visit count. This stress test measures the cost
of removing the guard early in CP. It does not establish the return at
the end of CP.

## Prospective check

The [36% recipe](../../../../infra/phase1/recipes/tai60b_p36.par) and
[run spec](../../../../infra/phase1/specs/tai60b-p36.spec) preserve
the previous 260-slot setup. Comparing with `tai60b-retry` tests
**both** removing the ten-child ceiling and moving from 25% to 36%.
A full comparison isolating the percentage would also need a 25%
run without the ceiling. Use total CPU including the root as the
primary measure and wall time as the secondary measure. Keep an
existing run on its original build because the new policy key changes
the checkpoint settings hash even at the default.

In the previous tree, moving from uncapped 25% to 36% would cover
ten more lines using surviving-child counts as a proxy. They made
163 children, including 141 direct leaves costing 6.48 CPU hours.
The counts can include children with no available screen or a retained
exact solution. None of those hours is a predicted saving. The next
two candidate lines, 20/54 and 22/53, require 38% and 42%. They are
useful follow-ups before considering a wider setting.

[Reproduction](reproduce.md) · [Accounting checks](audit.txt) ·
[Child CPU](leaves.csv) · [Summary](summary.txt) ·
[Traces](traces.zip) · [Input hashes](inputs.sha256)
