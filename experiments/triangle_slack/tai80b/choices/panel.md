# tai80b NBEST experiment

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
