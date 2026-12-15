# Coverage of the short sko42-rc-probe-live branch

**The original tree has one missing record. Independent solves exclude
every assignment absent on that line.** No row was inserted into the
original trace and no acceptance check was relaxed. The completed search
and the extra verification together cover the line. Keep the live
timing and the supplemental verification cost separate.

## What the original records establish

The [manifest](observed/manifest.json) reports all 3,284 units merged,
none without node traces, and 38,231 DNN observations for 38,231 DNN
nodes. The 38,246 node records comprise those 38,231 nodes plus 15
discards. The [incumbent](observed/incumbent.json) recomputes to
15,812 on sko42t. The only discrepancy is at depth 2, fixes
`22:1,28:41`. The parent reported 25 children on column 35 and 24
appear in the merged node log. All indices are zero-based.

The [control](../../../../infra/phase1/runs/sko42-rc-probe-both/)
and the original one-sided arm both recorded all 24 plus `33:35`,
discarded at a cutoff of 15,810.05. They had the same printed parent
bounds, line and earlier cutoff of 15,812.05 as the live run.
This identifies a likely missing child. The original parent record
does not list the 25 children individually.

## Independent coverage

We fixed the same two assignments and considered *all* 40 remaining
rows for column 35. Exactly 24 appeared in the live trace. For each of
the other 16 we started a fresh solve with the three assignments fixed,
the verified incumbent 15,812 and the live recipe. No symmetry reduction,
guide, inherited cuts, inherited bounds or parent state was used.
Eight closed at the first DNN bound and eight during CP. All 16 exited
normally with one node counted, one fathomed and an empty stack.
The original solver build preceded the trace correction.

The matrices are symmetric, with even diagonal products and no linear
term. Off-diagonal contributions come in equal pairs. Any improvement
would therefore have objective at most 15,810. The lowest printed bound
is 15,810.0661. Even allowing for four-decimal output it exceeds the
solver cutoff 15,810.05. The candidate `33:35` reached 15,810.0780
in 136.94 CPU seconds. [All 16 solves](cold.nodes) took 1,564.82 node
CPU seconds here. This check does not depend on selecting the correct
missing row or on whether the original cutoff changed at that worker.

## How a record can go missing

At a time limit, steal or guide return, the solver writes its pending
stack. Before the driver writes the final state, `list_clean_up`
removes nodes whose inherited bound is already at least the incumbent.
The old routine removed these nodes without a discard counter or
trace line. The worker then returned the smaller stack. This can
happen even when every unit and every DNN record reached the collector.
The merged export alone cannot identify the exact handoff responsible.

A reproducible four-facility test with zero matrices starts with an
upper bound of two. The first guided child attains zero and the
worker returns. Previously the other three children disappeared from
the trace. They now produce three P records and three counts in
`pop_f_level`. The cutoff comparison and returned stack are unchanged.
The [regression](../../../../tests/guide_test.py) checks that the
worker's expected line count includes all three.

## Reproduce

The diagnostic copy in [observed](observed/) contains the original
compressed node log and the numerical run records supplied after
publication stopped. The two live reports were regenerated from the
DNN export. The raw worker trace stays outside Git. The archive is
kept apart from Phase 1's accepted collections.

```sh
d=experiments/triangle_slack/probe_budget/coverage
python3 -IB tools/tree_check.py "$d/observed/nodes.txt.gz"  # expected exit 1
python3 -IB "$d/verify.py"                                 # check saved results
python3 -IB "$d/verify.py" --rerun --jobs 3                 # fresh local solves
```

With the original Mac checkout and AWS session,
`python3 -IB experiments/triangle_slack/probe_budget/coverage/ledger.py`
also reads the retained strong-branch records and unit handoffs for
this line. It makes no changes to the run.
