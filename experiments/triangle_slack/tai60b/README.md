# Testing two-level reduced costs near the top of tai60b

The production solver now accepts up to **60 free assignments**.
It still checks reduced costs (RC) only at the end of an open CP phase.
Both visit budgets default to zero. The early checks described here
are confined to a separate experiment binary.

## Main result from the root

Starting at the root reproduced all 12 archived depth-three branching
lines. Every requested prefix was a real survivor in this replay.
Pre-RC bounds at depth three were within 4,391 of the archived CP
bounds. The checkpointed replay uses the current solver and machine,
so it does not reproduce every floating-point iterate of December 5.

| Branches at 57 free | Children excluded | Children kept | Historical CPU h below | Historical CPU h excluded |
|---|---:|---:|---:|---:|
| A33 and B33 | 75 | 39 | 958.03 | 0.65 |
| Other ten | 447 | 123 | 112.96 | 7.43 |
| All twelve | 522 | 162 | 1,071.00 | 8.08 |

**All 522 exclusions were leaves in the archived tree.** The screen
removed 76.3% of the children but only 0.75% of the historical CPU
below those lines. Even leaves were expensive to bound. The 8.08
historical hours averaged about 56 seconds per leaf. Across the twelve
replays the final RC searches and setup cost 153 CPU seconds locally.
Those figures come from different runs and hosts. Only a full run can
measure the net change including later RC attempts.

The node bounds rose by approximately 250,000 to 350,000. All twelve
nodes stayed open after five million visits each. On both heavy branches
the row-6 assignments to 24 and 59 survived. Their four subtrees accounted
for 832.18 historical CPU hours. B33 with `6:24` contains the published
optimum, which a correct screen must preserve at the starting cutoff.
None of the 36 intermediate probes closed its node. Their total cost was
51.84 CPU seconds (0.34% of the 15,460 seconds including diagnostics).

For the full solve, use the production check at CP exit. Compare total
CPU and nodes against [tai60b-261205](../../../infra/phase1/runs/tai60b-261205/readout.md),
especially at depths 5–12. A periodic early handoff is a separate
experiment. See the successful small cases and the missed probes below.

[Ancestors](from_root/ancestors.csv) · [Depth-three nodes](from_root/depth3.csv) ·
[All 684 children](from_root/children.csv) · [All 36 checks](from_root/probes.csv)

## How an early handoff works

At any fully certified iterate the ordinary bound is a scalar.
The certificate also limits how much a competitive permutation can
spend on individual assignments and pairs of assignments. For
the [integer decomposition](../production/README.md#what-the-solver-proves),
an integer solution cheaper than target `K` needs

    sum of selected outer and pair costs <= 256 (K - 1 - b) - G.

Even with a visible gap, there can be few permutations in that budget.
A short exact search may finish the proof while the continuous relaxation
is still improving. We can measure the trade by asking how much CP work
remains after the first successful search and charging for every probe
through that success. A miss is an expense even when the final RC check
subsequently proves the node.

The [observation patch](observe.patch) samples regular CP checks at
multiples of 250 iterations **after** the ordinary stopping tests.
It obtains a fresh certificate for the current multiplier, cut weights,
semidefinite penalty and rounding margin. The certified running best
can choose the first target. We never combine its scalar value with
reduced costs from a different iterate. The probe has a shared 50,000
visit allowance across the regular stages. CP keeps its own bound,
stopping history, extrapolation state and Cholesky shift history.

* In the observational run, let CP finish even when a probe succeeds.
  This measures the rest of that solve and tests whether probes affect
  its exit. The logged `cp` field is the running certified best in CP.
  With lazy checks it can lag the current iterate.
* In the early pilot, hand over on a proof above the cutoff or an exact
  local minimum with a witness. The probe itself has no authority to
  prune. Repeat the ordinary exit certification and production search,
  including full-instance verification of an improving permutation.
  This deliberately pays twice on a hit. On a miss, continue CP.
* Only screen children once the solver has selected the actual line.
  Probes never choose that line. The extra archived-line test below is
  for measurement only.

## Early handoff pilot

These are the same three [laptop cases](../production/README.md#laptop-check).
The control is the production binary with final RC enabled. Each entry
is a single run in CPU seconds, one OpenBLAS thread on Linux, with other
jobs active. Iteration counts are more portable than these timings.

| Case | Control | Observe only | Early handoff | CP iterations | Probe CPU to first hit¹ |
|---|---:|---:|---:|---:|---:|
| tai25b, full root | 35.43 | 36.03 | 21.55 | 2,000 → 1,250 | 0.219 |
| tai50b, 20 free | 41.25 | 37.95 | 4.10 | 2,400 → 250 | 0.009 |
| tai60b, 21 free | 18.13 | 18.14 | 4.05 | 1,000 → 250 | 0.014 |

¹ Measured inside the observation run, from recertification through
the search, including earlier misses. The early run also pays for
the second certification, search and any witness verification.

At the tai25b root four probes exhausted their budgets. At 1,250
iterations the ordinary CP exit bound was 343,445,755.01. The search
already found and proved 344,355,646. For tai50b the early handoff
gave 458,729,339.40 and the search verified 458,821,517. For tai60b
it proved no improvement at the initial cutoff. All three controls
and observation runs agreed on the final pre-RC bound, RC bound,
search visits and leaf count. These cases were selected because
they had successful final proofs. They give no estimate of the
success rate in a full tree.

[Pilot table](pilot.csv) · [All observational checks](pilot_probes.csv)

## Warm depth-three protocol

The [December 5 trace](../../../infra/phase1/runs/tai60b-261205/nodes.txt.gz)
has exactly twelve branched depth-three nodes. Take them all. They share
two parents, A with fixes `44:58,43:45` and B with `44:45,43:58`.
The column after the letter denotes the third fix, on row 1, using
zero-based indices. A33 and B33 have the heaviest descendant trees.

The archive has bounds and decisions but no warm matrices. Rebuild
each depth-two parent cold with `-F` and the production CP settings.
Keep RC off at that parent so both replays have access to the same
children even if RC could rule out a path earlier. Transfer its
Frank–Wolfe point, fp32 DNN state and cut pool via ordinary worker
checkpoints. If a regenerated parent chooses a different line, attach
the requested fix to the common parent state and discard the unrelated
child prediction. Each child starts independently at 608,215,055,
without a guide, and stops at depth three. The comparison uses its
own incoming bound. Rebuilding from the immediate parent can change
the bound and line from the historical full-ancestry run.

Measure the production node search with 5,000,000 visits and the actual
branching line with 20,000 visits per child. Also test each historical
row at the initial cutoff independently, even if the parent closes.
Each archived child carries its own CPU plus that of all descendants.
Count that weight once when the separate screen rules it out. Historical
CPU is a description of the excluded paths, never a prediction of the
speedup. The parent and forced-line figures overlap. The node clock
includes the shadow probes and independent line test, which are also
reported separately. A full solve would omit these diagnostics.

### Immediate-parent results

The two regenerated parents branched on column 3. The archive used row
1. Both fresh parent bounds were about 2.3 million below their historical
values. At depth three the difference persisted, even with the inherited
state and cut pool. Only three of the twelve natural lines matched the
archive. All twelve searches exhausted their five million visits. They
raised the node bounds by 350,000 to 400,001 and none closed its node.

* On the natural lines RC left 356 children. On the archived lines
  the separate screen excluded 197 of 684. Those 197 paths accounted
  for only 1.96 of the 1,071.0 historical CPU hours under these nodes.
* At A33 and B33 both line choices were row 6. Together the tests
  excluded 37 of 114 children and 0.27 of 958.03 historical CPU hours.
  The expensive assignments on that row survived.
* All 36 early checks missed. Their total measured cost was 52.86 CPU
  seconds across 16,362 node CPU seconds including diagnostics. The
  final node and natural line searches took 202.37 CPU seconds.

[Nodes](immediate/depth3.csv) · [Historical rows](immediate/children.csv) ·
[Intermediate certificates](immediate/probes.csv)

## Reproduction

From the repository root, use the normal accelerated build as described
in [RUNNING.md](../../../RUNNING.md). The second build copies sources
into a fresh temporary directory and applies only the diagnostic patch.
Use fresh output paths. Assertions must be enabled.

```sh
make
d=experiments/triangle_slack/tai60b
out=$(mktemp -d)
"$d/build.sh" "$out/work" -j2
solver=$out/work/latest/bnbdrv

python3 -B experiments/triangle_slack/production/smoke.py "$out/control" --arm rc
python3 -B "$d/replay.py" "$solver" "$out" pilot
python3 -B "$d/replay.py" "$solver" "$out" early
python3 -B "$d/report.py" "$out" "$out/report" pilot

python3 -B "$d/replay.py" "$solver" "$out" parents --jobs 2
python3 -B "$d/replay.py" "$solver" "$out" nodes --jobs 4
python3 -B "$d/report.py" "$out" "$out/report" all
```

To run just the two heaviest paths use `heavy` in place of `nodes`
and `heavy` in place of `all` in the last two commands. Run `others`
afterwards for the remaining ten, then regenerate the report with
`all`. The node phase runs one process per job. Allow several GiB
per process and keep the two parent warm directories beside the states.

## Rebuilding from the root

The second replay pays for the production root and both paths down to
depth two. Use the unpatched solver for these five nodes. After each
level, read just the requested children from the normal checkpoints.
Only the twelve depth-three tests use the observation binary. The
ancestry report checks that each ancestor on the QAPLIB path preserves
the correct next assignment. `on_path` in the tables marks whether the
solver retained this prefix all the way from the root. A replay with
`on_path=0` is a measurement of an alternative path. A changed branch
line or an earlier exclusion can cause this. The independent historical
row tests are never fed back into the solver.

```sh
python3 -B "$d/replay.py" latest/bnbdrv "$out/path" root
python3 -B "$d/replay.py" latest/bnbdrv "$out/path" ancestors --jobs 2
python3 -B "$d/replay.py" "$solver" "$out/path" nodes --jobs 4
python3 -B "$d/report.py" "$out/path" "$out/path/report" all
```

### What to watch in a full tree

At A33 the iteration-500 probe raised the bound to 607,477,327.
That is already higher than the CP-only exit value of 607,455,549.18
after 1,000 iterations. But the node was still open. The final node
search gave 607,705,550 and the final screen kept 19 of 57 children.
If we branched on the earlier certificate, the surviving children,
their inherited CP state and their subsequent CPU could all change.
An early **proof** avoids those uncertainties.

Run `python3 -B experiments/triangle_slack/tai60b/gaps.py` on the
December 5 trace. On each path it finds the first branched node whose
CP bound was within a stated distance of the cutoff. It sums the CPU of
the strict descendants once, leaving out the cost to reach the close
bound itself.

| Gap below | First such branches | Descendant CPU hours | Three largest contributions by depth of first branch |
|---:|---:|---:|---|
| 50,000 | 542 | 320.58 | 8, 9, 12 |
| 100,000 | 549 | 562.57 | 7, 8, 10 |
| 150,000 | 432 | 725.32 | 7, 11, 6 |

These rows overlap. They locate expensive subtrees where closing a
smaller gap could matter. They say nothing about which gaps RC will
close or how much faster a full run will be.

## Preparing a full run

The [full solve spec](../../../infra/phase1/specs/tai60b-rc.spec)
is for the **unpatched production binary**. It requests one traced,
guide-free solve with the December 5 incumbent and unit budgets. Four
64-slot Spot workers use m7a or r7a instances for memory headroom.
The on-demand coordinator runs four slots. The time limit is 24 hours.
The Phase 1 launcher starts billable resources and defaults to public
status. The local commands above never launch cloud instances.

After committing and pushing the branch, the Phase 1 preview and
launch commands are

```sh
spec=infra/phase1/specs/tai60b-rc.spec
infra/phase1/start.sh --spec "$spec" --dry-run --yes
infra/phase1/start.sh --spec "$spec"
```

The preview needs AWS access. The second command prompts before launch.
Once the run has finished, collect it, compare with the existing trace
and push the checked records on the current branch. Add `--collected`
if the results are already local.

```sh
infra/phase1/finish.py tai60b-rc --against tai60b-261205 --push
```

The [next comparison](../../admm_loop/early_rc/validation/#full-tai60b-comparison)
retains post-CP search and adds one proof attempt at frozen exit.
