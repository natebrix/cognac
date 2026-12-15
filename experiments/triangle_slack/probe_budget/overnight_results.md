# Earlier proofs at two million visits

**Keep the larger live budget on tai60b. For sko42 use two-sided child
screening with live probes off for now.** Starting every eligible probe
made sko42 slower. A small relative gap at the current CP check was a
useful indicator on both instances. The next test should let promising
nodes spend the full allowance and measure the cost of turning probes on.

| Solve | CPU hours incl. root | Nodes | Coordinator wall after root | Change vs previous in family |
|---|---:|---:|---:|---:|
| [tai60b p36](../selective/threshold/p36.md) | 60.10 | 739 | 3h 22m | — |
| [tai60b 2M](../../../infra/phase1/runs/tai60b-probe2m/) | 56.37 | 739 | 3h 35m | −6.20% |
| [sko42 auto](../../../infra/phase1/runs/sko42-rc-probe-auto/) | 216.90 | 41,369 | 5h 16m | — |
| [sko42 both](../../../infra/phase1/runs/sko42-rc-probe-both/) | 205.92 | 38,276 | 4h 33m | −5.06% |
| [sko42 live, original measurements](coverage/) | 209.53 | 38,231 | 4h 45m | +1.75% |

All times are raw. Verification recomputed the objective of each recorded
permutation on the actual input, including the transposed grid. The live
grid trace is short by one record. Its [coverage audit](coverage/) is
separate from the timed solve and from the normal Phase 1 collection.
Do not count the supplemental work as an AWS measurement.

## tai60b

The 36% retry setting, zero absolute ceiling, initial incumbent and
branch rules stayed fixed. All 739 paths retained the same outcomes,
including 170 branching choices and child counts. The new run proved
608,215,054. The verified incumbent came at step 500 in 620,661 visits
on the same path that had needed step 750.

| Old proof | Moved to 100 | Moved to 500 | Moved to 750 | Stayed at old step |
|---|---:|---:|---:|---:|
| 100 | — | — | — | 8 |
| 500 | 13 | — | — | 29 |
| 750 | 5 | 30 | — | 13 |
| No live proof | 5 | 3 | 29 | 222 |

All 85 new or earlier successes used over 200,000 visits, including
23 over one million. The 48 earlier proofs saved 2.933 CPU hours
on their paths. The 37 new ones saved 1.562. All other paths together
cost 0.766 more hours. These differences **include** the extra 1.234
hours spent on probes across the tree. There is no second charge.
Of the 85, 76 matched the printed cutoff, frozen bound, CP best, GL
and rounding diagnostics through the successful check. Those 76
account for 4.405 hours saved.

The running relative CP gap at 500 ranked a successful extension ahead
of an unsuccessful extension in 83 of 84 sibling pairs across 22 parents.
Here both siblings actually searched past 200k at 500. The earlier
[control study](../selective/threshold/p36.md) could only use the outcome
at 750 as a proxy. Sibling pairs share nodes and are correlated.
The conservative carry rule would have admitted just 52 of 135
observed proof lengths at their actual steps. A fixed 200k admits 50.

Wall time from initialization through finish rose from 4h50m16s to
5h02m39s. The longest post-root chain grew by 196 CPU seconds and
Spot notices rose from one to four. Normalization by mean DNN iteration
time at depths 3–6 leaves a 5.34% CPU reduction. See [paired paths](tai2m.txt).

## sko42

Both screening arms used automatic precision and 20,000 first-pass visits.
Two-sided screening removed 3,525 paths and added 434, all DNN or
discarded leaves. They account for 3.52 hours net. The rest of the
10.98-hour reduction was on shared nodes. Normalizing by DNN iteration
time at depths 3–6 leaves a 1.78% advantage. Keep the raw and adjusted
numbers together because host speed and the mix of nodes both vary.
See [screening comparison](grid_screen.txt).

Adding live checks to two-sided screening produced 844 proofs, including
the 15,812 incumbent at depth eight. All 2,858 probed nodes can be
matched with the control. The 844 successful paths saved 2.27 hours,
but the 2,014 that missed every check cost an extra 6.04 hours. On
1,375 paths that still branched in both arms the probes alone cost
4.09 hours. Of the 844 successes, 838 were already cut-phase leaves.
The exact hit avoided a 31-node tail worth only 0.103 hours. The live
attempts at step 250 proved 195 nodes on the grid versus zero on
tai60b. See [original trace diagnostics](grid_live.txt).

## A common rule to test

Use the shortfall to the **entry cutoff** at each scheduled CP check.
Here both cutoffs are positive. Divide by the cutoff to get a fraction.
A test at entry to the entire cut phase would have missed many successes.
For example, a 0.1% test on the frozen bound would suppress 63 tai60b
and 605 sko42 proofs at their observed steps.

1. Before forming the fresh certificate, try starting only when the
   running CP best is within **0.125%** of the cutoff. This would have
   skipped 192 tai60b checks (0.368 h) and 2,497 grid checks (3.475 h).
   All were misses. Using 0.1% here misses one early tai60b success.
2. After certificate formation, try the full 2M walk only when the fresh
   GL shortfall is at most **0.1%** and the GL bound sets a new high
   among checks actually started on this node. The first counts as a high.
   This removes another 476 and 346 walks respectively, all misses.
   Their measured 0.704 and 0.455 hours **include setup**. Only part
   of that time could be saved after certificate formation.

Both observed incumbent improvements and all 977 cutoff hits pass this
retrospective test. We chose these round thresholds after seeing the
two runs. The [sensitivity table](filter.txt) is a check on the original
trajectories. It cannot predict a new solve time. The 3.475 hours of
grid misses skipped before setup alone would fall slightly short of
the measured 3.609-hour deficit. Test against probes off on another
grid sample before drawing conclusions about sko49. Neither family
has a new production default.

## Reproduce from the repository root

```sh
d=experiments/triangle_slack/probe_budget
python3 -IB "$d/tai2m.py" | diff -u "$d/tai2m.txt" -
python3 -IB "$d/grid_screen.py" | diff -u "$d/grid_screen.txt" -
python3 -IB "$d/filter.py" | diff -u "$d/filter.txt" -
python3 -IB "$d/grid_screen.py" "$d/coverage/observed"  # expected status 1, original trace
python3 -IB "$d/coverage/verify.py"                     # independent coverage check
```
