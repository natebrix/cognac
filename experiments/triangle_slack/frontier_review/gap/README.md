# Where do gap limits and probe changes pay?

Use **total solver CPU** as the denominator. The [archive check](audit.txt)
prices the work exposed to these decisions. Predicting net savings also
requires knowing what the solver would do after each change.

## tai60b

At CP iteration 250 the [live run](../../../../infra/phase1/runs/tai60b-live/live.txt)
had 0 proofs in 418 attempts. The [retry run](../../../../infra/phase1/runs/tai60b-retry/live.txt)
had 0 in 348. Each attempt spent the full 200,000 visits. These trees
[overlap](../../selective/full_solve.md), so the two observations are
related. Removing this step would save 538 and 455 seconds respectively
if nothing else changed. That is about 29% of live probe time and
**0.2% of total solver CPU**. Keep the schedule fixed when comparing
retry policies. An independent timing experiment could move the probe
closer to step 500, which supplied 58 and 43 proofs.

The largest recorded final shortfall on a branching node in both runs
was 0.444% of the cutoff. That printed bound can include a parent RC
improvement. The node archive cannot establish which earlier probes
would have run with a gap limit.

## tai80b

On the [pilot](../../tai80b/), take the root and all six open children.
Child 6:1 closed during CP. Compute the relative shortfall from the
exit trace's `base`, before the parent RC search. All seven gaps exceed
1%, as do the recorded frozen and live probe gaps on those nodes.
No child was excluded. Together those checks consumed **759.69 CPU
seconds**, or 3.78% of solver CPU on those seven nodes. RC raised the
bound by about 100,000 on the root, 6:51 and 6:33. A 1% limit merits
a trial that tracks subsequent work as well as direct savings.

## Grid cases

The [sko42 precision trial](../../../sko42_ab/rc_scale.md) used only
20,000-visit child screening. At each CP branch divide the cutoff
minus the reported CP bound by the absolute cutoff. Above 0.003
there were 326 of 1,427 auto branches. Matching on ordered fixes,
cutoff and line gives 294 wide branches among 1,303 matched CP parents.
The baseline processed 10,796 direct children absent from auto. Only
three came from the matched wide parents. Those three
first-solve leaves cost 11.59 seconds combined. A saving of just
**39.4 ms per matched wide parent** would cover that observed cost.

The 99.97% retention figure describes missing processed children
in those matched records. Even there, 160 parents have different
printed CP bounds. A [two-sided screen](../grid/) may also change
which children disappear. The [sko49 estimate](../../../../infra/phase1/runs/sko49-est-261204/)
at cutoff 23,386.05 puts 1,470 of 7,014 CP branches above the same
threshold and supplies no paired screen outcomes. Test the gap limit
on warm inputs before drawing conclusions about total CPU on sko49.

## Reproduce from the repository root

```sh
d=experiments/triangle_slack/frontier_review/gap
python3 -IB "$d/audit.py" | diff -u "$d/audit.txt" -
```
