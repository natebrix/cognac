# Adaptive live probes on sko42

**Keep two-sided child screening with live probes off as the grid
control.** Adaptive RC found the optimum at depth 8 and removed most
of the longest path. The complete solve used 8.21 more CPU hours.
Machine-speed checks put the comparison close to even. The clearest
opportunity is to reduce expensive misses near the top of the tree.

| Solve | Solver CPU h | Coordinator wall after root | Nodes | Branched | Max depth |
|---|---:|---:|---:|---:|---:|
| [Off](../../../../infra/phase1/runs/sko42-next-off/) | 206.90 | 4h 34m 33s | 38,457 | 1,438 | 39 |
| [Adaptive](../../../../infra/phase1/runs/sko42-next-adaptive/) | 215.11 | 4h 49m 29s | 38,175 | 1,389 | 10 |

Both runs used build `0fa6ba8d`, started at 15,814 and returned the
same permutation. It scores **15,812** on sko42t and inverts to the
QAPLIB solution. Both queues emptied. All branches have the stated
children. The trace also contains 15 and 18 pops discarded before
the node count increments. See the [audit output](sko42.txt).

## CPU first

Total CPU includes the root and all live work. The raw increase was
**3.97%**. Both runs used the same instance types and logged zero Spot
notices. Still, 22,507 DNN leaves at depths 3–6 with identical printed
records apart from CPU cost 51.23 hours off and 53.67 hours adaptive
(+4.75%). The [standard timing check](../../../sko42_ab/arms_by_depth.py)
estimates a factor of 1.04427 from first DNN time per iteration. Applying
it to all adaptive CPU gives 205.99 hours (−0.44%). Using depths 2–4
or 5–7 instead gives −0.87% or +0.70%. A single pair of solves cannot
resolve that difference.

Of 5,423 checks on 2,859 nodes, 2,505 skipped before GL and 339 after
GL. The 2,579 searches produced 847 cutoff proofs, one exact minimum
and 1,731 misses. Their cost including skips was 2.96 CPU hours,
already in the cut phase. Misses alone cost 2.60 hours.

On shared ordered paths with at least one actual walk, the 844 nodes
with an eventual hit saved 1.33 raw CPU hours. The 929 with no hit
cost 3.23 extra hours. With the standard timing adjustment these
become 2.05 saved and 2.00 added. Restrict further to the 1,273 paths
matching on printed QPB, first DNN bound and entry cutoff. The split
by depth persists with either timing convention.

| Matching nodes with walks | Nodes | Off h | Adaptive h | Raw change h | Adjusted change h |
|---|---:|---:|---:|---:|---:|
| Depths 2–4 | 902 | 25.28 | 27.18 | +1.90 | +0.75 |
| Depths 5–10 | 371 | 7.22 | 6.48 | −0.74 | −1.02 |

These node times include earlier misses on the same path and exclude
descendants. The archive cannot establish identical internal warm states.

## Which walks earned their cost?

Split the admitted GL shortfalls at half the current 0.1% ceiling.
The gap is (cutoff − fresh GL) / cutoff. Each row counts walks, so
the same node can appear at multiple checks.

| Depth | GL gap | Walks | Hits | CPU s on misses |
|---|---|---:|---:|---:|
| 2–4 | ≤0.05% | 1,132 | 453 | 4,310 |
| 2–4 | >0.05% | 652 | 7 | 3,534 |
| 5+ | ≤0.05% | 519 | 367 | 571 |
| 5+ | >0.05% | 276 | 21 | 954 |

The seven shallow hits in the wider band all closed in the control's
cut phase too. Those seven matched nodes together saved about 42 raw
seconds against 3,534 seconds spent on the 645 misses. That miss cost
is a gross opportunity. Forming the certificate still costs time and
skipping a proof changes later work.

**Next experiment.** Replay the wider band on other grid parents,
including sko49t. Compare a smaller initial allowance with 2M, charging
all continued CP and descendant work. Keep the deep checks as a
control. A global 0.05% threshold would have missed the exact incumbent
here, and the same wider band before depth five produced 15 hits in 82
walks on [tai60b](tai60b.md). The split is exploratory.

## Why fewer nodes saved little time

The exact hit came at CP step 100 after 793,836 visits and 0.974 probe
CPU seconds at depth 8. Off followed the same prefix through enumeration
at depth 39. The 31 omitted descendants cost only 0.104 CPU hours.

Of 37,839 shared paths, 4,353 had different final cutoffs. Among 1,377
parents branching in both runs, only `22:14,7:41` changed lines.
Off already had 15,812 there, while adaptive still had 15,814. The
[depth-two strong branching rule](../../../../infra/phase1/recipes/sko42_adaptive.par)
uses a 6% gap relative to the root. The reconstructed gaps were
5.9270% and 6.0194%. The rule predicts 41 and 42 strong calls overall,
matching the summaries. Here c35 with 40 children became c6 with 19.
Including the parent, this subtree rose from 1.205 to 1.590 CPU hours.
Incumbent timing can change expensive decisions independently of the
probe result at a particular node.

## Reproduce

From the repository root, run

```bash
d=experiments/triangle_slack/probe_budget/next
python3 -IB "$d/sko42.py" | diff -u "$d/sko42.txt" -
```

The [script](sko42.py) joins the archived progress CSV to DNN nodes
in export order and reconciles every step with the live summary.
Raw DNN export coverage is checked on the collecting machine.
