# Two-level reduced costs on held-out Taillard branches

**Six of eight open nodes pruned within five seconds each.** The two
remaining lower bounds rose by 250,001 and 350,000. Continuing CP-ADMM
pruned none. The outer-only control never completed its first target.
Both 50-free cases closed without evaluating a single full permutation.

[Protocol](protocol.md) · [Method and commands](method.md) · [Paired runs](staged.csv) · [CP checkpoints](cp_checks.csv) · [Lookahead](line.csv) · [Child decisions](children.csv) · [Verification](verification.txt)

## Parent-bound comparison

These are four sibling pairs selected from the tai60b-261205 and
tai50b-261211-cp traces. Each pair has one small and one large archived
gap. All eight are off the known optimum path and all reached handover.
We used the [pilot](../warm/README.md) schedule unchanged. The archive
has no saved warm states, so the experiment reconstructed each immediate
parent and transferred its state and cut pool to the two children.
Both methods start from the same regenerated state. The historical gaps
sometimes differ substantially, even in their ordering within a pair.

| Instance | Free | Last fix | Replayed gap | CP gain | Two-level gain | CPU s | Result |
|---|---:|---|---:|---:|---:|---:|---|
| tai60b | 40 | 34:46 | 198,226 | 2,699 | 198,227 | 0.78 | Pruned |
| tai60b | 40 | 34:16 | 381,324 | 3,254 | 250,001 | 5.01 | Open |
| tai60b | 45 | 33:16 | 143,299 | 0 | 143,300 | 1.62 | Pruned |
| tai60b | 45 | 42:16 | 110,622 | 0 | 110,623 | 1.03 | Pruned |
| tai60b | 50 | 26:16 | 148,881 | 0 | 148,882 | 1.90 | Pruned |
| tai60b | 50 | 27:16 | 175,914 | 0 | 175,915 | 1.62 | Pruned |
| tai50b | 42 | 19:48 | 190,719 | 0 | 190,720 | 0.76 | Pruned |
| tai50b | 42 | 25:48 | 372,532 | 0 | 350,000 | 4.99 | Open |

Gaps are to the recorded cutoff. A successful search reports the next
integer above it and stops. That value need not be the exact optimum of
the branch. Search costs include raw input preparation, both levels of
integer LAPs, the interrupted stages and cleanup. The total was **17.73 CPU
seconds**, of which 7.72 went to the six prunes. The five-second limit
uses wall time for the search and extra CPU time for CP, with one BLAS
thread. Collection and snapshot writes are separate. Jobs shared an AMD
EPYC 9V74 host.

CP checks only every ten iterations. At 50 free, 26:16 had no further
check within five seconds. Including its first check at 5.07 seconds
raises its gain to 985. Allowing every node the [first check past five
seconds](cp_checks.csv) still prunes none. On 27:16 that check was as late
as 9.81 seconds.

## What lookahead adds

A separate test took the archived branching line at each node. Every
candidate pays its own outer reduced cost. Once a candidate is forced,
the two directed inner reduced costs connecting it to each possible
remaining assignment become linear costs. One constrained LAP then bounds
that child without another DNN solve. The [derivation](method.md) gives
the full test, including a 20,000-visit fallback per child.

| First test that ruled out the child | Additional exclusions | Total |
|---|---:|---:|
| Forced assignment's outer reduced cost | 37 | 37 |
| Constrained outer LAP | 3 | 40 |
| Include the forced assignment's pair costs | 261 | 301 |
| Capped two-level search | 40 | 341 |

Across all eight lines this cost **10.41 CPU seconds** including setup.
The 13 other children exhausted their budgets and remained open. These
are alternative uses of the same certificate. Do not add their prunes or
CPU coverage together.

**The costly branches matter more than the count.** The 341 excluded
children represent 7,676 of 17,850 historical descendant CPU seconds
(43.0%). On the two parents that stayed open in the staged test,
lookahead ruled out 71 of 82 children. They accounted for just 518 of
9,956 historical CPU seconds (5.2%). On tai50b 25:48 a single surviving
child carried over 4,298 seconds. These are retrospective subtree costs.
There is no end-to-end speedup measurement here.

## Checks and next test

The eight final completed bounds and their leaf counts reproduced with
the two QAP sides exchanged. SciPy independently recomputed every GL
value. Of the 341 individual exclusions, 336 reproduced with sides
exchanged and the remaining five with both index orders reversed. Three
known-optimum paths from the [pilot control](pilot_line.csv) each kept
the correct child. The checks rely on Cognac's existing floating-point
certificate.

All six regenerated gaps below 200,000 closed. The two above 370,000
stayed open. There are no data between those ranges in this small
selected sample. A useful next test would run at actual production
handover with full ancestry, stratify by that gap, and compare total CPU
and descendant work on identical starting frontiers. In particular, test
whether the extra child filtering pays for itself after a failed parent
attempt. The production solver and its recipes are unchanged.
