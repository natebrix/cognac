# Four complete tai60b solves

**Adaptive admission removed 668 unsuccessful searches while preserving
every live proof. Two cut sweeps used the least total CPU by 0.50 hours.**
One solve per setting leaves too much timing uncertainty to choose a new
default. The most useful lead for branching is a parent where 20 children
became two.

| Run | Solver CPU h | Change | Nodes | Coordinator wall after root | Adjusted CPU change |
|---|---:|---:|---:|---:|---:|
| [Fixed 2M](../../../../infra/phase1/runs/tai60b-next-base/) | 58.75 | — | 739 | 3h 38m 36s | — |
| [Adaptive](../../../../infra/phase1/runs/tai60b-next-adaptive/) | 60.82 | +3.53% | 739 | 4h 00m 04s | −0.93% |
| [Compact](../../../../infra/phase1/runs/tai60b-next-compact/) | 59.21 | +0.78% | 739 | 3h 44m 44s | −1.29% |
| [Two sweeps](../../../../infra/phase1/runs/tai60b-next-sweeps/) | 58.25 | −0.85% | 704 | 3h 32m 53s | +0.83% |

The [four recipes](../../../../infra/phase1/specs/tai60b-next.spec)
use build `6baf0360` and start at 608,215,055. All four finish with
empty queues, complete trees, 170 branching nodes, and the same
permutation, independently scored at **608,215,054**. All find it by
live RC at depth 20, CP iteration 500. The [audit](tai60b.txt) also
reports elapsed time from initialization through finish.

Total solver CPU includes the root and all probe costs. The last column
is a sensitivity check using [time per first DNN iteration](../../../sko42_ab/arms_by_depth.py)
at depths 3–6, weighted by control iterations. Dividing total CPU by
the resulting factors (1.0450, 1.0209, 0.9833) reverses all three signs.
That assumes uniform scaling across phases and hosts, including the
coordinator. The machine mix varied, and the four runs recorded 1, 3,
2 and 1 Spot interruption notices respectively. The timings give no
clear ranking for a repeat run.

## Where the adaptive saving went

| Run | Walks | Misses | Cutoff + exact | Visits, millions | Live CPU s including skips |
|---|---:|---:|---:|---:|---:|
| Fixed 2M | 1,258 | 1,123 | 134 + 1 | 2,315.62 | 6,165 |
| Adaptive | 590 | 455 | 134 + 1 | 979.62 | 2,483 |
| Compact | 1,258 | 1,123 | 134 + 1 | 2,315.62 | 5,972 |
| Two sweeps | 1,254 | 1,122 | 131 + 1 | 2,307.06 | 6,199 |

Join checks by ordered fixing path and CP step. The first three runs
match on all 739 paths, branch decisions and all 135 successful checks.
Adaptive skipped 192 before GL, 339 on GL shortfall and 137 without a
new GL high. Every skipped check missed in the control. Visits fell
57.7% and live CPU fell 59.7%, counting 182 seconds of setup on skips.
At step 250 alone, the control spent 2,078 seconds on 323 misses.
Adaptive spent 118 seconds at that step without starting a walk.
The [earlier sko42 trace](../coverage/observed/) had 195 hits at 250,
a reason to keep testing progress at that step.

The 1.02 hours saved on live probes amount to 1.74% of control CPU.
Everything else took 3.10 hours more. Depth five alone cost 7,618
additional seconds, exceeding the 7,461 second whole-run penalty.
Both runs have 105 nodes and 10,601 first DNN iterations at that depth.
Even those first iterations took 9,648 seconds versus 8,541 in the
control. This is a substantial timing difference on work preceding the
live tests.

**Transfer check.** Replay the [production policy](policy.cpp) on the
two-sweep trace. It would admit 585 of 1,254 walks and retain all 132
hits, including eight on paths absent from the control. The 669 skips
represent 4,064 seconds gross, before charging any remaining setup.
This is a fixed-trace estimate on the same instance. A combined solve
would have its own timing and possibly a different incumbent history.

**Compact storage.** All 1,180 checks with matching entry cutoffs agree
on bounds, GL loss, visits, leaves and outcomes. The 614 extra visits
are confined to 11 checks among the 78 with different cutoffs. Compact
and adaptive have identical node records apart from CPU. The evidence
for compact storage remains strongest on [setup memory](README.md#local-evidence).
These full solves do not measure peak memory.

## Where the second sweep helped

Cut-phase CPU rose from 169,639 to 170,529 seconds despite ten fewer
cut nodes. First DNN CPU fell from 40,801 to 38,178 seconds. Of 684
common paths, 117 have live hits in both runs. Three moved earlier,
eight later and 106 stayed at the same step. Seven gained a hit and
three lost one. The 684 common paths cost 0.87 hours more in aggregate.

Only two of 166 parents branching in both trees changed lines. Each
switched to column 53. Their subtrees are disjoint and include the
parent in the totals below. Indices are zero-based.

| Parent (ordered fixes) | Line | Children | Subtree nodes | Subtree CPU h |
|---|---|---:|---:|---:|
| `44:58,43:45,1:33,6:59,21:31` | r12 → c53 | 2 → 1 | 4 → 2 | 0.636 → 0.441 |
| `44:45,43:58,1:33,6:59,22:31,12:0` | c26 → c53 | 20 → 2 | 22 → 7 | 1.702 → 1.145 |

These two subtrees saved 0.751 hours together, more than the 0.498
hours saved overall. At the second parent the reported CP bound
improved by only 2,849 at the same cutoff. That parent also appeared
in the [earlier retry study](../../selective/threshold/p36.md) at
20/54, just above 36%. The archive gives final child counts. The
retry test uses the first-pass count of interrupted searches.

**Next test.** Hold the parent state, certificate, cutoff and screening
budget fixed. Price both c26 and c53 under each sweep setting at this
parent, then test a candidate selection rule on other broad lines.
Include the cost of finding the alternate line and solving surviving
children. This separates the choice of line from changes in warm starts
and certificates. Keep the current sweep count and retry threshold
while testing it.

## Reproduce

From the repository root with a C++17 compiler, run

```bash
d=experiments/triangle_slack/probe_budget/next
python3 -IB "$d/tai60b.py" | diff -u "$d/tai60b.txt" -
```

The [script](tai60b.py) checks the archived trees, permutations, live
summaries and admission decisions. It uses the committed progress CSVs.
The raw DNN exports used at collection stay with the collector.
The separate [recipe check](check.py) needs a built `latest/bnbdrv`.
