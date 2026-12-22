# Budgeting live reduced-cost searches by progress

**[New full solves](next/)** · [Adaptive live probes on sko42](next/sko42.md)
and [four tai60b comparisons](next/tai60b.md), including compact RC storage
and two cut sweeps. The [joint search replay](joint_live/) tests an alternative
to the direct walk.

**[December 15 results](overnight_results.md)** · Extending live checks
to two million visits saved 3.73 CPU hours on tai60b. On sko42,
two-sided screening won and adding all live checks cost 3.61 hours.
The [independent audit](coverage/) covers one short line in the export.

**Use a fresh certificate's distance to the cutoff to decide how much
to search. Keep the decision to start a probe separate.** In these
experiments a live probe tries to prove the entire node during CP.
The percentage rule for retrying children after branching is a
different decision. Neither rule needs communication among workers.
[Twin transfer](../frontier_review/twins/) remains an offline study.

The experiments below change only the visit limit at existing checks.
The [full 36% trial](../selective/threshold/p36.md) used fixed live
allowances. Both proposed policies accommodate all 98 observed proofs.
The running CP gap also deserves a test as a way to decide when to start.

[Overnight experiment](overnight.md) · Full tai60b and optional sko42
solves to measure what lies beyond the 200,000-visit cap.

## Which signal?

Compare bounds from the same node. The running CP best can reflect
a different iterate from the certificate RC would actually search.
At step 250 the two signals moved in opposite directions on **all 23**
selected tai60b paths reaching that check. At step 500 all 19 remaining
paths had a new high for the fresh Gilmore–Lawler (GL) bound. On
seven warm sko49t siblings the fresh GL bound improved at step 250
in **all seven**. Skipping a particular iteration encodes a pattern
in the Taillard traces that disappears on this grid example.

| Recorded paths | Live attempts | Fresh GL deteriorated at 250 | Recorded proofs at the original limit |
|---|---:|---:|---:|
| tai60b, 26 | 80 | 23 of 23 | 17 |
| tai40b, 1 | 5 | 0 of 1 | 1 exact minimum |
| tai80b, 7 | 27 | 6 of 7 | 0 |
| sko49t, 7 | 14 | 0 of 7 | 0 |

These are selected paths, many with shared parents. The count of 23
uses 21 from the [quarter](../selective/quarter/) and
[threshold](../selective/threshold/) studies and two from the
[earlier pilot](../../admm_loop/early_rc/late/). The full solves
reported 0/418 and 0/348 at step 250, without committing individual
probe gaps. Their overlapping trees cannot be counted as independent tests.

Three reasons to use other signals with care follow.

* On 444 matched nonroot CP nodes in the frozen and live tai60b runs,
  node CPU fell by 8.98 hours. Of that difference, 4.71 hours lay at
  177 nodes where the first DNN bound was more than 0.1% short. A
  tight entry gate risks missing valuable work. These are raw CPU
  differences across hosts, not causal estimates of an alternative rule.
* The same depth and size can hide very different RC costs. All four
  [twin leaves](../frontier_review/twins/) have 56 free assignments at
  depth four. Step 500 took 200,140 visits on one, 695,190 on another
  and over five million on the remaining two.
* Assign equal mass to each affordable child in depth-first search and
  count the mass already exhausted. After 200,000 visits on B24/48
  this gave 77.4% in forward order and 25.7% in reverse order. Counting
  completed siblings is a poor estimate of remaining CPU.

## Two allocation rules

Use the current probe's floating GL bound, including the shift and
cut correction. It is available after certification and before the
integer walk. Let $g_t$ be the cutoff minus this bound and $B$ the
ordinary visit limit. Use the first valid **live** probe as the
reference. It gets $B$ visits. No policy uses a future check or
replaces a proof. A smaller limit can only return control to CP earlier.
The same exact RC checks and incumbent verification still apply.

**Carry** is the conservative test. If the gap grows above the smallest
previous gap $g_{min}$, hold back $\lfloor B(1-g_{min}/g_t)\rfloor$ visits,
leaving at least one and storing at most $B$ across all such setbacks.
Spend the reserve at the next strict new low. A tie gets $B$. The
reserve expires with the node. After any $k$ checks the total allowance
is at most $kB$. This caps visits, while CPU per visit and setup costs
can vary. All 18 recorded proofs in the table fit their revised limits.

**Ratio** uses $\min(M,\max(1,\lfloor B g_1/g_t\rfloor))$ visits.
The ceiling $M$ can limit a single expensive miss. If the gap halves
the allowance doubles. If it doubles the allowance halves. This rule
can raise the total allowance at a node. The ratios are invariant to
a common positive scaling and shift of both cutoff and bounds.
For a nonpositive first gap use $B$. For a later nonpositive gap use
$M$ in the ratio test. Carry makes no further deposits after a zero
gap. See [budget.py](budget.py) for edge cases.

These are heuristics for spending CPU. A stronger scalar GL bound does
not imply an easier residual search. Neither rule predicts the cost of
forming the next certificate.

## Actual replays

The [30 snapshots](order/samples.csv) cover four tai60b leaves and
seven sko49t siblings. The [report](results.txt) replays fixed search
prefixes at $B=200{,}000$ and stops at the first proof on each path.
A search hitting a million visits without a proof is censored there.

| Policy | tai60b visits | B24/48 closes at | sko49t visits | Grid live proofs |
|---|---:|---:|---:|---:|
| Fixed 200k | 2,688,665 | 750 | 2,800,000 | 0 |
| Drop 250 and double 500 | 2,468,957 | 500 | 1,400,000 | 0 |
| Carry | 2,608,070 | 500 | 2,800,000 | 0 |
| Ratio with ceiling 1M | 3,231,027 | 500 | 4,447,709 | 1 |
| Fixed 1M | 11,947,037 | 500 | 13,687,753 | 1 |

On B24/48 the ratio rule offered 139,112 at step 250 and 365,699
at step 500. Both experimental rules caught the 200,140-visit proof.
Neither caught A24/48 at step 500. On sko49t c22 the shortfall fell
from 9.44 to 1.57. A [paired run](pair/) confirmed the ratio rule
closed it at step 250 after 687,753 visits. With 200,000 it ran to
278. Ceilings of two or three times $B$ miss this proof. Four and
five times $B$ both catch it. This one event cannot establish a default.

### Price the successful grid proof against every miss

The two c22 runs agree on both fresh GL values. From the end of the
second walk to CP return the control spent 8.847 seconds and the
ratio arm 0.025. We timed the step-250 walk on each of the seven
certificates in both orders, including the six misses. The initial
200k step-100 walk and step-250 setup are shared in these comparisons.

| Step-250 rule | Walk CPU s | Additional walk CPU s | Net marginal saving |
|---|---:|---:|---:|
| Fixed 200k | 4.27 | — | — |
| Ratio capped at 1M | 9.63 | 5.35 | +3.47 s |
| Fixed 1M | 18.99 | 14.72 | −5.90 s |

**The cheaper control matters.** Omitting the seven original step-250
misses would remove 6.92 measured CPU seconds including setup. Omitting
both checks would remove 14.81 seconds. These estimates assume unchanged
subsequent CP work. The production sko42 screening comparison already
leaves live probes off. Keep that choice pending a wider test with an
off arm. This is a marginal comparison on one family of siblings with
a 350-iteration CP cap. A full-solve CPU result requires fresh runs.

## What to measure next

The extra allowances on misses have unknown outcomes. Replay a sample
of those misses, including deep and wide-gap nodes, before selecting
a ceiling. The carry rule is the first candidate for a paired Taillard
test because of its prefix budget.
Keep child retry settings identical. Compare whole solver CPU, then
elapsed time. On grid instances include the cost of *starting* each
probe, which already includes certificate formation and nested LAPs.

[Reproduce the study and check a new export](reproduce.md)
