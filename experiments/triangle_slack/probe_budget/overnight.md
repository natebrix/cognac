# Measuring proofs beyond 200,000 visits

**Completed December 15.** See the [results](overnight_results.md).
The historical launch and collection commands below document the original
plan. The live grid export failed tree accounting. Keep its
[separate audit](coverage/) with the timed results.

**Primary run** · [tai60b-probe2m](../../../infra/phase1/specs/tai60b-probe2m.spec)
keeps the [p36](../selective/threshold/p36.md) solver settings except
for the live CP limit, from 200,000 to 2,000,000 visits per check.
This covers the proposed 1M ceiling and another doubling. It gives
the same opportunity to a weak certificate as a strong one so we can
test which opportunities we could safely afford to skip. The limit is
an experiment. The child retry stays at 36% with no count ceiling.

The control used 60.10 solver CPU hours including 1,439 seconds on
live misses. If those misses cost ten times as much and everything
else stayed equal, we would spend another 3.60 CPU hours. This rough
scale includes setup and ignores variation in the cost per visit.
Measure the **whole solve** first, then wall time. Count earlier proofs,
new proofs, and CPU on unsuccessful searches separately. The control
finished in 4h50 from initialization.

**Optional independent grid test** · [sko42-rc-probe](../../../infra/phase1/specs/sko42-rc-probe.spec)
runs three complete guided solves. All use automatic scaling and
20,000 visits per child. Compare the two-sided first pass (both) to
the original first pass (auto), then the 2M live checks (live) to the
same two-sided policy with live checks off (both). This includes
the comparison in sko42-rc-screen. Avoid launching both specs.
The earlier auto solve took 208 CPU hours and 4h49 coordinator wall.
Budget for three paid solves, each with its own coordinator.

## Launch from the repository root

The two launches may overlap. Run the commands sequentially in one
checkout so each launcher can push its record. The jobs run in AWS.
The first requests 256 Spot vCPUs and one 8-vCPU on-demand coordinator.
The optional second adds 144 Spot vCPUs and three 8-vCPU on-demand
coordinators. Together that is 400 Spot and 32 on-demand vCPUs before
other usage. Each coordinator has a 12-hour limit. Check the launch
summary for available capacity. Each spec asks for confirmation.

```bash
git switch research/triangle-slack &&
git pull --ff-only origin research/triangle-slack &&
infra/phase1/start.sh --spec infra/phase1/specs/tai60b-probe2m.spec
```

Optional grid comparison after the first launcher returns

```bash
infra/phase1/start.sh --spec infra/phase1/specs/sko42-rc-probe.spec
```

## Collect complete solves and push

```bash
git pull --ff-only origin research/triangle-slack &&
infra/phase1/finish.py tai60b-probe2m --against tai60b-p36 --push
```

If the grid comparison also ran, collect after all three finish

```bash
git pull --ff-only origin research/triangle-slack &&
infra/phase1/finish.py sko42-rc-probe-auto --push &&
infra/phase1/finish.py sko42-rc-probe-both --against sko42-rc-probe-auto --push &&
infra/phase1/finish.py sko42-rc-probe-live --against sko42-rc-probe-both --push
```

## What the traces can answer

On a given certificate the direct search follows the same prefix
until it exhausts the allowance or proves the result. A completed
proof using more than 200,000 visits directly shows where the short
budget would fail. An unfinished search at 2M remains censored.
A new early proof removes later observations. Never assume what
those missing checks would have done. Match paths, cutoff and
certificate diagnostics to the control before attributing changes.

On the extended proofs compare the running relative CP gap, fresh GL
gap, and change in GL gap within siblings at the same check. Report
coverage and probe CPU across **all** misses too. Keep sko42 separate
as a transfer check. Earlier proofs can avoid CP iterations, parent
search and whole subtrees. A higher proof count alone is insufficient
to adopt a new policy.
