# A on complete small Taillard solves

**The result depends on the problem, the shortlist and when the incumbent is found.**
At one candidate per side on tai20b, Rule 11 saved 9% CPU on average.
Changing just the first differing decision reproduced little of the node
saving. When both runs started with the optimal cutoff, that decision
disappeared.

These are single-process runs of stock Cognac at 69f029be. Each cell
reports the solver's processed nodes and mean CPU seconds over two runs,
in forward and reverse order. The order was 9/1, 11/1, 11/2, 9/2 and
then the reverse. Width is the number of candidates **per side** from
the DNN marginals. Rule 11 uses an exponent of 32. All main runs started
at the QAPLIB optimum plus one, without a permutation.

| Instance | Width | Rule 9 nodes / s | Rule 11 nodes / s | CPU change | First difference by depth, line and children |
|---|---:|---:|---:|---:|---|
| tai20b | 1 | 92 / 11.798 | 71 / 10.732 | −9.0% | 4, r14 (16) → c9 (16) |
| tai20b | 2 | 82 / 11.385 | 79 / 11.104 | −2.5% | 7, r5 (4) → c0 (10) |
| tai15b | 1 | 67 / 2.222 | 57 / 2.155 | −3.1% | 1, r9 (14) → c5 (14) |
| tai15b | 2 | 55 / 2.101 | 60 / 2.195 | +4.5% | 2, c3 (5) → r3 (13) |
| tai12b | 1 | 42 / 0.983 | 40 / 1.206 | +22.8% | 0, r11 (12) → c3 (12) |
| tai12b | 2 | 44 / 1.077 | 44 / 1.000 | −7.2% | 1, r11 (11) → c4 (11) |

## Two controls on tai20b at width 1

Both policies reached the same depth-4 node after fixing
`16:4,19:11,17:19,18:17`. Both offered all 16 possibilities, and the
optimal child `14:9` belongs to both lines. The first enumeration
occurred at trace record 74 under Rule 9 and 53 under Rule 11.

* We switched to Rule 11 at depth 4 only, then returned to Rule 9.
  This changes a single branch. Processed nodes dropped from 92 to 86.
  Both generated 123 trace records including nodes discarded on pop.
  The new pair of runs in each order cost 10.548 vs 10.741 CPU s on
  average (+1.8%). This is within timing variation.
* Supplying the optimum as the initial cutoff closed the depth-4 node
  before branching. Rules 9 and 11 made identical choices and both
  processed 43 nodes (one run each, 6.29 and 6.71 CPU s).

## Scope and reproduction

To expose branching within a short local budget, we adapted the tai80b
recipe identically for both arms. We used 100 cutting-plane iterations,
the matching instance's distance regions, DNN through size two, and turned
off RC and geographic packets. In calibration on tai20b with a short cut
phase, even a 20,000-visit exit RC allowance sufficed to close the root.
The 12 and 15 region lists use the repository's `gen_regions.py` with
`line:1,top:2,linegap:4:0.03`, as in the saved tai20b list. All 30
completed solves are included. Preliminary time-limited probes on tai20b
and tai25b served only to size this diagnostic. The results do not
predict timings or the best rule for tai80b.

From the repository root, check [the archive](small.json.gz) offline or
repeat all runs after building `latest/bnbdrv` with DNN support.

```bash
p=experiments/triangle_slack/tai80b/choices/small/whole.py
python3 -IB "$p"
python3 -IB "$p" --run /tmp/whole.json.gz
```

The [driver](whole.py) checks complete child counts and repeated traces
apart from timing. It independently evaluates every returned permutation
against the original directed data. The two proof-only controls use
the reference permutation for the objective check. The node totals
exclude records discarded on pop.
