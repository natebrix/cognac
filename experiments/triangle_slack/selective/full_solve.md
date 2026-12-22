# Selective child retries saved 8.20 CPU hours on tai60b

Both runs proved **608,215,054** from a cutoff of 608,215,055 with no guide.
The new tree is a strict subset of the old one. The 858 shared nodes have
identical outcomes, branching strategies and line choices. Most of the
gain came from avoiding expensive leaves.

| Measure | [Live](../../../infra/phase1/runs/tai60b-live/) | [Retry](../../../infra/phase1/runs/tai60b-retry/) | Change |
|---|---:|---:|---:|
| Total solver CPU, including the root | 71.73 h | 63.53 h | −11.43% |
| DNN CPU | 14.41 h | 13.12 h | −1.30 h |
| Cut phase CPU | 57.12 h | 50.18 h | −6.94 h |
| Nodes | 1,035 | 858 | −17.10% |
| Branching nodes | 173 | 170 | −3 |
| Coordinator wall, after the root | 3h 24m 56s | 3h 30m 41s | +5m 45s |
| Initialization through finish, including the root | 4h 53m 14s | 4h 59m 14s | +6m |

Both runs used 260 slots, the same worker types and work unit settings.
The [retry recipe](../../../infra/phase1/recipes/tai60b_retry.par)
adds only `cut.rc_child_retry = 500000` to the
[live recipe](../../../infra/phase1/recipes/tai60b_live.par). Both use
20,000 visits per first screen and the original staged parent search.
These were separate launches on builds `fc0c8de2` and `e1bd9398`.
The latter also contains the size and precision options, at defaults
for this comparison.

## What disappeared

Match nodes on their ordered fixed assignments. Charge each missing
node to the parent of the **first** missing edge on its path. Thus
a child and its descendants go in the same row, each counted once.

| Free assignments at that parent | Parents with fewer children | Direct children gone | Further descendants gone | Baseline CPU absent |
|---|---:|---:|---:|---:|
| 58–60 | 1 | 3 | 0 | 0.045 h |
| 57 | 4 | 14 | 0 | 1.071 h |
| **51–56** | **27** | **54** | **8** | **5.777 h** |
| 41–50 | 30 | 70 | 24 | 2.200 h |
| 40 | 2 | 4 | 0 | 0.012 h |
| Total | 64 | 145 | 32 | 9.105 h |

The first 145 omissions include 74 DNN leaves, 68 cut-phase leaves
and three branches. Those three branches would have made another 32
children. The 51–56 group accounts for 63% of the absent work.
For example, after either ordering of columns 45 and 58 on rows
44 and 43, followed by `1:33,6:35`, the solver branched on c31.
The two lines went from three and two children to one apiece. The
three removed leaves alone had taken 41 minutes of CPU.

**Accounting.** The missing nodes cost 9.105 h in the baseline. The
shared nodes cost 0.908 h more in the new run. The net saving is
8.197 h. DNN leaves alone account for 0.342 h of the common-node
increase, even though they never reach the child screen. The archive
does not include per-node retry visits or time. The increase on shared
nodes includes changes in host speed, load and cutoff timing.

**Cutoff check.** At 62 shared nodes the retry run already had the
better incumbent. Three of the 64 shortened parents fall into that
group. They account for 11 missing leaves worth 0.097 h. The other
61 shortened parents have the same recorded cutoffs and bounds in both
runs. They account for 9.007 h, including all 32 deeper descendants.
This is strong evidence that the smaller tree came from the new screens.

## Why wall time went up

Summing post-root CPU along dependent paths gives the same longest
chain in both runs, ending in `34:16,31:10`. Its cost stayed near
3 h 12 min (11,502 vs 11,511 seconds). Removing siblings does little
to shorten that chain. This calculation measures sequential solver work,
not a reconstruction of the worker schedule.

The host logs also show one Spot interruption notice and one released
unit in live, compared with six notices and 17 released units in retry.
In particular a worker received a notice at 17:54:30 UTC and released
`u50.7.24.12.5` at 17:56:01. Its second attempt returned at 18:09:51.
The last unit to finish was a descendant of this unit. A
[released attempt](../../../coord/worker.py) with no saved state leaves
no solver CPU in the merged result. The totals above measure recorded
solver work. They do not estimate AWS charges or the exact cost of interruptions.

## The next test

**Follow-up.** [A29 and B29 are complete](quarter/). With the ceiling
removed, the quarter-line rule eliminated 17 of 27 children.

| Children recorded in live | Parents present in both runs | Parents with fewer children | Direct children gone | Baseline CPU absent, including descendants |
|---|---:|---:|---:|---:|
| 1 | 64 | 0 | 0 | 0 |
| 2–5 | 68 | 51 | 94 | 7.241 h |
| 6–10 | 13 | 13 | 51 | 1.864 h |
| 11–20 | 15 | 0 | 0 | 0 |
| 21–60 | 10 | 0 | 0 | 0 |

**Try lifting the ceiling of ten while keeping the quarter-line test.**
Every one of the 13 lines with 6–10 survivors shrank. The proposed
change would bring four more lines into consideration by recorded
width. Their 50 immediate leaves used 3.809 h of retry-run CPU.
Recorded width is a proxy for the number of first-pass searches that
hit their cap. A verified child solution left for ordinary branching,
for example, contributes to width but is ineligible for retry.

Start with the two [57-free cases](../tai60b/from_root/depth3.csv)
`44:58,43:45,1:29` and `44:45,43:58,1:29`. Both branch on r22. Their
13 and 14 children are all leaves, worth 2.175 h together. With
57 free, the quarter-line limit is 14. Compare the existing gate and
the quarter-line limit on identical warm inputs, keep the visit
cap at 500,000, and measure all descendant CPU. Record the raw RC
trace so the cost of misses is visible. The 2.175 h is work to test
against. The recoverable fraction is unknown.

## Reproduction

Run from the repository root with Python 3.11 or later.

```sh
d=experiments/triangle_slack/selective
python3 -IB "$d/full_solve.py" | diff -u "$d/full_solve.txt" -
python3 -IB "$d/full_solve.py" --lines > /tmp/tai60b-lines.csv
```

The [audit](full_solve.py) checks both final queues, recomputes the
directed objective on each incumbent, checks the published permutation,
validates the trace structure and compares all common paths.
The [output](full_solve.txt) includes the full longest chain and a
breakdown by parent size and width. These checks validate recorded
results and tree accounting. They do not replay the numerical bounds.
