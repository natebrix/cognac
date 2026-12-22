# Can one 56-free tai60b node close its twin?

**Yes, if it gets there first.** At CP step 500, two transferred
certificates proved their targets with the stronger search. Both
targets proved themselves more cheaply from their own step-500
certificates. At equal progress and equal visit budgets we saw no
extra proofs from transfer. A useful test of sharing would need to
measure the head start at the receiving node.

## What moved between nodes

We selected four costly cut-phase leaves from the
[retry comparison](../../selective/threshold/). All survived the 25%
and 36% policies with the count ceiling removed. A24 fixes
`44:58,43:45,1:24` and B24 fixes `44:45,43:58,1:24`. Each also fixes
row 22 to either 31 or 48. Compare A24 with B24 at the same column.
These are two related pairs deliberately selected for late proofs.

The twins have identical reduced quadratic terms in the same order.
For every remaining permutation the objective difference is therefore
a constant plus a linear assignment cost. Keep the source pair
charges. In the solver's transposed convention, add
$S(C_Q-C_P)^T$ to the reduced outer assignment matrix of source $P$,
where $Q$ is its twin and $S=256$ ticks per unit. Solve one new
assignment problem, update the constant by the change in shift and
use its dual prices to get nonnegative outer costs. This preserves
the lower bound inequality pointwise. Source pair charges that were
clipped down for compact storage may weaken a later proof.

The extra assignment solve costs $O(m^3)$. The
[implementation tested here](https://github.com/natebrix/cognac/blob/40133b4d/latest/rcbound.C#L784-L785)
also copies the $O(m^4)$ pair table. A shared immutable table would
avoid that copy within a process. Separate processes would still need
a way to make it available. See the [work distribution](../coverage/).

## Equal budgets and equal CP progress

We saved the solver's live CP certificates with no change to search
decisions. The [collector](collect.py) checks node records and all
non-timing RC fields apart from process IDs against the archived run.
We also [recomputed](replay.py) the reduced objectives and nested
assignment bounds independently. Transfer reads only the source
certificate and the target objective, which is known before target CP.

Each entry below counts proofs out of four targets. Each search
starts fresh. Mode 0 is the usual search. Frontier mode 6 prices
rows and columns, checks partial QAP cost and breaks ties using flow.
The two later caps deliberately exceed the 200,000 used in the solve.

| CP step | Visits per search | Own, mode 0 | Twin, mode 0 | Own, mode 6 | Twin, mode 6 |
|---:|---:|---:|---:|---:|---:|
| 100 | 200,000 | 0 | 0 | 0 | 0 |
| 250 | 200,000 | 0 | 0 | 0 | 0 |
| 500 | 5,000,000 | 2 | 1 | 3 | 2 |
| 750 | 5,000,000 | 3 | 2 | 4 | 2 |

Read the [individual trials](summary.txt) by **target**. For
example, at step 500 the A24 certificate for column 48 closed B24
in 3,377,232 mode-0 visits. B24 closed itself in 200,140. The only
successful transfers in either direction targeted column 48.
At step 750, mode 6 closed A24 at column 31 locally in 3,860,866
visits. This was the only node to reach a final exit certificate
in the original run. That certificate failed to close its twin
within five million visits in either mode.

## A cheaper first experiment

We rechecked the four step-500 certificates with the unmodified
`triangle-slack` direct search. CPU includes the failed walks and
excludes identical setup work.

| Visits per search | Closed early | Walk CPU across four | Added CPU vs 200k |
|---:|---:|---:|---:|
| 200,000 | 0 | 3.10 s | — |
| 400,000 | 1 | 5.14 s | 2.04 s |
| 1,000,000 | 2 | 11.10 s | 8.00 s |

B24 at column 48 missed by 140 visits. A24 at column 48 needed
695,190 visits. Both ran through step 750 with the original schedule.
In a separate experiment, leave steps 100 and 750 alone, skip step
250 and allow 400,000 visits at step 500. That holds the scheduled
maximum visits constant for a node reaching every probe. It can still
change CPU, which depends on the cost of each visit and how far CP
gets. The current `cut.rc_probe_nodes` controls all steps together.
This proposal requires a schedule change.

Test on a broader sample including misses and early exits. Measure
the entire solver, charging every failed attempt. The four leaves
alone cannot estimate savings for a full run. See the
[historical probes](../gap/), [raw searches](probes.csv),
[production controls](direct.csv) and [reproduction instructions](reproduce.md).

## Separate arithmetic check

An extreme synthetic chain of 1,300 transfers exposed signed overflow
in the frontier branch's staged budget calculation. The
[reproducer and tested fix](reproduce.md#arithmetic-stress-test)
are isolated here. All transfers above were single-hop direct
searches. The current solver has no transfer API.
