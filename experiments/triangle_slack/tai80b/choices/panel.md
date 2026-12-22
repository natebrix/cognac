# tai80b NBEST experiment

**Keep ordinary Rule 9.** The more expensive comparison did not earn back
its charge on these three parents. The cheaper alternative, widening QPB
alone, picked the least expensive observed finalist each time. The estimated
saving changes sign between the two draws. There is no production change.

## Result, December 21

The [published replay](../../../../infra/phase1/runs/tai80b-nbest/nbest.txt)
reproduces from the launch record and traces. The survey took 1,766.6 solver
CPU hours and 9 h 54 min elapsed, including all alternatives. All 711
depth-two solves and 911 depth-three draws started warm without retries.
Twelve repeated depth-two records matched the earlier survey in every
node field except CPU.

The following costs include measured depth-two work and an estimate for
**all** generated depth-three nodes. The same two draws per nontrivial
sibling set underlie each replay. No deeper work is priced.

| Policy | Rows at 6:44, 6:37, 6:56 | Search h | Extra h | Total h | Change vs stock | Sampling SE of change |
|---|---|---:|---:|---:|---:|---:|
| Stock | 9, 11, 75 | 5,532.24 | 0 | 5,532.24 | — | — |
| Budgeted DNN | 9, 9, 11 | 5,579.89 | 107.39 | 5,687.28 | +155.04 (+2.80%) | 472.64 h |
| Uncapped DNN | 9, 9, 11 | 5,579.89 | 108.39 | 5,688.28 | +156.04 (+2.82%) | 472.64 h |
| Wide QPB | 11, 11, 11 | 5,229.57 | 0.02 | 5,229.59 | −302.65 (−5.47%) | 421.11 h |

The budget cut short the last rival at `6:56`. Five more completed
probes rejected it. Even with free selection the DNN choices cost
an estimated 47.65 h more than stock. Changing the allowance alone
would have little leverage here.

At `6:56` row 11 ranked **seventh** among all free lines by final CP
marginal score. Widening let it compete. Both new policies selected it.
Against stock row 75, row 11 cost 137.49 h more using the first draw
alone and 418.60 h less using the last, before selection charges. The
[earlier two parents](rows.md) each favored row 75 over row 11 despite
QPB preferring row 11 on their tested lists. Those parents were chosen
deliberately, and their eight-line lists are unknown.

| Difference in CPU h including selection | First draw | Last draw | Both | Sampling SE |
|---|---:|---:|---:|---:|
| Budgeted DNN minus stock | +434.50 | −124.41 | +155.04 | 472.64 |
| Wide QPB minus stock | +66.67 | −671.98 | −302.65 | 421.11 |
| Budgeted DNN minus wide QPB | +367.83 | +547.57 | +457.70 | 484.46 |

Each column uses hash order within a sibling set, repeating singletons.
This is a sensitivity check on the same records. The common choice at
`6:56` cancels from the last comparison except for the probe charge.

## Why the two disagreements are interesting

At `6:44` and `6:37`, DNN chose row 9 and wide QPB chose row 11.
**Every depth-two decision that generated children under either row
chose the other row next.** This gives a natural [order experiment](order/).
Match a path with its reverse by the same three fixed assignments. Use
the full recorded lists of children, before sampling, to decide whether
a path was reachable both ways.

| Parent | Order | Nonempty branches | Generated | Reachable both ways | Drawn both ways |
|---|---|---:|---:|---:|---:|
| `6:44` | 9 then 11 | 49 | 3,677 | 2,343 | 3 |
| `6:44` | 11 then 9 | 50 | 3,677 | 2,343 | 3 |
| `6:37` | 9 then 11 | 54 | 3,973 | 2,784 | 0 |
| `6:37` | 11 then 9 | 54 | 4,019 | 2,784 | 0 |

Of 281 draws on assignments reachable both ways, 44 branched again.
Of 131 on assignments unique to one order, **zero** branched again.
Keeping the original sibling weights, the common assignments account
for 6,769.7 of 7,233.9 estimated depth-three CPU hours (93.6%) across
these four lines. Only three assignments were timed both ways. In one,
`6:44,9:19,11:68`, the first order needed cuts and the reverse closed
in the first DNN solve. The warm histories matter. The data do not
separate a systematic order effect from sampling different hard nodes.

There is a cheap clue at selection time. Match the two vectors of QPB
child bounds by free column. Mean absolute differences between rows 9
and 11 were 0.353M, 0.400M and 0.367M at the three parents, against
2.116M to 3.009M for the six other row pairs. The two rows agreed on
the depth-two outcome (DNN closure, cut closure or branch) at 234 of
237 columns. At `6:56` the two orders overlap much less. Similar
profiles could flag redundant rivals for a shortlist, but these three
parents give no reliable threshold. For another order comparison, draw
from the union of fixed assignments and time each reached history of
the same draw, counting zero where the order eliminated it earlier.

## Could reusing the probe proofs pay for selection?

As a separate check, keep the budgeted choices and charge all probes.
Credit a complete first-solve fathom on the selected row with its entire
ordinary node time (5.83 h total). A cutoff proof for a rival assignment
also covers every grandchild containing that assignment under the same
parent. For example, proving `11:j` at the parent covers all `9:i,11:j`.
Count only completed probes that actually reached the fixed cutoff.

The rival proofs cover 0, 323 and 129 generated grandchildren respectively.
Their estimated direct CPU is 32.72 h. Even granting both credits with free
propagation leaves about 116.5 h extra through depth three. This exploratory
calculation holds the tree fixed and omits any savings from continuing open
probe states. The solver does not propagate these rival proofs here.

Reproduce the additional checks with
`python3 -IB experiments/triangle_slack/tai80b/choices/panel_order.py`.

## Original design question

**Can a second look recover its own CPU cost?** Compare the original
Rule 9 choice with the [two-stage policy](shortlist.md) by replaying
line selection on paid child observations. Use ordinary solver decisions
below each line. This is a private survey with overlapping partitions.
The original solve remains separate.

## Launch from the repository root

```bash
git switch research/triangle-slack &&
git pull --ff-only origin research/triangle-slack &&
aws sso login &&
python3 -B experiments/triangle_slack/tai80b/choices/panel.py --launch
```

Keep `tai80b-frontier` idle. The script reads its three parent references
and about 33 KB per saved matrix, prints the finalists, then calls
`start.sh` with the [spec](../../../../infra/phase1/specs/tai80b-nbest.spec).
The normal launch confirmation applies. The launch record includes
`panel.json` with the rankings and a digest of the QPB archive.
Use `--dry-run` in place of `--launch` for the read-only preflight and
launch preview. The laptop needs the usual AWS tools and no solver build.
Once the launch record is pushed, AWS handles the work independently.

One fleet requests ten r7a.12xlarge Spot workers (480 vCPUs, 240 solver
slots) and an on-demand r7a.2xlarge coordinator with two slots. The
scheduled shutdown is 24 hours after launch. There are 705–711 unique
depth-two decisions and at most 1,422 depth-three decisions. The earlier
two-row study measured 604 CPU h for 316 plus 308 decisions. The new
study has more alternatives and deliberately hard parents. Allow roughly
1,500–2,500 solver CPU h for planning, with substantial uncertainty from
the cost of the rival lines. The **selection budget** below applies to
replay only. The fleet evaluates all three finalists to measure alternatives.

## Collect and publish

```bash
git pull --ff-only origin research/triangle-slack &&
aws sso login &&
python3 -B experiments/triangle_slack/tai80b/choices/panel.py --collect --push
```

If collection succeeded but the push failed, use `--collected --push`
after updating the branch. The checker withholds estimates and publication
on incomplete coverage. Use the experiment script for the paired report.
The general collector alone does not produce it.

## Fixed design

1. From the [previous survey](../../../../infra/phase1/runs/tai80b-depth2/sample.json),
   retain parents with gap at least 10M, all 79 children pending and no
   participation in the [two-row comparison](rows.md). In each recorded
   row group take the smallest SHA-256 of `tai80b-nbest:<parent>`. The
   three parents are `6:44` (r9), `6:37` (r11), `6:56` (r75). This is a
   targeted test of the high-cost regime. It cannot evaluate the gate
   on cheaper nodes.
2. Protect the actual recorded line. Include the highest-ranked free
   row and column by sum of squared marginals and fill to eight by that
   score, removing duplicates. Break ties by row before column then
   increasing index. We can recover the **final** cut-phase marginals
   from the stored warm state. The ordinary recipe used first DNN
   marginals. Retaining the recorded choice preserves the baseline.
3. Rank those eight by Rule 9 QPB lookahead. Keep the recorded choice
   and the two highest scoring other lines, breaking ties by shortlist
   order. [QPB replay](panel_qpb.py) uses the earlier FW reconstruction
   and 25 lookahead steps. All 158 lines per parent were precomputed so
   the laptop needs no native build. Only the eight nominated lines
   participate. The preflight fixes the three finalists per parent
   before the child work starts.
4. [Reuse the frozen parent](../../../../coord/row_sample.py) and the
   original recipe with fixed incumbent 818,415,044, no guide. As in
   the earlier survey, skip parent screens and reset each child prediction
   to the inherited bound. Bound every free assignment on the three
   lines. A row and column share their intersection and the same follow-up
   observations. At each branching child draw the two lowest SHA-256
   values of `20261221:<ordered path>` without replacement, or take
   the only child. Stop each draw after its normal decision.
5. [Replay](panel_cost.py) first scores the original line. Try rivals
   in QPB order, evaluating known intersections first, then lowest
   child QPB first. Use the ordinary first DNN lower bound capped below
   by the inherited bound, the existing automatic score with epsilon
   0.10 and its exact early rejection rule. A tie keeps the leader.
   Selection has no access to child cut outcomes or descendant costs.
   Ordinary warm first solves have variable lengths. This tests the
   decision rule before integrating it with native strong branching.

## Cost and decision

The [earlier work model](shortlist.md) assigns 852.6 CPU h to this
band and 32.29 CPU h to two full 110-step lines. Allow **42.63 CPU h**
per parent (5%). Charge the eight-line QPB cell loop once per distinct
assignment, including cells already available in the baseline. These
CPU seconds were measured on the replay host, excluding shared setup.
Check that the remainder can buy two expected lines. Charge every
examined first DNN solve once more on top of search CPU, with no reuse
credit against search. If a probe would exhaust the allowance, charge
the entire remaining budget and discard its result. Keep the best
complete line, or the original if no comparison finished.

The primary result is **budgeted CPU minus ordinary CPU**, summed across
the three parents, with each parent also shown separately. Negative
favors the policy. Count unchanged decisions and their overhead. For
each line add measured depth-two CPU to the sum of each survivor's
child count times its sampled mean CPU. Use the [finite-population
sampling variance](rows.md) only on assignments that differ between
lines. Identical assignments cancel. Standard errors omit variation
between parents and timing noise. Report uncapped selection and the
wide QPB winner separately. The cheapest measured finalist is an
optimistic diagnostic. There is no estimate of work below depth three.

Treat a saving as promising if it survives all selection charges and
exceeds the sampling noise. Check the individual switches before
generalizing. More ambitious deployment would need to account for the
serial delay of strong branching inside a worker.

## Reproduce locally

```bash
p=experiments/triangle_slack/tai80b/choices
python3 -IB "$p/panel_qpb.py"
python3 -IB "$p/test_panel.py"
python3 -IB "$p/test_panel_cost.py"
# After publication
python3 -IB "$p/panel.py" --report infra/phase1/runs/tai80b-nbest
```

The existing row and level integration tests require a DNN solver.
`panel_qpb.py --build` regenerates the archive with new host timings.
Keep the committed archive for a published experiment.
