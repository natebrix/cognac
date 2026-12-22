# Which reduced-cost searches merit more CPU?

December 14, 2026 · [Tai80b peak](../tai80b/README.md#peak-analysis) · [All-cell masks and branching](../global_cells/) · [Target schedules](../stage_trials/) · [Replay instructions](reproduce.md)

**Two additional parent proofs at the existing five-million-visit ceiling.** The
joint search closed tai60b `34:1` and tai50b `25:48`. The latter is especially
interesting. The child that survives the ordinary line screen, `19:30`, had
267 nodes and 4,299 CPU seconds in the older CP run. Its parent took about
four seconds of direct search here. These are different runs, regenerations
of the state and hosts. Only a paired full solve can measure the saving.

The [combined replay](#how-much-should-we-spend-on-survivors) left
**2 children open versus 13** at an extra 12.4 search CPU seconds.
My first paired trial would isolate the child retry, which by itself left
four children open for 4.8 extra seconds. Then measure the stronger
parent search and the combination.

The proposals for retaining the forced LAP dual, searching both sides,
using the actual QAP during search, screening all cells and revisiting
stage sizes came from Gemini Carbon's comments on the research note,
shared by Nathan Brixius. We implemented independent tests. The flow
tie-break and the budget split below came from investigating the misses.
All experiments use a private build. The production solver is unchanged.

## Parent search

We used the nine [warm](../warm/) and eight [held-out](../heldout/)
handover certificates, each at its archived cutoff. One trial consists
of all 17 calls. Reported CPU is the median of three sums of process CPU
seconds, excluding CP, loading and the common integer reductions. The order
of variants alternated. Visit-limited failures count at their full cost.
Three nodes on reference paths returned the exact optimum in every arm.
“Excluded” means no completion under the integer target. The other two
possible outcomes are an exact solution below target and an interruption.

| [Direct to final target](parents.csv) | Excluded | Exact | Limited | Visits | Search CPU s |
|---|---:|---:|---:|---:|---:|
| 0, existing search | 11 | 3 | 3 | 15,307,020 | 8.68 |
| 2, price and branch on both sides | 12 | 3 | 2 | 14,501,678 | 7.74 |
| 4, add true QAP and GL | 12 | 3 | 2 | 12,196,219 | 20.75 |
| 5, both sides and flow tie-break | 12 | 3 | 2 | 14,574,045 | 8.62 |
| 6, add true QAP to 5 | **13** | 3 | 1 | 8,386,471 | 16.39 |
| 7, add GL to 6 | **13** | 3 | 1 | 7,746,201 | 18.75 |

The flow tie-break mattered more here than the small GL calculation.
With the original index order, mode 4 failed to prove `34:1` even though
it reached zero full permutations. Among equally constrained B indices,
choosing the one with the largest remaining interaction moves the most
flow into the next linear costs. Mode 6 then closed in 594,976 visits and
mode 7 in 515,757, both around 1.9 seconds. The tie-break alone also failed.
We chose it after seeing the failure. Reversing the order within both
sides preserved the mode 7 proof in 519,020 visits. Exchanging the QAP
sides exhausted the budget. See [dense rechecks](recheck.csv).

On `34:46`, mode 4 reduced visits from 262,813 to 14,283 and full
permutations from 31,421 to zero. On `25:48`, even mode 2 closed in
4,333,185 visits and 2.98 CPU seconds. Reversal and exchange both
confirmed that proof. On `34:16` all variants ran out of visits.
Mode 7 spent 11.53 CPU seconds there against 2.28 with the original walk.
That one miss accounts for most of its extra cost. Fewer leaves alone
make a poor performance measure.

### Does the production schedule change the result?

Yes. [Calling improve](staged.csv) with the same five million shared
visits cost the original search 8.57 seconds. Mode 2 lost its `25:48`
proof to intermediate stages. Modes 6 and 7 still proved both additional
nodes, at 25.80 and 27.41 seconds. Mode 7 needed 1,067,644 visits on
`34:1` and 3,550,401 on `25:48`.

We next gave the ordinary staged search the first million visits. On a
miss we kept every completed bound and spent the balance directly at the
cutoff. [Mode 16](mixed.csv) uses mode 6 for this second attempt. It
proved both nodes in 1,594,976 and 3,734,120 total visits, respectively.
Across 17 cases it cost **17.19 CPU seconds versus 8.93** for the matched
original. At the one remaining miss, `34:16`, it gave up 50,000 units of
intermediate bound. Modes 10 and 12, using direct modes 0 and 2 on the
retry, gained no proofs. We would test this split selectively on difficult
exits. The [schedule study](../stage_trials/) isolates the effect of
changing targets alone.

At 20 [earlier CP endpoints](fresh/) and 100,000 visits, every variant in
[the replay](early.csv) gave 12 exclusions, four exact answers and four
interruptions. Mode 0 cost 1.05 seconds, mode 2 cost 1.48 and mode 7 cost
2.98. These results argue for leaving the periodic probes alone.

## Child screens

Fix the historical line and screen every assignment on it, even if another
bound might already prune that child. The 600 tests are a separate panel.
A successful parent proof would remove the need for its screens.

| [20,000 visits per child](screens.csv.gz) | Excluded | Exact | Limited | Visits | Search CPU s |
|---|---:|---:|---:|---:|---:|
| 0, existing | 582 | 3 | 15 | 412,056 | 0.912 |
| 1, reuse the forced LAP | 585 | 3 | 12 | 313,511 | 0.601 |
| 2, both sides too | 586 | 3 | 11 | 252,840 | 0.605 |
| 6, true QAP and flow | 588 | 3 | 9 | 241,705 | 1.245 |

The three extra completions from reuse alone were leaves worth about
25 seconds in total in the [older tree](history.txt). All six new
exclusions from mode 6 were leaves too. The expensive branches survived.

On [all 9,828 assignments](fresh-lines.csv) from 18 earlier 22–26-free
endpoints, mode 1 cost 3.90 seconds against 4.20 and cut unfinished
searches from 586 to 562. It finished 27 more and lost three others.
Mode 2 finished 75 more and lost five, at 4.51 seconds. Traversal under
a cap can change either way. The endpoints include two pairs of snapshots
at different iterations of the same node. These tests give no independent
sample of branch-and-bound decisions.

### How much should we spend on survivors?


**Revisit the few children that hit the cap.** In a first pass, use the
original screen with 20,000 visits per child. If at most a quarter of the
line and at most ten children time out, retry just those children using
mode 2 with 500,000 visits each. Charge both attempts. A failed retry
leaves the child open. Completed first-pass proofs remain intact. We chose
these thresholds after examining the results.

To simulate the two decisions together, use the original line only where
the chosen parent search timed out. Sum the recorded calls per repetition,
counting each parent walk once per fixture. The regenerated nodes
come from separate replays. The calculation holds the branching
line, incumbent and other bounds fixed. It excludes integer setup, DNN,
CP and subsequent subtrees.

| [Fixed-line simulation](retry.txt) | Parents needing screens | Children open | Search CPU s |
|---|---:|---:|---:|
| Existing staged parent and 20k screens | 3 | 13 | 9.67 |
| Same parent, retry survivors | 3 | 4 | 14.44 |
| Split parent budget, 20k screens | 1 | 10 | 17.81 |
| Split parent budget, retry survivors | 1 | **2** | **22.07** |

Eleven fewer unresolved children cost about 12.4 extra seconds here.
Their [old subtrees](history.txt) accounted for 5,139 of 9,592 CPU seconds
under those 13 children. This concentration is a reason to test the policy.
It cannot be booked as CPU saved. The two remaining children on `34:16`
were `31:10` and `47:10`, together worth about 4,453 historical CPU seconds.
In the history table `C` means an exclusion, `-` a limit and the four
positions are modes 0, 1, 2 and 6.

The cap matters. In the independent [500k trial](deeper.csv.gz) on all 600
children, mode 0 left eight open in 6.69 seconds. Mode 2 left four in 5.15
seconds. A [single run at one million](long.csv.gz) bought no further
mode 2 proof. On the earlier [9,828 cells](fresh-deeper.csv), using 500k
mode 2 everywhere raised CPU from 4.65 to 63.97 seconds and lost four
old completions. Two very early 25-free checkpoints accounted for most
of this expense.

For the [retry sensitivity check](retry.py), treat every row and column
of these earlier snapshots as a separate alternative. The 840 lines thus
count each cell twice. A complete line has no timed-out cells. Allowing
retries only when at most 10% time out took the number of complete lines
from 629 to 739 in 12.28 versus 9.29 seconds. Relaxing this to 25% reached
740 at 21.83 seconds. These are sums from a single [cell replay](cells.csv.gz).
The stricter rule missed the two expensive `40:10` and `46:10` exclusions
at the 40-free handover. Keep the size and phase of the QAP in view.

### What about changing the line itself?

[All 1,600 cells](all.csv.gz) on the remaining `34:16` case took 39.63
CPU seconds in mode 6 at 20k per child. The [ranking](lines.py) favors
r51 with four survivors against six on Cognac's c10. At one million
visits, [r51](r51.csv) still has three, while [c10](c10.csv) has two.
The [stable forced-LAP mask](../global_cells/) alone favors c54, with
nine survivors under mode 6 at 20k. This is weak support for replacing
the branching rule. A survivor count alone misses the variation in
downstream work.

## What the kernel does

* **0** uses the existing walk. **1** retains the duals of the forced
  Hungarian LAP. If its optimum is L, every completion pays L plus the
  selected reduced costs. Scatter the packed submatrix into the active
  rows and columns and subtract L once from the available certificate
  budget. Future incident pair charges are unchanged. This only affects
  forced screens.
* **2** also prices every row and then every column net of the row price.
  A candidate must cover its reduced cost from the residual budget. Branch
  on the smallest surviving domain on either side, preferring a B index
  on ties. A singleton on either side leaves one recursive choice.
* **3** maintains the fixed part of the actual objective and a linear
  cost matrix in quarter units. A new assignment adds both directions of
  each fixed-to-free interaction. Each diagonal is charged once. When the
  free off-diagonal products are known nonnegative, dropping them gives
  a second lower bound. Apply the same row and column filter to that bound
  on the surviving certificate edges. Both tests must pass independently.
  Adding these lower bounds would double count the objective.
* **4** adds a directed Gilmore–Lawler lower bound at 2–10 free assignments.
  For each possible assignment, opposite sorts lower-bound that row's
  interaction with the remaining free assignments. With signed inputs,
  skip the nonnegative shortcut. Each directed interaction belongs to
  exactly one row in the GL sum.
* **5, 6, 7** repeat 2, 3, 4, breaking equal B-side domain sizes by the
  largest sum of absolute incoming and outgoing flows to remaining indices.
  See [implementation](joint.inc) and [replay](replay.C). The full original
  objective still checks any leaf. A capped walk exports no solution.

## Solver controls and next trial

On tai25b, we enabled child screens and disabled parent RC in two matched
builds, changing only forced-LAP reuse. With [child witnesses](witness.csv)
both proved 344,355,646 at the root, 34.27 and 34.66 total CPU seconds.
[Without witnesses](solve.csv) both took 23 nodes, 141.43 and 137.95
seconds. Within each pair the visit and leaf counts were identical.
RC accounted for less than 0.14 seconds in every run. These check
integration and do not establish a speedup.

Our next test would hold CP and live probes fixed, compare the four
policies in the fixed-line table on matched warm subtrees, and charge
**total solver CPU** including all surviving descendants. Include
separate 40–50-free and 57-free cases, plus controls on the optimum path.
Keep the existing child witness policy identical. Defer a full tai80b
solve. Its [peak child](../tai80b/README.md#peak-analysis) kept 79 of 79
children, and giving wide-open lines a larger blanket budget risks a
substantial loss.
