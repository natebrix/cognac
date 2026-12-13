# One search at frozen exit

**The probe closed eight of 18 eligible tai60b children.** Four more
closed normally without a probe. All attempts together cost 15.33 CPU
seconds. The five proofs timed with CP enabled avoided 495.41 seconds
of CP. We assign no savings to the other three proofs. These were
selected frontiers, including a group chosen for historical CP work.

Set `cut.rc_frozen_nodes = 100000` in a fresh copy of the recipe to
ask once for the final integer target, after ordinary frozen stopping
checks and before retries or CP. The [option](../../../../RUNNING.md)
defaults to zero. The [earlier study](../large/) suggested this budget.
We kept it fixed here, without a gap threshold or a 20,000-visit first
attempt. The solver uses the last R-step multiplier even when the best
scalar was recorded at an earlier step.

## Which children reached the test?

All tai60b parents used the [RC policy](../../../../infra/phase1/recipes/tai60b_rc.par)
with 5 million parent visits, 20,000 per candidate child and an upper
bound of 608,215,055. The cutoff was 608,215,054.05. We measured two
different samples. The unit of comparison is a single warm child.

* **46 free.** In the [December 5 archive](../../../../infra/phase1/runs/tai60b-261205/),
  group the depth-13 branches by their first three fixes. Take the
  lexicographically last history as text in each group. All four
  [parents](parents.csv) diverge from the published solution. Start
  each cold with those fixes and run the full node at `f1a58358`.
  The four screens retained 4, 3, 1 and 4 of 47 children respectively.
  Test [all 12 survivors](held.csv) with their actual warm starts.
  These parents lack the state of their ancestors.
* **57 free.** From the saved [root and ancestor solves](../../../triangle_slack/tai60b/)
  use the frontiers at `44:58,43:45` and `44:45,43:58`. Both paths are
  present in the previous checkpoints, including their predictions.
  Exclude the six children per parent used in the previous study.
  For each parent take the first two new children in stack order
  (`1:0`, `1:1`) and all remaining children that the historical run
  fathomed with cuts (`1:35`, `1:36`, `1:55`). These [ten cases](roots.csv)
  share a root. The second stratum deliberately favors possible CP
  savings. Neither stratum estimates a tree-wide hit rate.

For each pair we copy the same one-node checkpoint with its original
fixing history, prediction, fp32 Y and Z, and cut pool. Both arms use
`cut.zone = 0` to omit CP and stop at this depth. Only the treatment
enables the test. We alternate submission order. The scripts check
the source policy hash, the explicit changes, warm start, retained and
dropped cuts, iterations, and primal value. A natural close must skip
the probe. A miss must retain the ordinary status and bound at trace
precision. A proof must close the node at 608,215,055. In the tables,
`cpu` is the check alone and is included in `probe_solve_s`.

## All survivors at 46 free

Four of 12 children closed, across three of the four parents. All
eight misses exhausted 100,000 visits. The probes together took
7.010 CPU seconds, including 5.374 on misses, against 364.83 seconds
for the 12 ordinary frozen solves. This compares components of work.
The sum of the paired first-solve clocks was 370.80 seconds with probes.

| Parent | Child | Frozen gap | Fresh GL minus frozen best | Proof visits |
|---|---|---:|---:|---:|
| 58_39 | 3:49 | 111,084 | 0 | 17 |
| 45_33 | 13:55 | 111,716 | 0 | 39 |
| 45_39 | 3:49 | 128,528 | −83,154 | 7 |
| 58_39 | 3:57 | 173,228 | 0 | 97 |

Gaps are the cutoff minus the ordinary frozen result. Both scalar
columns are rounded to the nearest objective unit. These were the
four smallest gaps. The closest miss was 386,324 away. A rule
requiring fresh scalar improvement would miss all four proofs.
The observed separation is specific to this sample. We did not set
a gap threshold from these data.

## Two paths from the root at 57 free

The first two children in saved order closed ordinarily in both
frontiers. All six historical CP cases stayed open through the
frozen solve. The six tests cost 8.317 CPU seconds in total.

| Parent | Child | Frozen gap | Exit iteration | Visits | Proof |
|---|---|---:|---:|---:|---|
| A | 1:35 | 149,073 | 150 | 56 | Yes |
| A | 1:36 | 143,115 | 150 | 164 | Yes |
| A | 1:55 | 741,124 | 110 | 100,000 | No |
| B | 1:35 | 175,894 | 150 | 84 | Yes |
| B | 1:36 | 240,130 | 110 | 6,410 | Yes |
| B | 1:55 | 792,797 | 110 | 100,000 | No |

The ordering by gap also separated the eight proofs from the ten
misses across both new samples. Including the [earlier 39 eligible
exits](../large/) gives 57 checks, nine proofs, a largest successful
gap of 277,399 and a smallest unsuccessful one of 386,324. A relative
gap of 0.05% of the incumbent falls between them. That observation
is retrospective. A future run could record how often such a rule
would skip a proof while still probing every eligible exit. This
would test the rule without changing the search.

## Timed continuations

We restored `cut.zone = 1` and [ran the entire node](direct.csv) from
each of the four successful checkpoints at 46 free and the first new
proof at 57 free. Each pair used the same production build at
`b921aa8b`. Every control closed with CP. Every treatment reproduced
the earlier visit count and returned 608,215,055 before CP.

| Parent and child | CP iterations avoided | CP CPU s avoided | Node CPU s, off | Node CPU s, on |
|---|---:|---:|---:|---:|
| 45_33, 13:55 | 200 | 60.54 | 89.70 | 29.22 |
| 45_39, 3:49 | 280 | 88.25 | 118.54 | 31.44 |
| 58_39, 3:49 | 193 | 59.03 | 87.98 | 28.89 |
| 58_39, 3:57 | 326 | 102.88 | 132.38 | 29.70 |
| **All proofs at 46 free** | **999** | **310.70** | **428.61** | **119.25** |
| A, 1:35 at 57 free | 170 | 184.71 | 327.90 | 147.32 |

The 46-free component comparison is 310.70 seconds of CP avoided less
7.01 seconds for **all** 12 attempts, or 303.69 CPU seconds saved. As a
cross-check, the measured whole-node difference for the four hits,
less the 5.37 seconds of probe time on misses, gives 303.99 seconds.
The two comparisons use separate trials. The ordinary frozen solve
varies slightly in time. Neither comparison counts descendants or
estimates an end-to-end percentage.

Across both new samples the five timed cases avoided 1,169 CP iterations.
The corresponding component comparison is 495.41 less 15.33, or
480.08 CPU seconds. It includes the cost of all ten misses (8.82 seconds)
and all eight hits. At 57 free only A's `1:35` continuation was timed.
The cases share the same cutoff and the siblings have common parents,
so extrapolating this result to a full solve would be premature.

## Rechecking the known proof

As a positive control, we repeated [the original 50-free comparison](../large/)
on the saved `13:23` input, this time with the same production binary in
both arms. The control closed with 460 CP iterations (244.01 CPU
seconds). The treatment took 47,503 visits and 0.648 seconds for the
test and closed before CP. Total node CPU was 293.57 versus 49.35
seconds. This case helped choose the budget. It is excluded from the
new sample.

## Can the proof disappear?

We repeated the [earlier diagnostic](../large/detail.patch) on
`44:58,43:45,1:35`. The [trace](a35.txt) compares a million visits
with pair costs and 100,000 visits after zeroing only the pair costs.
The earlier diagnostic lacks the new conservative assembly deduction.
At exit this changes fresh GL by 0.023 objective units. The paired
search still takes exactly 56 visits, with no leaf evaluations.
Without pairs it evaluates 20,437 leaves and hits the limit.

| Frozen step | Fresh GL, nearest unit | Fewest affordable choices on outer cost alone | Visits with pairs | Proof |
|---:|---:|---:|---:|---|
| 120 | 608,065,981 | 2 | 36 | Yes |
| 130 | 607,054,405 | 49 | 1,000,000 | No |
| 140 | 607,900,673 | 33 | 5,038 | Yes |
| 150 | 608,059,738 | 2 | 56 | Yes |

The 130-step miss gives no new bound. The experiment continued past
the proof at 120 to observe later states. A solver acting on that proof
would have stopped. This selected trajectory is useful for studying
timing, but it cannot select an earlier checkpoint for other children.

## Full tai25b solves

All [four runs](tai25b.csv) started at 344,355,647 and proved
344,355,646. We checked the saved permutations against the original
objective and the completed trees with `tools/tree_check.py`.

| Post-CP search | Frozen visits allowed | Probes | Proofs | Nodes | CP calls | CPU s |
|---|---:|---:|---:|---:|---:|---:|
| Enabled | 0 | 0 | 0 | 1 | 1 | 31.61 |
| Enabled | 100,000 | 0 | 0 | 1 | 1 | 32.03 |
| Disabled | 0 | 0 | 0 | 226 | 23 | 202.14 |
| Disabled | 100,000 | 22 | 1 | 202 | 22 | 170.66 |

With post-CP search enabled, the cold root closed before there was
any opportunity to use the new check. Without it, the 22 attempts
cost 0.182 CPU seconds in total. The proof at `18:1` used 1,667
visits after the incumbent had improved to 344,355,646. The control
branched there on row 15 and processed 24 children. Those 25 nodes
took 29.82 CPU seconds together, versus 1.82 for the single node with
the probe. Both longer runs discarded another 27 nodes on pop, which
the solver omits from its node counts.

## Full tai60b comparison

The [new spec](../../../../infra/phase1/specs/tai60b-frozen.spec) matches
`tai60b-rc` on the guide-free incumbent, unit budgets, tracing and
260 slots. In the [recipe](../../../../infra/phase1/recipes/tai60b_frozen.par)
the only policy change is `cut.rc_frozen_nodes = 100000`. The solver
tests every eligible exit. No gap filter is active. The launch command
prompts before starting billable infrastructure.

```sh
infra/phase1/start.sh --spec infra/phase1/specs/tai60b-frozen.spec
```

After the solve, the following command collects the records, compares
with the local RC baseline and pushes the checked results.

```sh
infra/phase1/finish.py tai60b-frozen --against tai60b-rc --push
```

The helper saves a compact `frozen.txt` report with the run. To read it
directly from an export, run

```sh
python3 -I experiments/admm_loop/early_rc/validation/gap_report.py \
  infra/phase1/exports/tai60b-frozen/dnn.txt.gz
```

The [report](gap_report.py) asks how many observed proofs a rule would
lose by skipping probes when the ordinary frozen gap exceeds 0.05% of
the absolute incoming cutoff. It counts probe CPU that would be skipped.
It cannot measure the extra CP work and possible descendants of a lost
proof. The original `tai60b-rc` run predates this instrumentation.

## Reproduce

Use a DNN build of `latest/bnbdrv` and run from the repository root.
The scripts restrict BLAS to one thread. The results here used Linux
with other local jobs active. Timings are single observations. Different
BLAS builds may change the frontiers or visit counts. The large cases
need about 2 GB of memory per active solve.

```sh
make solver
d=experiments/admm_loop/early_rc/validation
s=latest/bnbdrv
out=$(mktemp -d)
python3 -I "$d/solve25.py" "$s" "$out/small"
python3 -I "$d/held.py" "$s" "$out/held" --jobs 2
r=experiments/triangle_slack/tai60b/replay.py
python3 -I "$r" "$s" "$out/ancestors" root
python3 -I "$r" "$s" "$out/ancestors" ancestors --jobs 2
python3 -I "$d/roots.py" "$s" "$out/ancestors" "$out/roots" --jobs 2
```

The two frontier scripts can also recheck completed runs with
`--collect`. For the cold parents, `--source DIR` reuses saved parents.
The recorded ancestors predate the CP probe and the cold parents predate
the frozen probe. The reader accepts the previous policy hashes only
with those missing settings at their original defaults. The scripts use
`--allow-settings-change` on disposable, isolated one-node copies only.
Keep the same solver and policy throughout a live run, including resumes.

To repeat the complete-node comparisons, use the same saved children
when they exist and produce a proof. The last checkpoint comes from
the separate [large-node reproduction](../large/#reproduction).

```sh
python3 -I "$d/direct.py" "$s" "$out/timed" \
  "$out/held/pairs/45_33_13_55.state" \
  "$out/held/pairs/45_39_3_49.state" \
  "$out/held/pairs/58_39_3_49.state" \
  "$out/held/pairs/58_39_3_57.state" "$out/roots/a35.state"
python3 -I "$d/../large/run.py" "$out/large" --groups 50 --jobs 2
python3 -I "$d/direct.py" "$s" "$out/known" "$out/large/50.13:23.state"
```

To reproduce the diagnostic, use the same build routine as in the
earlier study. Keep the old binary separate from live checkpoints.

```sh
python3 -I -c 'import sys, pathlib
sys.path.insert(0, sys.argv[1])
from run import build
build(pathlib.Path(sys.argv[2]), "detail")' "$d/../large" "$out"
(
  cd latest
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PAIRED_FROZEN=1 \
    "$out/detail/latest/bnbdrv" -p ../infra/phase1/recipes/tai60b_rc.par \
    --allow-settings-change -r "$out/roots/a35.state" -d 3 ../qaplib/tai60b.dat \
    > "$out/detail.log"
)
grep -E '^(input m=|probe |detail |arm |paired )' "$out/detail.log"
```
