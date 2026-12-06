# Giving up sooner in the DNN bound, for sko49's recipe (logs only, Dec 6 2026)

Question (the coordinator's brief, for sko49's recipe; sko49-est-261204 estimates the run at 65,871 CPU h, most of
it at depths 5-10): can the DNN bound give up sooner at nodes it will not fathom, in its first solve or its cut
phase, and by what criterion? Nathan's bet is that simple criteria give reasonable rules: the relative gap at
iteration K, or its change over recent iterations. This study only read logs; nothing was run. **[m]** marks a
number measured in a named log, **[e]** an estimate. Gaps are in units of 0.1% of the cutoff: 15.81 objective
units on sko42 and 23.39 on sko49. A cut.giveup G must be converted to objective units, at
G x 23.39 for sko49.

## Answer

**The first solve: no change.** Its give-up already fires at the first moment it can. The logs cannot price an
earlier one.

**The cut phase: half of Nathan's bet holds.** The recipe already has the rate criterion (`cut.handover`), and it
is too patient near the cutoff. The gap-at-iteration-K criterion (`cut.giveup T:G`) gains only by stopping phases
far from the cutoff, and that is where stopping is risky.

| setting | sko49 recipe | recommended | why |
|---|---|---|---|
| `dnn.giveup_warm`, `dnn.giveup` | 100, 300 | the same | 8,187 of sko42's 8,201 warm give-ups fire at iteration 110, the first check after 100 [m]. An earlier floor would decide 4,900-17,500 first-solve fathoms that come after it [m]. No trace keeps a first solve's history, so the logs cannot price this; it needs an arm |
| `cut.zone` (which phases run) | 0.028 | the same | Phases that cannot fathom still equip their subtrees: on paired subtrees sko42's wider zone cost 0.65x the CPU [m, `../estimates/sko42/zone_nov19`] |
| `cut.handover` | `27:0:5` | **`10:0:5`** | Stops the long tails of phases that end near the cutoff. sko49 replay: 11.5-13.3% of phase iterations, no fathom lost on 23 phases [m replay]. sko42: +3.1 to +4.5% of the run [opt], about +2.5 to +3.6% [mid], +1.1 to +1.4% [pess] [e, imputed]. Projected for sko49: about 2-4% of the run, 1,300-2,600 CPU h [e] |
| `cut.giveup` | unset | leave unset | Robust settings save little: 500:0.3 from depth 4 is +0.6 to +1.9% on sko42 [e] and adds about 1% of phase iterations on top of `10:0:5` from depth 4 on sko49 [m replay]. Aggressive settings win only if stopping costs the children nothing, and lose 6-75% of the run if it costs them what the cross-section says [pess] |
| first-solve gap, depth | - | not as rules | Phases that start more than 4 short at depth 3, or 3 short at depths 4-5, fathom 0-4% of the time and cost 45 h, 8% of sko42's run [m, `where.out`]. But skipping them is what the zone A/B refuted. Depth is used only as `cut.giveup_depth`; `cut.handover` has no depth setting |

**Confidence.**
- The direction is moderately sure. Every evaluation below agrees that a less patient hand-over near the cutoff
  pays: sko49's histories, wil50's and tho40's histories, and sko42's complete tree under all three cost models.
  The evidence for why also agrees: under a node that branched 1.0 short or less, 99.4-100% of the children
  fathom at their first solve, on sko42 and on sko49 [m]. So a longer parent phase saves the children almost nothing.
- The size is not sure. sko49 has only 23 recorded phase histories, from two depth-3 subtrees in the bound lab,
  at depths 3-5. The run's work is at depths 5-10, and there sko49 has no history at all. The deep phases were
  imputed from other instances' shapes.

**Where the data were thin.**
- How much an earlier stop costs the children (λ below). It was measured on 94 nodes: 14 from sko49, 66 from
  nug30.
- The first solve, which has no histories in any trace.
- Depths 1-2, which no evaluation covers. `cut.handover` acts there too. At large gaps its `5 g^2` term
  dominates, so `10:0:5` hardly changes those phases: at depth 2, 7 short, C drops by 6%.

## Where the DNN CPU goes [m]

**sko42-261120b**, the complete sko42 solve under sko49's give-up settings (`python3 -I sko42_tree.py`,
`where.out`). Its 539.3 CPU h are nearly all DNN (537.4 h). Each node is counted by how it ended: D, fathomed by
the first solve; C, fathomed by the cut phase; B, neither, so it branched.

| | first solve | cut phase |
|---|---|---|
| B (branched) | 24.7 h (5%) | 137.1 h (26%) |
| C (phase fathomed) | 33.5 h (6%) | 105.0 h (20%) |
| D (first solve fathomed) | 237.1 h (44%) | - |

- **What the B nodes cost.** CPU spent on nodes the bound did not fathom is 30% of the run, and 85% of that is
  their phase. B nodes take 83% of depth 2's CPU, 47% of depth 3's, 25% of depth 4's, then 20%, 14% and 10% at
  depths 5, 6 and 7.
- **Their phases.** A B node's phase runs 500-540 iterations at the median.
- **Their gaps.** At depth 4 the median gap is 2.95 after the first solve and 1.40 after the phase.
- **Iteration cost.** A phase iteration costs what a first-solve iteration does: 241 and 239 ms at depth 4.
- **Phases that start far from the cutoff.** By the gap the first solve left, phases fathom 85-99% of the time
  under 2 short at depth 4, 35% at 2-3, 4% at 3-4 and none beyond. At depth 3 they fathom 11% at 3-4 and 1% at
  4-6. Those that start more than 4 short at depth 3, or 3 short at depths 4-5, cost 45 h, 8% of the run, and
  fathom 0-4% of the time (`where.out`). They are kept because they equip their subtrees: the zone A/B (answer
  table).

**sko49-est-261204**, the estimate's done part: 2,294.5 CPU h at depths 0-8 (`python3 -I sko49_split.py`,
`sko49_split.out`). There is a node trace but no DNN trace, so first solve and phase cannot be told apart.

- **By outcome.** B nodes took 831 h (36%), C 509 h (22%), D 954 h (42%).
- **B share by depth.** 71% at depth 3, 36% at depth 4, 17% at depth 5, 15% at depth 6.
- **Cost a node.** At depth 4 a B node costs 391 s, a C node 225 s, a D node 22 s, about 2.2-2.6x sko42's.
- **Deeper levels.** The estimate puts 56,700 of its 63,577 CPU h still to come (89%) at depths 5-10.

  On sko42 at those relative depths the phase is 24-35% of a depth's CPU and B phases 9-17% (depths 5-7). So for
  most of sko49's run the cut phase is roughly a third of the CPU, and branched nodes' phases a seventh [e].

## The 2000 code's rule, and why it does not carry over

The thesis's Frank-Wolfe for QPB (`docs/sources/nb_thesis.txt`, near NFW2; `latest/fw.C`, `maxit_nofathom`)
stops on iteration k "if zk > v, or vk < v and k ≥ NFW2". The upper bound v_k falling below the incumbent v is a
proof that this node cannot be fathomed. It then still runs NFW2 iterations, because "even when a node cannot be
fathomed it is desirable to compute a reasonably accurate bound".

The DNN's ADMM has no such proof. Its primal iterate is infeasible until it converges, and its objective sits far
below the lower bound. One example is `../sko49_feasibility/depth4/node1.log`: at iteration 10 the primal is
3,285, the lower bound 10,613, and the primal residual 0.75. So "we know we can't fathom" has no ADMM
counterpart, and every rule here is a forecast, not a proof. The first solve's give-up (`dnn.C`, the hopeless
rule) is already that kind of forecast. It extrapolates the best over two 50-iteration windows and gives up when
`best + 5 d1 r/(1-r)` stays under the cutoff.

## The first solve: the floor binds, and the logs cannot price it [m]

Under sko49's recipe, `cut.zone` 0.028 sends every first solve that does not fathom into the cut phase, so an
earlier first-solve give-up does not skip any work. It moves the node into the phase sooner.

On sko42:
- **When give-ups fire.** 8,187 of the 8,201 warm give-ups fired at iteration 110, the first check the rule can
  make after `giveup_warm` 100.
- **Fathoms after 110.** 2,377 warm first solves fathomed after iteration 110 (of 120,211 first-solve fathoms).
- **What an earlier floor would put at stake.** Moving the floor to 90, 70 or 50 would put 10.7, 21.2 or 31.7 h
  of B and C first-solve CPU at stake, of 539. Against it, 4,895, 7,583 or 17,533 first-solve fathoms come after
  the new floor and would be decided by the rule instead.
- **What a mistaken give-up costs.** A wrong one sends a node that would have fathomed into the phase. On wil50's
  b83, 7 such nodes cost 2,701 iterations instead of 2,000 (`../bound_lab/wil50_policy`, the answer's item 4).

How many of those fathoms an earlier rule would lose depends on each first solve's history, and no trace keeps
one (`QAP_DNN_TRACE_HIST` records only the phase). The 31.7 h is a ceiling on the gain, about 6% of sko42's run.
The realistic gain is a fraction of that, so this is the third experiment below, not a setting.

## What a lost fathom costs, and what an earlier stop costs the children [m]

**A lost fathom** is a phase that would have fathomed but is stopped first, so the node branches. Its cost is its
children's work, less the phase iterations not run.

- **sko42.** Under a B node whose phase left 1.0 or less, 99.7-100% of the children fathom at their first solve.
  Each costs 5.3-6.7 s at depths 3-4, 22-28 iterations (`children.out`).
- **sko49.** Under B nodes left under 1.0 short, 99.4-100% of the children fathom at their first solve, at
  12.5-17.2 s each at depths 3-4 (`sko49_split.out`).
- **sko49, the same node in two arms.** Where one arm fathomed and the other stopped, the stopped copy's 44-45
  children took 1,189-1,226 iterations, 26-28 a child (`within.py`, s232). The recipe's N0 = 27 is that number
  (`../bound_lab/wil50_policy`, "The hand-over cost, refitted").

**What an earlier stop does to the children of a node that branches anyway** is the open quantity. The
cross-section by the gap a branched node left (`children.out`, `sko49_split.out`) says the children cost more
when the gap is larger. At depth 4 on sko49 that is 12.5 s a child under 0.3, 18.5 at 1.0-1.5 and 48.6 at
2.5-4.0. But that compares different nodes: a node left 3 short is a harder node.

`within.py` measures it on the same node searched twice. These are the bound lab's arms, pairs that differ only
in how a phase stops. The sample is 94 nodes that branched in both arms, with the phase at least 100 iterations
shorter in one (`within.out`):

| extra gap the shorter phase left | nodes | phase iterations saved | iterations under them: longer phase, shorter | ratio |
|---|---|---|---|---|
| < 0.1 | 15 | 6,290 | 66,300, 64,196 | 0.97 |
| 0.1-0.3 | 8 | 7,380 | 22,750, 22,991 | 1.01 |
| 0.3-0.6 | 2 | 2,220 | 2,957, 3,370 | 1.14 |
| 0.6-1.2 | 10 | 5,500 | 57,328, 60,156 | 1.05 |
| > 1.2 (all nug30) | 59 | 50,520 | 182,370, 175,686 | 0.96 |

**λ, the measured change in the children's cost over the change the cross-section predicts:**

| nodes | λ |
|---|---|
| all 94 | -0.02 |
| without nug30 (28) | 0.32 |
| sko49 alone (14) | 0.18 |

The children's work barely moves when their parent's phase stops earlier, and near the cutoff it does not move at
all. The cross-section mostly measures how hard the node is. The evaluations below price this three ways:
- **[opt]**: the children cost nothing more (λ = 0).
- **[mid]**: λ = 0.3.
- **[pess]**: the full cross-section (λ = 1).

These are the second-order effects. The pool's cuts and warm state pass to the children, and the λ pairs include
them, because the children inherit whatever the parent's phase built. The pairs at depths 1-2 are all nug30's (51 of
its 66). There the shorter phases left more than 1.2 more short and the work under them did not rise (0.96).
sko49's, wil50's and tho40's pairs are at depths 3-6. Whether sko49's shallow phases behave like nug30's is not
measured, and depths 1-3 are where the zone A/B found the pool's value.

## The gap at iteration K: `cut.giveup T:G` [e]

`cut.giveup T:G` stops a phase at iteration T if it is still more than G short. The running best only rises, so T
is the only iteration at which it can stop anything.

The production trace has each phase's start gap, end gap, iteration count and outcome, but not its path.
`rules.py` therefore imputes each of sko42's 8,213 phases' gap at T from the 7 library phases of the same outcome
nearest in length, taking their shape between this phase's own start and end. The library is 154 phases with
histories from the bound lab's hand-over arms: sko49, wil50 and tho40 (`library.py`).

On the library itself, leave-one-out puts the imputed gap on the same side of G as the recorded gap 89-98% of the
time, with a median error of 0.06-0.14 (`check.out`). The table shows percentages of the run, 539.3 CPU h, from
`rules.out`:

| rule | from depth | B phases stopped | fathoms lost | [opt] | [mid] | [pess] |
|---|---|---|---|---|---|---|
| cap 300 (300:0) | 3 | 3,109 | 1,739 | -0.9% | -10.6% | -33.3% |
| cap 600 | 3 | 885 | 630 | -1.2% | -1.3% | -1.5% |
| 200:1 | 3 | 2,761 | 511 | +6.8% | -17.8% | -75.0% |
| 300:0.75 | 3 | 2,770 | 247 | +7.7% | -1.9% | -24.4% |
| 300:0.5 | 4 | 1,871 | 333 | +4.3% | +1.1% | -6.3% |
| 400:0.5 | 4 | 1,574 | 133 | +3.0% | +1.9% | -0.6% |
| 400:0.3 | 4 | 1,714 | 314 | +3.0% | +1.9% | -0.7% |
| 500:0.3 | 3 | 1,795 | 251 | +2.9% | +2.1% | +0.2% |
| 500:0.3 | 4 | 1,021 | 164 | +1.9% | +1.6% | +1.2% |
| 500:0.5 | 4 | 841 | 57 | +1.4% | +1.2% | +0.8% |

What the table shows:

- **Pure caps lose under every model.** A cap stops the late fathoms, which are worth more than the tails of the
  phases that branch anyway. tho40's and wil50's replays found the same (`../bound_lab/tho40_search`,
  `../bound_lab/wil50_policy`).
- **The large gains need [opt].** They come from stopping phases still far from the cutoff, 0.75-2 short, which
  is where the children's cost is open (λ) and where the lost fathoms gather.
- **Robust rules are small.** The settings that stay positive under all three models (500:0.3 or 500:0.5 from
  depth 4) are worth about 1-2%.
- **The library matters little, except under [pess].** Imputing from sko49's own 77 phases alone, under both stop rules
  (`rules_sko49lib.out`), or from all 206 (`rules_alllib.out`), moves [opt] and [mid] from
  depth 4 by under a point. [pess] is more sensitive, and sko49's own library makes it worse: from depth 4,
  400:0.5 goes from -0.6% to -2.4% and 500:0.3 from +1.2% to +0.5%.
- **On sko49's histories.** Replayed exactly (`replay.py`, below), 300:0.5 from depth 4 stops 7 of 10 branched
  phases sooner and loses no fathom, +23% of phase iterations [opt] and +13% [pess]. On wil50's and tho40's
  histories the same rule loses 8 fathoms of 64 and is -17% [pess] (`replay_wil50_tho40.out`). At iteration 300
  the outcomes are too close to separate: sko49's fathoming phases are at most 0.73 short, while its near-miss
  branched phases are 0.55-1.02 short.

## The rate over recent iterations: `cut.handover` [m replay, e imputed]

The recipe's hand-over rule is Nathan's second criterion, already in place (`latest/dnncut.C`, `stop()`). Every
10 iterations it projects the iterations the phase still needs at its rate over the last 200. It stops when PHI x
gap / rate exceeds C = m (N0 + 5 g^2), its children's cost.

N0 = 27 is the measured cost a child, and PHI = 1.5 the allowance for the rate slowing down. The rule never stops
before iteration 200, nor before the best has moved for W iterations.

`replay.py` plays the rule exactly as `stop()` does on recorded histories. On the 23 phases of the bound lab's
sko49 arm `hoe2w`, which is the recipe's give-up block exactly, `27:0:5` reproduces all 10 recorded stops within
10 iterations (`replay.out`). Here the numbers are % of the 11,864 phase iterations; [mid] and [pess] charge the
children `m x 5 (g_stop^2 - g_end^2)` iterations at λ = 0.3 and 1:

| rule (from depth 3) | branched phases stopped sooner | fathoms lost | [opt] | [mid] | [pess] |
|---|---|---|---|---|---|
| `18:0:5` | 9 | 0 | +3.9% | +3.3% | +1.8% |
| `15:0:5` | 9 | 0 | +8.3% | +7.3% | +5.0% |
| **`10:0:5`** | 9 | 0 | **+13.3%** | **+11.7%** | **+8.0%** |
| `5:0:5` | 9 | 0 | +19.8% | +17.4% | +11.7% |
| `27:0:5`, PHI 2.5 | 9 | 0 | +11.3% | +8.3% | +1.4% |
| `27:0:5`, W 100 | 9 | 0 | +5.1% | +4.3% | +2.3% |
| `10:0:5` + `cut.giveup 500:0.3` | 9 | 0 | +21.7% | +11.8% | -11.2% |

The same rules on wil50's and tho40's 118 recorded phases (`replay_wil50_tho40.out`; their own rules were more
patient, so `27:0:5` itself already saves 6.6% there):

| rule | fathoms lost | [opt] | [pess] |
|---|---|---|---|
| `15:0:5` | 0 of 64 | +11.7% | +8.7% |
| `10:0:5` | 3 of 64 | +14.7% | +10.5% |
| `5:0:5` | 8 of 64 | +18.6% | +13.1% |

And on sko42's complete tree, each rule against `27:0:5` on the same imputed paths, as % of the run
(`python3 -I rules.py --handover`, `rules_handover.out`):

| rule | from depth | fathoms lost (imputed, of 4,746 at depth ≥ 3) | [opt] | [mid] | [pess] |
|---|---|---|---|---|---|
| `18:0:5` | 3 | 16 | +1.9% | +1.5% | +0.7% |
| `15:0:5` | 3 | 34 | +2.8% | +2.3% | +1.0% |
| **`10:0:5`** | 3 | 104 | **+4.5%** | **+3.6%** | **+1.4%** |
| `10:0:5` | 4 | 79 | +3.1% | +2.5% | +1.1% |
| `10:0:5` | 5 | 47 | +1.4% | +1.2% | +0.6% |
| `5:0:5` | 3 | 398 | +5.0% | +3.5% | +0.1% |
| `27:0:5`, PHI 2.5 | 3 | 24 | +3.5% | +1.8% | -2.4% |
| `27:0:5`, PHI 4 | 3 | 108 | +6.7% | +2.4% | -7.7% |
| `27:0:5`, W 100 | 3 | 28 | +1.8% | +0.8% | -1.7% |
| `27:0:1` (a smaller far term) | 3 | 1 | +1.8% | -1.5% | -9.3% |
| `27:0:5` + `cut.giveup 500:0.3` | 4 | 153 | +1.1% | +0.9% | +0.6% |
| `10:0:5` + `cut.giveup 500:0.3` | 3 | 269 | +4.0% | +2.6% | -0.4% |

The rows read the way the replays do:
- **Lowering N0 is the only change that stays positive under all three models.** It acts on phases near the
  cutoff, where the children are cheap whatever the parent did.
- **The far changes pay only under [opt].** Raising PHI, shortening W or shrinking the far term also stop phases
  far from the cutoff.
- **The fathoms `10:0:5` loses cost almost nothing (0.2 h in all).** They are long phases stopped late, whose
  remaining iterations cost about what their children do.
- **`5:0:5` loses four times as many,** and gives back the [pess] margin.
- **Adding `cut.giveup 500:0.3` to `10:0:5` makes it worse.**

`N0` lowered and `PHI` raised are nearly the same change near the cutoff, but they differ far from it. `10:0:5`
is `27:0:13.5:4.05`: it keeps 27 as the cost of a child and takes the projection's optimism as 4 rather than 1.5,
with the far term rising to match. PHI 2.5 alone stops far phases too, and pays for it under [pess] at depth 3.

Why the recipe is too patient near the cutoff, in sko49's own run (`sko49_split.out`, depth 4):
- **A near-miss node is the dearest B node.** A node that branched under 0.3 short cost 591 s itself, against
  337 s for one that stopped 1.0-1.5 short.
- **Its long phase saved the children nothing.** Its 45 children then cost 12.5 s each, 562 s together, and all
  of them fathomed at their first solve.

The rule's linear projection, gap / rate, undercounts a closure that keeps slowing. Near the cutoff, the children
it is trying to spare are cheap and certain to fathom. The bound lab found the same on the stall rule (its answer,
item 3: "the gain is near the cutoff"); this is one more step in that direction.

## Recommendation for sko49

1. **`cut.handover = 10:0:5` in place of `27:0:5`** [m replay on sko49, e for the size].
   - The savings across the three evaluations:
     - sko49's histories: 11.5-13.3% of phase iterations, no fathom lost [m replay].
     - wil50's and tho40's: 11-15% [m replay].
     - sko42: +4.5% of the run [opt], +3.6% [mid], +1.4% [pess] [e]. 104 of its 4,746 phase fathoms at
       depth ≥ 3 are lost (imputed), at a net cost of 0.2 h.
     - On sko42's depths 5 and deeper alone: 3.9%, 3.4% and 1.7% of those depths' CPU [e].
   - Scaled to sko49, whose run is 89% at depths 5-10 and whose phase is about a third of the deep levels' CPU:
     - **about 2-4% of the run, 1,300-2,600 CPU h of 65,900 [e]**;
     - about 1.5% under [pess], about 1,000 CPU h [e].
   - Confidence: moderate that it does not lose, low on the size.
   - `15:0:5` is the cautious choice. It loses no fathom anywhere it was replayed and saves about half as much.
2. **Keep `dnn.giveup_warm 100`, `dnn.giveup 300`, `cut.zone 0.028`** [m: the floor binds, and the zone A/B]. Leave
   `cut.giveup` unset. Its robust settings are worth 1-2% [e] and stack poorly with item 1: from depth 3 on sko49
   the pair is -11% [pess].
3. **Record the phase histories in the next sko49 traces.** Set `QAP_DNN_TRACE_HIST=1`, a diagnostic setting
   (`latest/settings.C`), next to `QAP_DNN_TRACE` (`coord/coordinator.py`, the `traces` line). It runs no extra
   bound work and adds one field to each phase's trace line. It turns this study's imputation at depths 5-10 into
   exact replays.

## The smallest experiment that would settle it

What the logs cannot tell is the children's cost in the deep levels (λ there), and the first solve.

1. **Two subtrees, `10:0:5` against the recipe: about 2-3 CPU h [e].** Add one arm to the bound lab's sko49
   subtrees s188 and s232, as `hoe2w` with `cut.handover = 10:0:5`.
   - The recipe arm took 3,446 and 25,763 iterations there, 1,060 and 6,723 CPU s on the laptop, so an arm is
     about 2-3 CPU h.
   - It measures node for node what `within.py` estimates: the phases stopped, the fathoms lost and λ. It only
     covers depths 3-6.
2. **One arm in sko49's tuning round: 175-400 CPU h [e], a fifth arm in `infra/phase1/specs/sko49-tune.spec`.**
   It would be `base` with `cut.handover = 10:0:5`, and with `QAP_DNN_TRACE_HIST` in every arm.
   - On wil50 the same design measured a 1.07x effect at 1.02-1.14 (5-95%). So one arm can rule out a loss larger
     than about 5%, but will not resolve a 2-4% gain on its own.
   - The histories it records are the larger value: thousands of sko49 phases at depths 4-10 for exact replays of
     any stop rule.
3. **The first solve.** A `dnn.giveup_warm 60` arm in the same round (175-400 CPU h) is the only way to measure
   it, since no trace keeps a first solve's history. Its stake is at most 6% of the run's CPU (sko42, above), so
   this one can wait.

## Method notes

- **Gaps.** The gap is cutoff minus the running best (the phase's best, or the first solve's bound if higher),
  in 0.1% of the cutoff, as `stop()` sees it. m is n - depth, the number of children.
- **Costs in `rules.py`, sko42 CPU seconds.**
  - A lost fathom costs the node's mean number of children times c(d, gap at the stop). Here c is the
    cross-section's per-child subtree CPU (`sko42_tree.py children`), less the phase CPU after the stop.
  - A branched phase stopped sooner saves its CPU after the stop, at sko42's measured ms an iteration by depth. Its
    children cost the cross-section's increase times λ.
- **The `--handover` mode.** It plays each rule and `27:0:5` on the same 7 imputed paths a phase, so imputation
  bias in where `27:0:5` stops cancels. A fathom counts as lost only when the new rule stops a path that `27:0:5`
  does not.
- **Costs in `replay.py`, in iterations.**
  - A lost fathom costs m x 27 less the iterations not run.
  - [pess] for a branched phase is the recipe's own model, m x 5 (g_stop^2 - g_end^2).
  - A rule never runs a phase past its recorded end: histories end there, so costs are floors.
- **Instances.** The wil50 and tho40 replays use sko49's constants on those instances' histories. They test
  whether the rules are robust across instances, not those instances' best settings.
- **CPU.** `sko42_tree.py` takes CPU from the node trace. The DNN trace's first-solve and phase CPU add to the
  same total to within 0.4%.

## Running it

Every script reads the repository's files by path. They read the traces under `infra/phase1/runs/` and the bound
lab's `../bound_lab/{wil50_policy,tho40_search,nug30_phase}/runs/`.

```
python3 -I sko42_tree.py              > where.out        # sko42's DNN CPU by depth and outcome; the first-solve give-up
python3 -I sko42_tree.py children     > children.out     # per-child cost under branched nodes, by the gap left
python3 -I sko49_split.py             > sko49_split.out  # sko49-est-261204's done part, the same from its node trace
python3 -I within.py --summary        > within.out       # the same node in two arms: lambda, lost fathoms
python3 -I rules.py                   > rules.out        # cut.giveup T:G and caps on sko42
python3 -I rules.py --lib "sko49 handover,sko49 stall" > rules_sko49lib.out
python3 -I rules.py --lib "sko49 handover,sko49 stall,wil50 handover,wil50 stall,tho40 handover" > rules_alllib.out
python3 -I rules.py --check           > check.out        # leave-one-out check of the imputation
python3 -I rules.py --handover        > rules_handover.out   # hand-over variants on sko42 (about 5 min)
python3 -I replay.py                  > replay.out       # exact replays on sko49's recipe arm (hoe2w)
python3 -I replay.py --lib "sko49 handover"              > replay_sko49all.out
python3 -I replay.py --lib "wil50 handover,tho40 handover" > replay_wil50_tho40.out
```

## Files

- `tracelib.py`: parsers for the DNN trace (`QAP_DNN_TRACE`, with `| hist`) and the node trace.
- `sko42_tree.py`: sko42-261120b's two traces joined into one tree. It gives the CPU split, the per-child cost
  cross-section and ms an iteration.
- `sko49_split.py`: sko49-est-261204's done part.
- `library.py`: the phase histories in the bound lab's runs.
- `within.py`: same-node pairs across arms.
- `rules.py`: the imputed evaluation on sko42.
- `replay.py`: the exact replays.
- `*.out`: the outputs quoted above.
