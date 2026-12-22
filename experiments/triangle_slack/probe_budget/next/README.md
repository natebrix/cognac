# Adaptive live probes and two independent solver trials

**[Adaptive probes on sko42](sko42.md)** · [Audit output](sko42.txt)

**[Four complete tai60b solves](tai60b.md)** · [Audit output](tai60b.txt)

Compare **total solver CPU through the proof** within each family.
Use wall time, branch counts, proof steps and phase CPU to explain the
result. A lower probe bill can hide extra CP work or a larger tree.

## Launch

Start the [tai60b comparison](../../../../infra/phase1/specs/tai60b-next.spec)
first. It requests four paid solves, each with two 48-vCPU Spot workers
and an 8-vCPU on-demand coordinator. The [sko42 comparison](../../../../infra/phase1/specs/sko42-next.spec)
adds two paid solves, each with one 48-vCPU Spot worker and an 8-vCPU
on-demand coordinator. Each has a 12-hour limit. Together they request
**480 Spot and 48 on-demand vCPUs** before other usage. With less
capacity, wait for the first group to release its instances. Confirm
each launch separately. Let the first launcher finish recording its
runs in Git before starting the next in the same checkout.

```bash
git switch research/triangle-slack &&
git pull --ff-only origin research/triangle-slack &&
infra/phase1/start.sh --spec infra/phase1/specs/tai60b-next.spec
```

```bash
infra/phase1/start.sh --spec infra/phase1/specs/sko42-next.spec
```

## Collect after each group finishes

From the repository root, run the relevant command for each group.

```bash
git pull --ff-only origin research/triangle-slack &&
experiments/triangle_slack/probe_budget/next/finish.sh tai60b --push
```

```bash
git pull --ff-only origin research/triangle-slack &&
experiments/triangle_slack/probe_budget/next/finish.sh sko42 --push
```

The [wrapper](finish.sh) calls Phase 1's `finish.py` on the control
and then each comparison against that control. It stops at the first
failure. Repeat the same command to reuse complete local downloads
with their export manifests. Every run still goes through the normal
acceptance and tree checks. Omit `--push` to collect and check locally.

## Comparisons

| Phase 1 run | Change from same-family control | What to check |
|---|---|---|
| tai60b-next-base | [Existing 2M recipe](../../../../infra/phase1/recipes/tai60b_probe2m.par) | Fresh control on the same build and worker allocation |
| tai60b-next-adaptive | Three admission tests | Earlier proofs retained, misses avoided, total including setup |
| tai60b-next-compact | Only `cut.rc_compact = 1` | Check matched nodes for identical GL loss, visits, leaves and proof results |
| tai60b-next-sweeps | Only `cut.cp_sweeps = 2:1` | More work per iteration, possible earlier cutoffs or RC successes |
| sko42-next-off | [Two-sided child pricing](../../../../infra/phase1/recipes/sko42_rc_both.par), live probes off | Fresh control for the strongest measured grid policy |
| sko42-next-adaptive | Turn on late 2M probes with the same three tests | Does the entire live policy earn back its cost on the grid? |

The grid comparison measures the net value of adding adaptive live
search. It does not isolate gating from a fixed live allowance. The
[prior grid timing](../overnight_results.md) had a short trace and
belongs to a different build. Compare like paths, cutoffs and warm
inputs where possible. Incumbent timing and host variation may obscure
small CPU changes. Do not add probe CPU to total or cut CPU a second
time. Test combinations only after measuring the separate changes.

## Which probes start?

At each eligible step (100, 250, 500, 750, 1000), compare the current
certified CP best to the cutoff at entry. Skip setup if the relative
shortfall exceeds 0.125%. Otherwise, compute the fresh GL certificate.
Skip packing and search if its shortfall exceeds 0.1% or its value
fails to set a new high among GL values observed on this node so far.
Reconsider at the next step. Admitted checks receive up to two million
visits. There is no per-family visit table. The tests affect scheduling
only. See [settings and trace semantics](../../../../RUNNING.md).

[Replaying the C++ policy](check.py) on the [same recorded observations
used to select the thresholds](../filter.txt) gives the following.
These counts are retrospective. A skipped search might succeed on
another problem or on a different CP trajectory.

| Historical checks | Skip before GL | GL too wide | No record | Walk | Cutoff proofs kept | Exact minima kept |
|---|---:|---:|---:|---:|---:|---:|
| tai60b, 1,258 | 192 | 339 | 137 | 590 | 134/134 | 1/1 |
| sko42, 5,409 | 2,497 | 346 | 0 | 2,566 | 843/843 | 1/1 |

## Local evidence

**Warm sko49t.** On [c35](../../sko49/), a depth-six child with 43 free
assignments, both fixed probes used the full 2M visits. Adaptive skipped
step 100 on CP, then paid for certification at 250 and declined the
walk on GL. All three kept the same bound of 23360.860262, stalled
after 340 CP iterations, excluded 5 of 43 on column 42 and left identical
warm files and 38 child records. The [trace and SHA-256 checks](grid.txt)
cover one selected child. This uses the original c35 first-pass kernel.

| c35 | Node CPU s | Live CPU s | Live visits |
|---|---:|---:|---:|
| Fixed | 174.08 | 11.030 | 4,000,000 |
| Adaptive | 161.94 | 0.193 | 0 |
| Compact | 170.82 | 10.066 | 4,000,000 |

**Streaming.** Gemini's [frontier work](https://github.com/natebrix/cognac/tree/40133b4d/experiments/triangle_slack/frontier)
motivated an exact implementation that streams the integer residual and
widens the reduced pair table on overflow. Two [57-free measurements](../../frontier_review/packing/production/)
cut peak additional heap from 164 to 43 MiB and median setup CPU by 23%
and 31%. The comparison covers initialization alone.

**Extra cut sweep.** Isolate one part of Gemini's bundled CP test.
At a cold root with the known optimum plus one as incumbent, keep
the tai60b controls, substitute the instance regions, stop at 1,000
iterations and disable exit RC. The [histories](sweeps.txt) show
the first ten-step check with two sweeps that reaches the single-sweep
bound at each reference step. No live probes run at a cold root.

| Root | At 250 | At 500 | At 750 | At 1000 | CP CPU s, one / two sweeps |
|---|---:|---:|---:|---:|---:|
| tai25b | 230 | 440 | 690 | 940 | 18.69 / 20.21 |
| tai30b | 200 | 420 | 690 | 990 | 41.98 / 43.46 |

The early advantage narrows. In the prior tai60b run zero of 323
probes at 250 succeeded and 62 at 500 succeeded. Check whether this
change moves enough proofs forward to pay for the extra projections.
Both local node experiments used one run per configuration, concurrent
processes and single-threaded SciPy OpenBLAS. Timings are indicative.

**Joint pruning.** The [kernel replay](../joint_live/) proved the same
four paths at 2M and moved one success earlier, at over twice the
overall walk CPU. Keep it out of these comparisons.

## Reproduce locally

With `latest/bnbdrv` built, check the effective policies of all six
recipes, replay the archived live checks and re-run the small cold roots.

```bash
d=experiments/triangle_slack/probe_budget/next
python3 -IB "$d/check.py"
python3 -IB "$d/sweeps.py"
```

For the grid trial, reuse a saved parent c or create one in a fresh directory.

```bash
w=$(mktemp -d)
python3 -IB experiments/triangle_slack/sko49/replay.py "$w" c parent &&
python3 -IB experiments/triangle_slack/probe_budget/next/grid.py "$w"
```
