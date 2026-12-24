# Can we finish tai80b in a week?

The decision is about **remaining solver CPU** if we resume the original
`tai80b-hyper-frontier`. Its root, 80 children and 700 grandchildren
already cost about 912.2 CPU hours. The
[depth-two survey](../../../infra/phase1/runs/tai80b-hyper-depth2/depth2.txt)
puts the unfinished part of depth two at 3,211.2 CPU hours and estimates
60,397 depth-three nodes. What can we afford per depth-three node,
including its entire subtree?

| Concurrent solver slots | Fraction delivering useful CPU | One week, CPU h | Minutes per subtree |
|---:|---:|---:|---:|
| 242 | 75% | 30,492 | 27.1 |
| 242 | 90% | 36,590 | 33.2 |
| 242 | 100% | 40,656 | 37.2 |
| 500 | 100% | 84,000 | 80.3 |

Ten r7a.12xlarge workers use 480 Spot vCPUs. The memory allowance for
tai80b gives 24 solver slots per host plus two slots on the on-demand
coordinator. The [branching panel](choices/panel.md) delivered about 178
CPU hours per elapsed hour with that fleet. The 75% scenario assumes
181.5. A much longer run may use the fleet differently. Boot, Spot
losses, transfers, queues and the last few expensive nodes all matter.

## Run the survey once

Leave both earlier runs in the store and the original fleet idle. The
[new run](../../../infra/phase1/specs/tai80b-hyper-tail.spec) reads those
records without resuming either run. It uses the same solver settings,
initial upper bound 818,415,044 and no guide. No sampled incumbent is
broadcast. The 18-hour limit includes startup. At most 180 Spot
instance-hours and 18 coordinator instance-hours are planned, plus
storage and requests. The limit is independent of the answer to the
one-week question. No full solve starts automatically.

```bash
cd "$HOME/dev/cognac-tai-hyper" &&
[ "$(git branch --show-current)" = research/tai-hyper ] &&
git pull --ff-only origin research/tai-hyper &&
aws sso login &&
infra/phase1/start.sh --spec infra/phase1/specs/tai80b-hyper-tail.spec
```

Check progress from the same checkout. The denominator grows as new
children enter the sample. A shutdown before completion leaves a
resumable survey, and the reporter withholds the estimate.

```bash
run=tai80b-hyper-tail
d=infra/phase1/runs/$run
python3 -m coord.qapctl readout "$run" \
  --backend "aws:$(cat "$d/bucket.txt")?region=$(cat "$d/region.txt")"
```

Collect and publish the checked records from the same branch.

```bash
cd "$HOME/dev/cognac-tai-hyper" &&
[ "$(git branch --show-current)" = research/tai-hyper ] &&
git pull --ff-only origin research/tai-hyper &&
aws sso login &&
python3 -I experiments/triangle_slack/tai80b/tail.py --collect --push
```

For a local retry after a completed collect use `--collected --push`.
For the published data give the script just the path
`infra/phase1/runs/tai80b-hyper-tail`.

## Sampling and checks

1. For the 147 positive child counts among the 700 original depth-two
   decisions, draw up to two children each from the 9,653 warm inputs.
   That gives 288 direct observations at depth three.
2. The other 3,599 depth-two nodes were sampled up to four per parent
   with seed 20261220. Keep all 220 original decisions, including the
   173 with no children. Replay just the 47 positive ones to regenerate
   their warm states. The previous run discarded these states. Draw up
   to twelve children per replay for 534 more observations at depth three.
   The larger sample here reflects how many other nodes each replay
   represents. Count the original CPU once in the solve, charge replay
   CPU only to this experiment.
3. At each sampled branch draw up to eight children at depth four, six
   at five, four at six and two at each later depth until closure. For
   each sibling group take the lowest hashes of the seed 20261224 and
   ordered path. This gives a reproducible uniform sample without
   replacement under the random-ranking assumption. No path is cut off
   for being slow. A Spot interruption can require repeating a node.
4. The coordinator reconstructs the original draw and checks the source
   ledger. The reporter checks the sampled edges against the complete
   eligible child lists, verifies the replays' branching lines and counts,
   reconciles the node and DNN traces and reproduces the earlier
   depth-two estimates before publishing.

At each split of size N with n sampled children, multiply the sum of
the n subtree estimates by N/n, then add the measured parent CPU. The
estimated variance at this split is N(N−n)/n times the sample variance
of those subtree estimates, plus N/n times the sum of their estimated
variances. The first term already includes variation from sampling
deeper levels. Use zero for the first term at a census. Apply the same
calculation to each earlier depth-two draw, including its zero-child
observations. Add the costs and variances of independent groups. The
known prefix contributes no sampling variance in its own CPU.

The report gives the mean cost of a depth-three subtree, the largest
weighted contributions and a stress test at two sampling standard errors
above the estimate. Inspect depths with very few observations and check
how much depends on the largest draws. A sample can miss rare large
subtrees. Changes to the incumbent, hardware or warm state can also
move the actual tree. The stress test has no guaranteed coverage.
Only a complete solve can certify the result.

Local checks use `python3 -IB experiments/triangle_slack/tai80b/test_tail.py`
and, with a built solver, `python3 -B tests/tail_sample_test.py`.
