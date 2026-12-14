# How much did finer reduced-cost precision buy on sko42?

**Automatic precision saved 12.79 CPU hours (5.79%) against no screen
and 8.16 hours (3.78%) against fixed precision.** The three guided
solves finished at 15,812. All three saved permutations rescore to
that value, and all three tree checks pass.

| [Run](../../infra/phase1/specs/sko42-rc-scale.spec) | CPU h | vs base | Wall h | Processed nodes | Branch records | Adjusted CPU h |
|---|---:|---:|---:|---:|---:|---:|
| [No RC](../../infra/phase1/runs/sko42-rc-scale-base/results.txt) | 220.77 | — | 5.015 | 52,973 | 1,421 | 220.77 |
| [Scale 256](../../infra/phase1/runs/sko42-rc-scale-fixed/results.txt) | 216.14 | −2.10% | 4.908 | 44,847 | 1,429 | 215.00 |
| [Automatic](../../infra/phase1/runs/sko42-rc-scale-auto/results.txt) | 207.98 | −5.79% | 4.816 | 41,446 | 1,428 | 210.60 |

All runs used d3acbce3, the same guide, an initial upper bound of
15,814, 55 slots, and the same branching and CP settings. The two
treatments enabled **only** the RC child screen after CP, with 20,000
visits per candidate on the selected line. They differ by
`cut.rc_auto_scale` alone. The [precision rule](../triangle_slack/sko49/README.md#arithmetic)
uses the actual residual matrix. No parent searches or frozen or live
probes were enabled. CPU includes the full cost of screening. Wall is
the coordinator's reported time. The node count excludes pops discarded
before processing (`P`). A branch with zero children still has a `B`
record.

There was one solve per policy on different hosts. For a sensitivity
check, the last column divides total CPU by the [relative cost of DNN
iterations at depths 3–6](arms_by_depth.py) with baseline iteration
weights. The adjustment leaves a 4.6% gain over base and 2.0% over
fixed for auto. A second check on 25,227 base/auto first-solve leaves
with the same history, cutoff and printed bounds gives a CPU ratio
of 0.985, close to the iteration factor of 0.988. Neither correction
controls for all scheduling differences.

## Why 21.76% fewer nodes saved 5.79% CPU

The first DNN solves used 115.58 hours in base and 103.04 in auto.
That accounts for 12.53 of the 12.79 hours saved using unrounded
times. The cut phase went from 67.79 to 67.08 hours and strong
branching from 36.51 to 36.44. Other work rose by 0.51 hours. The
archives do not isolate the cost of RC itself.

Match branching parents on ordered assignments, chosen line and
cutoff. Count direct children present on the left and absent on the
right, grouped by how the left run handled them. This comparison
excludes parents whose decisions changed with the incumbent. Across
all three pairings, every observed change in whether or where to
branch on a common history coincided with a different cutoff.

| Comparison | Matched parents | DNN closures absent | Cut closures absent | Branches absent | Unprocessed pops absent | Direct CPU h absent | Children added |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base to fixed | 1,327 | 7,804 | 1 | 0 | 309 | 7.23 | 0 |
| Base to auto | 1,304 | 10,795 | 0 | 1 | 309 | 10.54 | 0 |
| Fixed to auto | 1,310 | 3,062 | 0 | 1 | 0 | 3.42 | 8 |

The eight children retained only by auto at those fixed/auto parents
were DNN closures costing 31 seconds together. Finer rounding improves
the pointwise certificate but can change search order under a visit cap.
A matched parent need not have identical warm data. Direct CPU here is
the observed cost of the missing nodes, before charging the screen,
without descendants. It cannot be added to the end-to-end savings.

The one missing branch in both comparisons was `28:27` below

    22:0,12:35,5:6,40:41,7:13,39:20,2:5,24:34

The three parents reported a CP bound of 15,804.5055 against a cutoff
of 15,810.05 and branched on column 27. Base kept 34 children, fixed
kept one, and auto kept none. That last child's whole subtree cost
142.85 seconds in base and 37.27 in fixed. The large gain came from
avoiding thousands of small first solves.

## A candidate test for sko49

For the 1,303 matched base/auto parents reporting CP, group by the
**auto** parent's cutoff minus its best CP bound in objective units.
Using the auto value keeps the test observable at the proposed decision
point. The percentages below refer to the 10.54 baseline CPU hours
spent directly on the 10,796 missing processed children.

| Maximum shortfall | Parents | Processed children absent | Share of their baseline CPU |
|---:|---:|---:|---:|
| 20 | 532 | 9,169 | 85.46% |
| 30 | 763 | 10,527 | 97.49% |
| 40 | 932 | 10,764 | 99.72% |
| Any | 1,303 | 10,796 | 100% |

Beyond 40, 371 parents accounted for just 32 absent DNN leaves and
104.35 seconds of baseline CPU. That gives a rough break-even cost
of **0.28 seconds per parent** for screening there, assuming unchanged
downstream behavior. We cannot measure the net gain from skipping
these screens from this trial.

The [four earlier sko49 replays](../triangle_slack/sko49/results.csv)
found exclusions at a shortfall of 23.19 and none at 58.19, 238.30
or 258.72. These samples are too small to choose a production threshold.
Test fresh sko49 warm states from both sides of 40, including the
30–40 band. Compare no RC, automatic screening everywhere, and
automatic screening within 40. Hold the starting state and cutoff
fixed. Charge all failed checks and replay the omitted children in
the control, following any surviving branches. Use combined CPU as
the decision metric. The threshold is exploratory and specific to the
objective scale.

## Reproduction

From the repository root, use the collected data without AWS.

```sh
set -eo pipefail
for arm in base fixed auto; do
  python3 -I infra/phase1/finish.py "sko42-rc-scale-$arm" --collected
done
python3 -I experiments/sko42_ab/rc_scale.py | diff -u experiments/sko42_ab/rc_scale.txt -
python3 -I experiments/sko42_ab/arms_by_depth.py infra/phase1/runs/sko42-rc-scale-{base,fixed,auto}
```

The [audit](rc_scale.py) generates [these matched counts](rc_scale.txt).
The depth report includes unprocessed pops and uses node trace time.
The first table above uses solver counts and CPU from `results.txt`.
