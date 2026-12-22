# Selective child retries on warm tai60b subtrees

**How wide a line should we retry?** The [percentage study](threshold/)
compares the CPU spent on retries with the CPU saved on omitted children.

**Where did 25% come from?** [The A29 and B29 comparison](quarter/)
traces the original choice and tests removing the ceiling of ten.
These two selected subtrees used 23.47% less paired solver CPU.

**Full solve follow-up.** [The complete tai60b comparison](full_solve.md)
measured an 11.43% saving in solver CPU. Both runs proved 608,215,054.

**December 14, 2026.** Keep the staged parent search. Try a second
search on a short list of children that ran out of visits. With the
[live recipe](../../../infra/phase1/recipes/tai60b_live.par), retrying
saved **47.55 CPU seconds (9.5%)** on a 40-free subtree. The saving
came from three children that would each have needed a fresh DNN solve.
This is one selected positive case. It gives no estimate of the percentage
saving on all of tai60b.

[Per-solve data](solves.csv) · [Summary](summary.txt) ·
[Parameters and traces](traces.zip) · [Reproduction](reproduce.md) ·
[Certificate replay](validation/) · [Historical counts](history.txt)

## Live policy across the six matched subtrees

| Policy | Total CPU s | Nodes | Retried | Excluded on retry |
|---|---:|---:|---:|---:|
| Staged parent, usual screens | 805.03 | 10 | 0 | 0 |
| Staged parent, retry | **757.91** | 7 | 4 | 3 |
| Split parent, usual screens | 810.45 | 10 | 0 | 0 |
| Split parent, retry | 758.64 | 7 | 4 | 3 |

Only one of the six subtrees reached a child screen. It accounts for
the entire change in the search tree. Across all profiles, including
the shorter diagnostics and repeats, all 60 solves finished with an
empty frontier. The 24 solves on reference paths returned checked
optima. The other 36 proved no improvement on the initial cutoff.

## Four complete searches below 34:1

Every arm started from the same single-node checkpoint, with the last
assignment `34:1` in the `t60m40` family. This is an alternative r34
child of a regenerated depth-19 parent that chose c26. It uses only
the common parent bound and warm start. The historical prefix matches
the [earlier study](../joint/), but a fresh CP solve changes the
certificate. In particular the split policy that proved this archived
parent did not prove the regenerated one.

| Policy | Solver CPU s | Wall s | Nodes | Open at finish |
|---|---:|---:|---:|---:|
| Staged parent, usual screens | 498.29 | 713.84 | 5 | 0 |
| Staged parent, retry | **450.74** | 668.34 | **2** | 0 |
| Split parent, usual screens | 503.46 | 713.67 | 5 | 0 |
| Split parent, retry | 455.48 | 679.75 | 2 | 0 |

These are total solver CPU seconds from entry to the subtree through
all descendants. The common cost of reconstructing its parent was
excluded. One run per arm, four concurrent single-threaded processes on
a shared Linux machine. Elapsed times include contention. Small timing
differences between identical searches are noise.

All four arms proved there was no solution below 608,215,055 here.
They started from a CP bound of 607,820,371.145 and chose column 10.
The staged parent reached 608,070,372, the split parent 608,020,372.
The first 20,000 visits per candidate excluded 36 of 40 children.
The extra pass on the other four used **741,799 visits and 1.16 CPU s**
with the staged parent.

| Forced assignment | Retry result | Measured CPU s in the baseline child |
|---|---|---:|
| `47:10` | Excluded | 16.20 |
| `46:10` | Excluded | 17.00 |
| `40:10` | Excluded | 16.44 |
| `31:10` | Limited, solve as usual | 212.20 |

The three excluded children took 49.63 seconds in aggregate before
their frozen checks closed them at iteration 110. The most expensive
child remained. Its cost and the common parent cost varied slightly
between runs, explaining the difference between the direct accounting
and the measured end-to-end saving. Splitting the parent budget added
no exclusions here.

## Controls and failure cases

* Under the live settings the two 21-free and two 25-free controls all
  finished at the initial node, before either policy could change the
  search. The two reference paths returned the published optimum
  608,215,054. Each returned permutation was checked against the fixed
  assignments and rescored on the full problem.
* At 57 free assignments we resumed the actual r1 child
  `44:58,43:45,1:55` from a search through the root. It was chosen
  as a control because it closed in the cut phase in the earlier full
  solve. The frozen search hit its 100,000-visit cap. All four arms
  closed at the first live probe, iteration 100, after 32,027 visits.
  CPU was 287–291 seconds. This checks the early exit at that size.
  We have no timing yet for retries on a branching 57-free subtree.
* The separate [57-free stress test](validation/stress.md) used two
  iteration-10 certificates. They left 49 and 57 cells unresolved,
  safely outside the gate. Splitting raised the combined search and
  setup CPU from 73.81 to 145.35 seconds with no gain. These tests
  exclude CP and descendants.
* To expose more decisions we also tried an **early** profile at 25
  free assignments. It limits CP to ten iterations and disables frozen
  and live probes only at that node. On `30:7` the staged search found
  and proved the optimum in 4,901,200 visits. The split policy used all
  five million visits and needed two descendants. Total CPU rose from
  8.64 to 22.68 seconds. All arms returned the optimum.
* The **short** profile also limits that first parent to 200,000 visits.
  At `30:16` the retry removed `39:7` every time. The three paired CPU
  times went from 11.72, 10.75 and 10.81 to 9.84, 9.07 and 9.09 seconds.
  Median CPU fell 15.9%, with three nodes falling to two. Across the
  three distinct short cases only one of five retries closed a child.
  The sum of case medians fell from 44.39 to 43.49 seconds. Descendants
  used the normal live policy in both diagnostic profiles.

## When the extra pass runs

The original trial used the following values in
[settings or a DNN section](../../../RUNNING.md).

```ini
cut.rc_nodes = 5000000
cut.rc_split = 0
cut.rc_child_nodes = 20000
cut.rc_child_retry = 500000
```

The retry budget and split switch default to zero. The original limits
are now configurable with `cut.rc_child_retry_pct` (default 25) and
`cut.rc_child_retry_cap` (default 10). With those limits the solver
first finishes the usual screens. If there were no invalid results and 1 through
`min(10, floor(m/4))` searches hit the cap, retry just those searches,
where m counts free assignments before branching. A retry starts fresh
and keeps the forced LAP dual prices. It checks row and column prices and
branches on the smaller domain on either side. Each completion pays the
LAP optimum exactly once plus its selected reduced costs. Incident pair
charges are unchanged. A budget miss keeps the child. Only a completed
proof can exclude it. Adoption of an exact child witness remains a
separate setting, off throughout this comparison.

The optional split gives one fifth of the parent visits to the staged
walk and spends the remaining visits directly on the cutoff. It also
checks a lower bound from fixed and linear QAP costs when the omitted
products are nonnegative. A failed attempt retains only previously
completed bounds. The [production replay](validation/) matched 649
archived calls, leaving 13, 4, 10 and 2 children open in the four
fixed-line simulations. The measurements above illustrate why the last
count alone is insufficient for choosing a production policy.

## How the full run was chosen

The [previous full solve](../../../infra/phase1/runs/tai60b-live/readout.md)
used 71.73 CPU hours. In the [archived tree](history.py) 147 of 173
branches had between one and ten surviving children within the quarter-line
threshold. Those 370 direct children included 248 leaves costing 21.41
CPU hours. The 51–56-free parents account for 14.28 hours of that
leaf cost. Counts of children made are only a proxy. Old node records
cannot distinguish a cap from an exact solution retained by the witness
policy or an unavailable screen. These costs are historical exposure,
and only an unknown fraction can be recovered.

The [full run spec](../../../infra/phase1/specs/tai60b-retry.spec)
keeps the existing 260 slots, starting cutoff, trace and unit sizes.
Its [recipe](../../../infra/phase1/recipes/tai60b_retry.par) changes
only the retry budget from the live arm. The [audit](full_solve.md)
compares total solver CPU against `tai60b-live`, then elapsed time.
