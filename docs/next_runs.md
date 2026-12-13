# The next tho40 and tai50b runs, after the bound lab (Nov 16)

`experiments/bound_lab/README.md` (Nov 15-16) puts tho40's tree at 226 c7a CPU-days with the grid
cut phase (no solver change), against 1,308 as tho40-b runs, and tai50b at about 100 core-hours
with cluster-region cuts. This page decides what that means for tho40-b and plans a tai50b run of
record. The subtree A/B in `experiments/tho40b_analysis/giveup_ab/` settles tho40's settings first.

## Planning with 500 Standard Spot vCPUs in eu-north-1 (Dec 13)

Compare verified solves by total CPU hours first. Extra workers can shorten elapsed time
when enough nodes are ready. They do not reduce the work required by a fixed tree.
For example, `tai60b-frozen` averaged 9.1% busy across 260 slots, and its longest
post-root path used 11,429 CPU seconds in 12,034 seconds of coordinator wall time.

With all 500 Spot vCPUs free, ten `c7a.12xlarge` workers use 480. A separate on-demand
`c7a.2xlarge` coordinator adds seven solver slots for 487 total at full staffing.
Five simultaneous arms with two such workers and one coordinator each would have
103 slots per arm and use 40 on-demand vCPUs in total. Check live headroom in
`infra/phase1/start.sh`. For sko49, grow the group as the queue opens up after depth-1
strong branching and watch the [merge backlog](coordinator_throughput.md).

## sko49 planning under the previous 300-vCPU Spot quota (Dec 4)

**The quota.** The Dec 4 estimates below used 300 Spot vCPUs in eu-north-1 and a separate
on-demand quota of 256. Six `c7a.12xlarge` workers used 288 Spot vCPUs, up from 256 for
four `c7a.16xlarge` workers. With seven slots on the coordinator, the plan assumed 295 slots.

**How long sko49 would take [e].** Four readings of the evidence:

| basis | CPU h | wall on 295 slots |
|---|---|---|
| sko49's sampling estimate (Nov 13, arm Cw: 37,000-41,000) times what its recipe has gained since, as measured on sko42: the policy block 0.75, strong branching with rule 10 at depth 2 0.61, sb.early about 0.95; 0.43 in all | about 17,000 | 3 days |
| the same, corrected by the plan's record on sko42: 506-549 against about 960-1,000 under the same settings, low by 1.8-1.9x | about 31,000 | 5.3 days |
| corrected by its record on wil50 instead: 7,500-13,200 against wil50-261126's 30,118 on a better recipe, low by 2.3-4x at least | 40,000-70,000 | 7-11 days |
| from wil50-261126 itself: the plan put sko49 at 2.8-5.5 times wil50 (zones of 421 and 366 short, alike), and sko49's frontier is the harder (21% of its depth-3 sample fathomed at the first solve, wil50's 74%); recipes of one generation | 85,000-165,000 | 14-26 days |

Wall is the CPU at about 270 CPU h an hour (295 slots, 92% busy) and half a day at the start (the root's strong
branching inside `qapctl init`, 2-4 h; the ten depth-1 firings, 5-8 h on ten slots). So: one to two and a half weeks
most likely, five days at best, four weeks not ruled out. `start.sh`'s 240-hour limit would stop it part-way (a
relaunch resumes); give the run of record 720.

**The estimate run first** (`infra/phase1/specs/sko49-est.spec`, six workers since Dec 4): survivor dives `a0.03`,
36 h at most, 2,000-3,000 CPU h [e] (the dives 1,000-1,500, the solve phase the rest), a few % of the run. It was
gated on the replay of wil50-261126's trace (the estimator's design within 2x on the tree it missed by 1.7x and more):
passed on Dec 3 (`experiments/estimator_replay/README.md`, round 6): at 3% of the tree 75-90% of 20 replications
within 20% and all within 2x, at 10% all within 20%; the flow with these dives 0.99-1.04 of the CPU at the median.
How it was run: the trace is over 25 MB gzipped, so not in
git; Dec 1's collect exported it into the laptop's old `qap` checkout, and `qapctl nodes` would read its 157,418
units from the store one at a time (hours). The tree the coordinator published is the same nodes (3,269,975, final,
no orphans or missing units: 12,941 shards, about 0.4 GB [e]), which the replay reads directly. Its bounds are
rounded to 0.01 and CPU to 0.0001 s; on sko42-261120b and nug30-c7a the tools gave the same output as on the trace
rounded that way, and `flow.py`'s draws can part from the unrounded trace's after one flip, within its
replications' noise. About 3-5 GB of memory [e] (185 MB on sko42-261120b's 128,431 nodes), minutes for the
first two and about an hour for `flow.py` [e] (74 s on sko42-261120b):

```
ACCT=$(aws sts get-caller-identity --query Account --output text)
T=infra/phase1/exports/wil50-261126/tree
aws s3 sync "s3://qap-coord-$ACCT-eu-north-1/public/runs/wil50-261126/tree/" $T --region eu-north-1 --only-show-errors
python3 -I experiments/estimator_replay/dive_budget.py $T --k 1 --designs knuth:1.5,surv:a0.027
python3 -I experiments/estimator_replay/replay.py $T --k 1,2 --budget 0.03,0.1 --reps 20 --designs surv:a0.027
python3 -I experiments/estimator_replay/flow.py $T --grid law --reps 20
```

**The recipe.** `sko49_d2r10_sb.par` has rule 9 from depth 3 down, where sko42's has had rule 12 with
`branch.xbar_lines = 2` since Dec 2: 0.90 of the CPU and 0.85 of the nodes in a same-commit A/B of whole runs
(`specs/sko42-ab.spec`), and 13-17% less CPU in the lab on tho30, nug30 and a tho40 subtree. sko49 is sko42's
family, and its QPB gap at the root (10.2%) is under the rule's 28% gate, as sko42's (11.5%), so the rule
chooses at every node. wil50's other two changes of Nov 24 (`cut.cp_wc_gap = 150`, `cut.cp_extrap`) are not
measured on sko49, whose phases use `wc=1.4` where wil50's use 0.7.

**The estimate (`sko49-est-261204`, Dec 4-5; `infra/phase1/runs/sko49-est-261204/readout.md`).** The whole tree under
`sko49_d2r10_sb.par`: 65,900 CPU h (5-95%: 42,700-105,000; jackknife standard error 28%), 14.5 million nodes. That is
10 days on 295 slots at 270 CPU h an hour (6.6-16 days), plus half a day at the start, and the top of the range above.
Read it as a floor: 13 of the 4,395 dives units never merged, and their open nodes are imputed from small ones (SLOW
PENDING). Its cost: the root's strong branching inside `qapctl init` 5.5 h (05:10-10:41 UTC), the solve 10 h and 2,295
CPU h, the dives 20 h and 1,645 CPU h (955 of them bounding the sampled nodes).

**The dives run's tail (Dec 5).** Its queue was empty 3 h in, and for the next 17 h it held all six workers (288 of
the 300 Spot vCPUs, Spot replacements included) while 258, then 65, then 13 units ran, until the 36-hour limit at
17:00 UTC. The slow units hold depth-2 nodes (`QAP_EST_SAMPLE_DEPTHS` 2:1, every one dived): a survivor dive bounds
every child at every level, some 45 DNN bounds of minutes each a level at sko49's depths 3-6, in one process. The 53
units starting at depth 2 that merged took 9.9 h of wall on average (up to 18.6 h), and 11 of the 13 left start at
depth 2. Two consequences: the estimate misses its largest subtrees, and `tai60b-261205`, launched at 14:49 UTC, could
not start its workers until this run let go of the quota at 17:00. Before the next estimate of this size: branch the
open depth-2 nodes before the dives, so their subtrees are sampled from depth 3; or give a depth-2 node's dives units
of their own; or shrink the worker group once the queue is empty.

**Reading the estimate (Dec 7; `experiments/estimates/sko49/est_strata.py` on the collected dives).** The method
passed its replay; the sample is what is thin. Three things decide the 65,900:
- **One sampled node is 27% of it.** Depth-4 node `45:0,27:1,40:16,46:7` (pi 0.1, 29 survivors) had two dives of 668
  and 2,868 CPU h, so its subtree reads 1,768 h and stands for 17,700; its four sampled siblings read 1-20 h each,
  and the next largest of the 130 depth-4 nodes sampled under `45:0,27:1`, 323 h. With either dive alone the tree
  reads 54,900 or 76,900. Its
  Horvitz-Thompson error at pi 0.1, 16,800 CPU h, is nearly all of the jackknife's 17,700: whether there are about
  ten such nodes at depth 4 or one is what the estimate does not know.
- **Depths 9-10 are one dive.** They hold 16,800 CPU h (25%), 98% of depth 10's and 68% of depth 9's from that node's
  second dive; 18 dives reached depth 9 and 4 went on. By the rule in `experiments/estimates/README.md` (under 30
  continuing dives) they are unmeasured.
- **The 13 units left out likely hold large subtrees.** They are imputed at 2,400 CPU h from the merged units' mean.
  A depth-2 dive's cost tracks its size (log against log, r = 0.87 over 164 dives), and these ran longest.

So the estimate places sko49 between about 50,000 and 100,000 CPU h [e], 7-15 days on 295 slots; without the one
node, about 48,000.

**The paused estimate and params version 2 (Dec 7).** It ran under version 1 (8 levels; the converted recipe has 10
blocks, and another hash), so the solver on `main` refused its params file and its unit states. Now a sampled run
from it (the tuning round) works as it is (`coord/sample.py` writes the arm's block count), and a second dives run of
it or its resume as the run of record works once `python3 -m coord.qapctl params-v2 sko49-est-261204 --backend
aws:...` has converted it in place (`coord/params_v1.py`, the version-1 files kept under its `params-v1/`; checked by
`tests/params_v1_run_test.py` on nug18). Converted Dec 6, 8:43 PM PT: its 4,395 queued units' states and the totals
(no checkpoints), settings hash 05718944ea5c9d80, which main's solver on Linux computes for both the translation and
`recipes/sko49_d2r10_sb.par`. Nathan would run sko49 at 100,000 CPU h (Dec 7), so no second dives run. And the run of
record starts fresh from the root, not from this pause ("The run of record", below). And the tuning spec's draw costs
more than it says: `sample_design.py` on the collected estimate reads 2,880 CPU h an arm for depth 4 at n 150,
pi ~ size^0.5 (2,220 at n 25), since the heavy nodes are taken with certainty; uniform, n 200 is 390 h but reads a
ratio only to 31% at a sigma of 20%; depth 3 uniform, n 50, 305 h and 10%.

**Choosing among them (`infra/phase1/specs/sko49-tune.spec`, Dec 3; the estimate launched that night).** Two
estimates, one a recipe, cannot tell a 10% difference: each is within 20% 75-90% of the time at its spend, and their
trees differ. A tuning run from the estimate's pause can, as wil50's did (`specs/wil50-tune.spec`: four arms solving
the same 150 depth-4 nodes to the end, compared node by node; the arm without `branch.xbar_lines = 2` took 1.09 of the
CPU there, the arm without the cut-phase pair 1.17). So: the estimate under the current recipe, then four arms on its
frontier, each adding one change: base; `xl2` (rule 9 with `branch.xbar_lines = 2`, wil50's); `r12` (rule 12 with it,
sko42's); `r12g` (and the cut-phase pair). About 175-400 CPU h an arm [e], a night; the spec says how to size the
sample from the estimate's dives first. The run of record takes the best arm, its size the estimate times that arm's
ratio to base. The arms act from depth 4 down, where most of the tree is; rule 12's choice at depth 3 is not in them.
The four recipes pass the path check (Dec 4, `experiments/tho40b_analysis/path_check`).

**Step 2: the recipe on sko42 (Dec 7; `infra/phase1/specs/sko42-s49arms.spec`).** In place of the tuning round, whose
sample would cost 2,880 CPU h an arm: four arms solving whole sko42 trees, sko49's family, each sko49's recipe with
sko42's grid (`cut.grid = 6:7`) and at most one change, as rule 12 was measured (`specs/sko42-ab.spec`):

| arm | file (`infra/phase1/recipes/`) | change | expected [e] |
|---|---|---|---|
| base | `sko42_s49_r12.par` | none: `sko49_d2r10_sb_r12.par`, rule 12 and `branch.xbar_lines = 2` from depth 3 (sko42's 0.90) | |
| sbg | `sko42_s49_r12_sbg.par` | DNN strong branching at depths 2-3 at relative gaps 0.10 and 0.08, `sb.exp = 5` at depth 2 (`experiments/sb_gate`) | 4-16% |
| ho10 | `sko42_s49_r12_ho10.par` | `cut.handover = 10:0:5` for `27:0:5` (`experiments/giveup_rules`) | 2-4% |
| cp | `sko42_s49_r12_cp.par` | wil50's cut-phase pair, `cut.cp_wc_gap = 49` (wil50's 150 at sko42's cutoff) and `cut.cp_extrap` | wil50: 1.17 without it |

The incumbent is the best known + 2, so each tree is fixed by its settings and a few percent reads from one run
each. One 48-core worker an arm (c7a.12xlarge or a sibling, 192 of the 300 Spot vCPUs; 55 slots with the
coordinator's 7, where sko42-ab had 71), about 9-10 h (sko42-ab's arms took 8-8.3 h root included, about 4 h of
it not shortened by slots), 280-310 CPU h an arm, about 1,200 CPU h and $15 in all [e]. Only `cut.cp_wc_gap` is in objective units; the gates,
the hand-over and the zone are relative, so a change that passes goes into sko49's file as it is, and cp's at 72
(sko49's cutoff, 23,388). Changes that pass are not measured together: their sum is an expectation. The path
check passes for all four (`experiments/tho40b_analysis/path_check`, "sko42 arms").

Launched Dec 7 at 8:08 AM PT as sko42-261207: all four arms stopped at their instance's coord gate, before init, in
about 10 minutes each. The cause was mine: `coord/params_v1.py` (step 1) imported `tools/params_v1_to_v2.py` at
load time, `tools/` is not in the archive launch.sh ships, and qapctl imports the module before `coordinator` and
`worker`. The translator is now imported only by the conversion, and `infra/phase1/archive_check.sh`, run by
launch.sh after it builds the archive (a dry run included), imports every coord module from the archive alone, so
such a launch stops at the laptop. The relaunch is sko42-261208 (67e48614): all four arms were publishing at
7:41 PM PT, 80 minutes in, each with 9 long units on its 55 slots at first, as sko42-ab began (Dec 2). The run monitor did not report it: it saw a run
from its first status, after init. Since Dec 8 it reads the coordinating instance's steps before then
(`monitor/boot/`, `infra/monitor/README.md`, "Before the first status").

**Step 2's results (Dec 8, from the public run pages; by depth with the second batch's, below).** All four finished
between 12:08 and 12:42 AM PT, 5.7 to 6.3 h of wall (not the 9-10 h estimated), each finding 15,812 itself:

| arm | CPU s | vs base | nodes | vs base | wall |
|---|---|---|---|---|---|
| base | 893,722 | | 56,820 | | 6.2 h |
| sbg | 934,119 | +4.5% | 57,975 | +2.0% | 6.3 h |
| ho10 | 833,613 | -6.7% | 60,023 | +5.6% | 5.7 h |
| cp | 848,712 | -5.0% | 53,040 | -6.7% | 5.8 h |

By block (the pages' strategies table): sbg's strong branching costs depth 2 two more hours (its blocks 19.3 h
against 17.1) and the subtrees below do not shrink (depths 3-4 6.4 days against 6.2, depth 5 on 2.7 against 2.5).
ho10 saves at depths 2 to 5, with more nodes, each cheaper: an earlier hand-over gives up a cut phase sooner. cp
saves mostly from depth 5 (2.1 days against 2.5), with fewer nodes. So ho10 and cp pass, one run each; sbg is not
tested by sko42 (below: its gates admitted one depth-2 node, and its +4.5% is mostly its worker's speed). Base, sko49's recipe on sko42's grid, used 11% less CPU than sko42-ab's own rule-12 run (1,003,329 s).
Not measured: ho10 and cp together (both change the cut phase, so their savings may overlap), and how much a
run's own timing (when it finds 15,812, which tightens pruning) moves the totals.

**Step 2's second batch (Nathan, Dec 8; `infra/phase1/specs/sko42-s49arms2.spec`).** Two arms, measuring both:
hocp (`recipes/sko42_s49_r12_hocp.par`: base with ho10's and cp's changes, settings hash 1ae0207b5a692df7) and
base2 (base's file again, unchanged). hocp against base gives the pair's saving; base2 against base what a repeat
moves, and so what a few percent from one run is worth. hocp's path check passes (`experiments/tho40b_analysis/
path_check`). About 6 h, 500 CPU h and $8 [e], against sko49's 720-hour
run, where 10% is some 10,000 CPU h [e]. Launched Dec 8 at 8:24 AM PT (1d542666, at 8a3a2524): both arms published
their first status at about 10:35 AM PT, 2 h 10 min in (build, gates and the root, as the first four took), each
with 12 units running on its 55 slots, the start every sko42 arm has had (the first four had 9 at 80 minutes).

**The second batch's results (Dec 8; all six arms collected, `experiments/sko42_ab/arms_by_depth.py`, its output
`experiments/sko42_ab/arms_s49_by_depth.txt`).** hocp finished at 4:30 PM PT, base2 at 4:43, each finding 15,812
itself:

| arm | CPU s | vs base2 | host factor | CPU / factor | vs base2 | nodes | wall |
|---|---|---|---|---|---|---|---|
| base2 | 889,082 | | 1.000 | 889,082 | | 57,537 | 6.1 h |
| base | 893,722 | +0.5% | 1.014 | 881,209 | -0.9% | 56,820 | 6.2 h |
| hocp | 874,666 | -1.6% | 1.085 | 806,292 | **-9.3%** | 57,591 | 5.9 h |
| ho10 | 833,613 | -6.2% | 0.990 | 842,203 | -5.3% | 60,023 | 5.7 h |
| cp | 848,712 | -4.5% | 0.996 | 851,864 | -4.2% | 53,040 | 5.8 h |
| sbg | 934,119 | +5.1% | 1.040 | 898,278 | +1.0% | 57,975 | 6.3 h |

- **Host speed (Nathan's second reading, by Gemini, Dec 8; checked here).** The workers differ by up to 8.5% on the
  same work, and this section's first version, which read raw CPU only, came to the wrong conclusion on the pair.
  Identical DNN leaves (the same fixes, outcome and printed bounds) took 3.9% more CPU on sbg's worker than on
  base2's (32,719 leaves) and 1.7% more on base's (36,072). Each arm's ms per DNN first-solve iteration at depths
  3-6 (results.txt's "DNN bound by level": the matrix is the same size at a depth whatever the settings) gives 1.040
  and 1.014 for the same two, and 1.085 for hocp's worker, 8-9% at every one of those depths; hocp has no leaves in
  common with base2 to check it on, its settings changing the bounds. hocp's and sbg's workers were c7a.12xlarge in
  eu-north-1b, base's and base2's in 1a and 1c, ho10's and cp's r7a.12xlarge in 1a. The boot gates do not show it
  (they run on an idle machine). Pools are on, so a first solve can carry its parent's cuts, but ho10 and cp alone,
  which change the parents' cut phases, leave the per-iteration time where base2's is: the factor is read as the
  host's. The factor divides all of an arm's CPU, the coordinator's (c7a.2xlarge, 1c, 7 of 55 slots) included, so
  it corrects a little too much. `arms_by_depth.py` prints it.
- **The repeat.** base2's tree is base's to depth 4: the same nodes at every depth, 526 and 332 branched at depths 3
  and 4 against 526 and 333, and base's 1.7% more CPU there is its worker's. Normalized, base is 0.9% under base2
  in all, so a repeat moves a total by about 1% [e] (one pair). Below depth 4 the trees part (base 2.2% fewer
  nodes there). base found 15,812 31 minutes before its end, every other arm in its last 4 s to 3 min.
- **The pair adds.** Normalized against base2, hocp saves 9.3%, ho10 5.3% and cp 4.2%: about the sum. By depth,
  hocp has ho10's saving above depth 5 (-7.5%; ho10 -5.9%, cp -0.5%) and cp's from depth 5 (-14.9%; cp -15.4%,
  ho10 -3.4%), with 12% more nodes than cp from depth 5 (24,758 against 22,103) for the same CPU, each cheaper. The
  path check showed both pulls, hocp's bounds between the two arms'.
- **What this means for sko49.** sko49's estimate (`sko49-est-261204`'s readout) puts 91% of its CPU at depth 5
  and below (57,600 of 63,400 CPU h, the 13 imputed units aside); sko42's trees have 24% there. Depth for depth the
  problems differ, but weighting sko42's normalized savings by those two parts, hocp and cp come to the same, about
  14% (0.09 x 7.5% + 0.91 x 14.9%, against 0.09 x 0.5% + 0.91 x 15.4%), some 9,000 CPU h [e]. Between them: ho10's
  saving above depth 5, about 1% of sko49 [e], against hocp's extra nodes deep (branched at depths 5-7: 200, 78
  and 33 against cp's 187, 68 and 20), which a deeper tree may carry further. Either way `cut.cp_wc_gap = 72` and
  `cut.cp_extrap = 100:1:30:2`; with hocp, `cut.handover = 10:0:5` as well (Nathan's choice).
- **sbg.** Its gates (relative gaps 0.10 at depth 2 and 0.08 at depth 3) admitted one depth-2 node on sko42
  (`22:0,40:41`, 2.4 h of strong branching) and none at depth 3, so sko42 does not test them; normalized, sbg is
  1.0% over base2, about that one firing. On sko49, where `experiments/sb_gate` set them, they stay unmeasured.
- **The guide (`coord/guide.py`, Dec 9, after these runs).** start.sh now guides a fresh run that starts above the
  best known to the optimum, so it holds 15,812 from the start; the six arms held it only at the end. From their
  traces, the nodes branched with a bound within 2 of the start's cutoff (15,810.05 to 15,812.05), which the early
  incumbent would fathom, have 0.2-1.2% of each arm's CPU below them (hocp 0.2%, ho10 and cp 0.4%, base 0.9%, base2
  1.1%, sbg 1.2%), counting their subtrees only and not how a lower cutoff changes the cut phase above them. The guide
  does not change the comparison. (The second reading put the early incumbent at 2-4%, from base against base2;
  but the two trees part below depth 4 for other reasons too, and this count is the direct one.)

**Step 2's third batch: modernized & deeper strong branching + guided search order (Dec 9; `infra/phase1/specs/sko42-s49sb.spec`, `sko42-261209-*`).**
Four nested arms on whole `sko42` trees with PR #2's guided search order (`GUIDE=QAPSOLN/sko42.sln`): `hocp`
(control), `sb01` (modernized d0–d1 SB: `sb.exp = auto`, `sb.shortlist = hybrid`, `sb.screen = 50:2` with Stage
1→2 ADMM continuation, `sb.reuse = 1`), `sbd2` (`sb01` + d2 SB at `sb.gap = 0.06`), and `sbd23` (`sbd2` + d3 SB at
`sb.gap = 0.045`). All four workers ran at nearly identical speed (`0.994–1.002×`):

| arm | norm CPU h | vs `261209-hocp` | depth 5+ norm h | nodes | SB CPU h (nodes) | wall | `15,812` found |
|---|---:|---:|---:|---:|---:|---:|---|
| `261209-hocp` | **209.3** | — | 45.9 | 53,607 | 16.5 (13) | 5.59 h | 3.28 h early (7,123 nd) |
| `261209-sb01` | **209.2** | -0.1% | **45.1 (-1.7%)** | 55,606 | **12.0** (13) | **4.88 h** | 3.47 h early (5,524 nd) |
| `261209-sbd2` | 225.1 | +7.5% | **44.5 (-3.0%)** | **53,470** | 34.2 (42) | 5.23 h | 2.84 h early (11,902 nd) |
| `261209-sbd23` | 239.4 | +14.4% | 45.3 (-1.2%) | 53,804 | 47.2 (66) | 5.70 h | 2.58 h early (20,937 nd) |

- **Guided search order (PR #2):** `261209-hocp` vs `261208-hocp` (identical `.par`, only `c1fb88a9` between them)
  cut normalized CPU **-6.4%** (`223.7 → 209.3 h`), nodes **-7.0%** (`57,624 → 53,607`), and depths 5+ **-11.6%**
  (`51.9 → 45.9 h`) — holding `15,812` from the start tightens every cut phase and handover check across 87% of the
  tree. Combined with `hocp`, `sko42` is down **-15.2%** total CPU (**-24.8%** at depths 5+) vs `261208-base2`.
- **Modernized d0–d1 SB (`sb01` vs `hocp`):** cut root `init` **-32.5%** (`2.04 → 1.38 h`, same root row `r22`),
  total SB CPU **-27.6%** (`16.5 → 12.0 h`), and wall time by **43 min** (`5.59 → 4.88 h`), with `sb.reuse = 1`
  dropping 74 fathomed depth-2 children (`438 → 364`) at dead-even total normalized CPU (-0.1%).
- **Depth-2 SB vs rule 10 (`sbd2` vs `sb01`, exact paired A/B):** on the 29 fired depth-2 nodes, SB disagreed with
  rule 10 on 24 and won **20/24 on downstream CPU (`p = 0.0015`)**, cutting downstream CPU **-8.87%** (`96.86 → 88.27 h`;
  **~10–11%** after adjusting for `sbd2`'s +2.9% baseline shift on unfired nodes from `15,812` arriving 58 min later).
  On `sko42` the 3.7 h mean d2 subtree is too small to pay back a 0.77 h firing (+15.9 h net), but on `sko49` at
  `sb.gap = 0.10` (~72 firings, ~220 CPU h = 0.35% of the run covering 95% of d2+ work) an 8–11% downstream cut
  saves **~4,500–6,500 CPU h (~7–10%) [e]**.
- **Depth-3 SB vs rule 12 (`sbd23` vs `sbd2`, exact paired A/B):** on 24 fired depth-3 nodes (+14.2 h SB), SB agreed
  with rule 12 on 11 and went **5/13 (`p = 0.58`, -0.7% downstream CPU)** on disagreements. Rule 12 already matches
  150-iter DNN SB at depth 3 for free; do not enable depth-3 SB on `sko49`.

**The run of record (Nathan, Dec 7–9): a fresh start from the root, no recipe switch.** A resume cannot take a new
recipe (the coordinator fixes the params file at `qapctl init`, and a state's settings record must match), and a
switch would make the proof rest on two recipes, with the pause's depth-2-4 frontier branched under the old one.
Starting fresh gives up the pause's solve phase, 2,295 CPU h (3% of the estimate), and repeats the root (~3.5 h in
`qapctl init` with `sb.screen = 50:2`). The committed default recipe is `infra/phase1/recipes/sko49_d2r10_sb_r12_hocp_sbd2.par`
(settings hash `e79492ec7542e4bf`: rule 12 from depth 3, `hocp` cut phase with `cut.handover = 10:0:5`,
`cut.cp_wc_gap = 72`, `cut.cp_extrap = 100:1:30:2`, modernized SB at depths 0–2 with `sb.gap = 0.10` at depth 2, and
`[block d3-4-gt0.12]` aligned to `r12-la25-c5`); its warm Mac OpenBLAS path check passed Dec 9 (`dive.py --warm` without
SB: 47 nodes to depth 46, leaf 23,386, max bound 23,386.0000, `PASS`). Ready to launch when decided (720 hours, one
worker initially and grown once depth 1 has branched, with `start.sh`'s default `GUIDE=QAPSOLN/sko49.sln`).
`sko49-est-261204`'s conversion (above) keeps the pause open to a second dives run.

## tho40 rerun: 5,567 CPU h, 21.4 h wall (Dec 10)

**`tho40-261210`** (`infra/phase1/specs/tho40-r12.spec`, `infra/phase1/recipes/tho40c_sb_r12_cp.par`, hash
`efe351c4f7521091`, cognac `624eab59`; c7a.2xlarge coordinator + 6 Spot workers = 295 slots, from incumbent 240,518 with
PR #2's default `GUIDE=QAPSOLN/tho40.sln`): launched Dec 9 at 7:33 PM PT (root `init` done 8:47 PM PT, optimum 240,516
found 11:03 PM PT, finished Dec 10 at 5:04 PM PT; `infra/phase1/runs/tho40-261210/`, "PASS: the optimum"). Both runs
used **100% AMD EPYC 9R14** (`c7a`/`m7a`/`r7a`), making the comparison clean apples-to-apples:

| metric | `tho40-261122` (`tho40c_sb.par`) | `tho40-261210` (`tho40c_sb_r12_cp.par`) | change |
|---|---:|---:|---:|
| Total CPU | 24,460,549 s = 6,794.6 h | **20,041,601 s = 5,567.1 h** | **-18.1% (-1,227.5 h)** |
| Nodes (fathomed) | 2,720,424 (2,641,077) | **2,000,446 (1,943,065)** | **-26.5% (-720k)** |
| Root `init` wall | 3 h 25 min | **1 h 06 min** | **-68% (-2 h 19 min)** |
| Tree wall (coordinator) | 27 h 34 min | **20 h 17 min** | **-26.4%** |
| Total wall (`init` → done) | 31 h 00 min | **21 h 23 min** | **-31.0% (-9 h 37 min)** |
| Optimum `240516` found | 6 h 47 min (1,523 CPU h, 492k nd) | **2 h 15 min (459 CPU h, 107k nd)** | **3.0x sooner** |
| Strong branching | 13 nd, 3,216 solves, 19.6 h | 68 nd (55 at d2), 15,217 solves, 48.2 h | 0.87% of run |
| Slots / busy / Spot reclaims | 263 / 93.9% / 7 | 295 / 93.3% / 11 | 274.5x speedup |

- **Modernized SB (`sb.early=2`, `sb.screen=50:2`, `sb.exp=auto`, `sb.reuse=1`):** cut root SB **-68%** (12,266 →
  3,919 s) and depth-1 SB **-62%** (58,155 → 21,957 s); depth-2 SB fired on 55 nodes (41.0 CPU h, 0.7% of total CPU).
- **Rule 12 + d2 SB + early `240516` collapsed the deep tree:** depths 3–4 were wider (+14.8% / +17.4%), then depths
  6–14 fell monotonically (-18%, -35%, -47%, -59%, -69%, -78%, -86%, -90%, -92%), and depths 15–37 had **1 node per
  level** (zero off-path branches, vs 226 extra nodes in `tho40-261122`). Cut-phase fathom rate rose from 64.8% to
  68.9% (+4–14 pp at every depth 3–11), cut `s/node` dropped 3–12%, and DNN `ms/iter` was 4–11% faster at depths 5–11.
- **Guided search order (PR #2):** the optimum rode child `.0` at every split with zero queue wait (`u0` 53 min → `u0.0`
  60 min → `u0.0.0` 20 min → `u0.0.0.0` 2 min → 240,516), vs 14 splits deep (`u0.9.1.1...`) after 6 h 47 min on
  `tho40-261122`.

## tai50b modernization A/B (Dec 10–11)

**`tai50b-261210-*`** (`infra/phase1/specs/tai50b-modern.spec`, launched Dec 10 at 5:43 PM PT; 1 Spot 48-core worker per
arm = 192 Spot vCPUs; all four collected under `infra/phase1/runs/tai50b-261210-*`): four nested arms testing whether
our unified cut-phase and subspace-kernel philosophy carries over to the `tai*b` Euclidean family (and testing
`dnn.cheb = 2, dnn.tight_lam = 1` at n = 50 for `sko49`):

| arm | nodes | CPU h | DNN h | Cut h | CutN (fathom%) | wall | worker |
|---|---:|---:|---:|---:|---:|---:|---|
| `tai50b-261202-r9` (prior record) | 6,629 | 104.0 | 43.0 | 60.4 | 482 (61.0%) | 4.15 h | `r7a.16xl@1c` |
| **`base`** (`tai50b.par` + PR #2 guide) | **6,613** | **104.6** | 41.9 | 62.3 | 482 (61.0%) | 4.17 h | `c7a.12xl@1a` |
| `ho` (`gu_zone=0` + `handover=10:0:5`) | 71,207 | 313.1 | 164.9 | 144.4 | 4,458 (55.6%) | 6.18 h | `c7a.12xl@1b` |
| `hocp` (`ho` + CP accel) | 55,431 | 271.3 | 148.9 | 118.9 | 3,612 (60.1%) | 5.25 h | `c7a.12xl@1c` |
| `hocp_c2` (`hocp` + `cheb=2, tight_lam=1`) | 64,584 | 269.2 | 143.9 | 120.3 | 4,218 (59.1%) | 5.20 h | `c7a.12xl@1c` |

Three clear findings from node-by-node comparison (`nodes.txt.gz`):
- **Why `ho` blew up 3.0× (and why `tai*b` differs from `sko`/`tho`):** `cut.handover = 10:0:5` cut off `tai50b`'s
  cluster-region cut phases 500k–630k lower than `base` (at ~150–280 s vs ~550–675 s), flipping **55 common nodes
  across depths 1–5 from cut-fathomed to branched** (`base=C → ho=B`: 1, 9, 2, 25, 18) vs **0** the other way. On
  `tai50b`, cluster cuts keep climbing through 600–2,400 iterations and branching factor is ~45, so quitting early
  cascades down to depth 20 (`d12`: 156 → 7,020 nodes). Turning off `base`'s `dnn.gu_zone = 0.003` (`dnn.gu_zone = 0`)
  compounded it, pushing 336 nodes across depths 1–5 from DNN-fathomed into cut phases.
- **CP acceleration alone (`hocp` vs `ho`) was a clean win:** on top of `ho`, adding `cut.cp_sweeps = 2:1`,
  `cut.cp_extrap = 100:1:30:2`, `cut.cp_wc_gap = 150000`, `cut.cp_lazycert = 1` tightened the 6,000-iter root bound by
  **+66,388** (455,451,615 → 455,518,002) in 39 s less time, raised cut-phase fathom rate 55.6% → 60.1%, and cut nodes
  **-22.2%** (71,207 → 55,431) and CPU **-13.3%** (313.1 → 271.3 h; `1b` vs `1c` host speed was ~1–3%).
- **`dnn.cheb = 2, dnn.tight_lam = 1` (`hocp_c2` vs `hocp`, both `c7a.12xl@1c`) — do NOT add to `sko49`:** per-iteration
  speed jumped **15–17%** across depths 1–8 (**-25.4%** on the 6,000-iter root: 4,247 → 3,167 s), cutting common-node
  CPU 7–14%, **but** weaker bounds (root first solve -10.1M, root cut phase -77k) flipped **35 common nodes across
  depths 2–7 from fathomed to branched vs 0 the other way**, adding **+16.5% nodes** (55,431 → 64,584) and erasing the
  entire speedup (271.3 → 269.2 h). Keep `dnn.cheb = 3, dnn.tight_lam = 2` on `sko49`.
- **PR #2 guide on `base`:** unit `u7.0.0.0...0` rode child `.0` every step, but a `1 / 458.8M` cutoff step barely moves
  pruning, so `base` reproduced `261202-r9` (104.6 vs 104.0 h).

**Follow-up (`infra/phase1/specs/tai50b-cp.spec`, `tai50b-261211`):** cheap 2-arm test (`base` vs `tai50b_cp.par`, ~180–200
CPU h / ~$2.50 total) isolating the four CP-ADMM accelerators directly on top of `tai50b.par` (preserving
`dnn.gu_zone = 0.003`, `cut.giveup = 2400:0`, and no `cut.handover`).

## sko42 again, with strong branching and rule 10 (Nov 24)

**`sko42-261124`** (`infra/phase1/recipes/sko42_d2r10_sb.par`, cognac f801ef08; a c7a.2xlarge coordinator and two Spot
workers, 135 slots, from 15,814): sko42.par with DNN strong branching at the root and depth 1 and rule 10 (every line,
the size score on the children's QPB bounds) at depth 2. The search found 15,812 and closed the tree: "PASS: the
optimum" (`infra/phase1/runs/sko42-261124/`).

| | sko42-261124 | sko42-261120b (sko42.par) | ratio |
|---|---|---|---|
| CPU | 1,176,912 s = 326.9 h | 539.3 h | **0.61** |
| nodes | 68,312 | 128,431 | **0.53** |
| root row | r22 (strong branching; the cloud container's firing alone chose it too) | r36 | |
| nodes by depth 3 / 4 / 5 / 6 | 9,702 / 20,514 / 16,074 / 11,026 | 10,580 / 42,783 / 41,154 / 22,496 | |
| strong branching | 13 nodes, 3,590 child solves, 110,891 CPU s (9.4% of the run) | none | |
| wall | the root about 5 h inside `qapctl init` (launched 02:33 UTC, the run created 07:32), then 5.2 h | 4 h 37 min | |

- **The saving is at depths 4 to 6**: the depth-3 counts are close, and from them far fewer nodes branch. Below depth 7
  the new tree is a little larger (2,380 against 1,960 at depth 8), small in absolute terms.
- **The three changes are not separated**: the root's row, strong branching at depth 1, and rule 10 at depth 2 came
  together, on a tree with another first branching. Strong branching's own 30.8 CPU h are in the 0.61; the rest of
  the tree is 0.55. Two runs of one tree have differed by 13-20% (`experiments/estimates_nov19`, tai50b-est against
  tai50b-r9), so 0.61 is not that.
- **Its cost in wall, for sko49.** The depth-1 nodes' own CPU was 27.5 h (sko42-261120b's: 2.1 h), most of it their
  firings (9,500-10,600 s each where no symmetry is left, about 3,000 s on the four r7 nodes), and for about 2.8 h
  (07:32-10:20 UTC) at most 12 of the 135 slots had work. At n = 49 a firing is about 2.5 times sko42's [e]:
  `sko49_d2r10_sb.par` says to launch with one worker and grow the group once depth 1 has branched.
- **For sko49**: `sko49_d2r10_sb.par` has these changes (and a wider zone); this run is its test, and it says keep them.

## tho40: solved (Nov 23)

**tho40's optimum is 240,516**, QAPLIB's best known, proved from incumbent 240,518 (the best known + 2;
tho40's values are even), the solution found by the search. No proof had been published (the bound lab's
literature note: Fujii et al. 2021 projected 3.7e7 nodes with their rule P and did not run it).
- **The run of record, `tho40-261122`** (`infra/phase1/recipes/tho40c_sb.par`: tho40c with DNN strong
  branching at the root and depth 1, cognac 30b82149; a c7a.2xlarge coordinator and four Spot workers, 263
  slots): launched 16:40 UTC Nov 22, the root (bound and strong branching, row 2) 3.4 h inside `qapctl init`,
  finished 23:47 UTC Nov 23. 2,720,424 nodes (2,641,077 fathomed, 1 enumerated), 24,460,549 CPU s = 6,795
  c7a CPU h (283 CPU-days), 27.6 h of wall after the root. Strong branching: 13 nodes, 3,216 child solves,
  70,421 CPU s (0.3% of the run). The collect's comparison: "PASS: the optimum" (`infra/phase1/runs/tho40-261122/`;
  the node trace, over 25 MB, stays in the export and the store).
- **Against the estimates.** Under tho40c with production's root row (r26), est3 said 6,844 CPU h and 3.7 million
  nodes, and est2, corrected for its cold strata, about 4,700 CPU h (above, "Knuth dives from cold strata" in
  `experiments/estimates_nov19`). This run took 0.99 of est3's CPU and 0.74 of its nodes. The root study
  (`experiments/branching_lab/root` on claude/cool-babbage-ilnogj) put r2's tree at 0.71 of r26's CPU, 4,860 h
  against est3; the run does not show that against either estimate. No tree under r26 with these settings was
  run, so what strong branching at the root and depth 1 did is not measured.
- **The wall's end.** The run page read "stalled" at 23:20 UTC for a status 16 minutes old, with 131 open nodes; it
  updated at 23:20 and finished 27 minutes later. The collect's export (2.7 million nodes in about 37,000 units)
  took about an hour from the laptop; from 07d9faa4 it reads with 64 threads, not 16.

## tai60b: solved (Nov 18)

**tai60b's optimum is 608,215,054**, QAPLIB's best known, proved from incumbent 608,215,055 (the best
known + 1), the solution found by the search:
- **The run of record, `tai60b-261117`** (two m7a.16xlarge, 128 slots, cognac 8df9573's recipe
  `recipes/tai60b.par`): finished 13:11 UTC Nov 18, 331,149 nodes (323,657 fathomed, 1 enumerated),
  30.3 hours wall, 12,948,961 CPU s (3,597 m7a core-hours, 150 CPU-days; 93% of the slots busy). The
  root's bound after its cut phase, 605,315,696.64, is the bound lab's. The website's run page has the
  tree by depth.
- **Interrupted once:** the Spot instance running the coordinator was interrupted at 13:57 UTC Nov 17;
  relaunched on demand at 14:31, the run went on from its store.
- **11 times the estimate:** the dives said 29,357 nodes (21,502-38,340) and 279 cloud-box core-hours
  (about 400 on m7a). The tree is wide at depths 9-11 (90,413 nodes) and again at 20-22 (74,599). Why is
  not yet studied; the collected node trace has what it needs. The line choice at the top is studied in
  `experiments/tai60b_lines/` and `experiments/line_signals/`.

## tai50b: solved (Nov 17)

**tai50b's optimum is 458,821,517**, proved twice, from incumbent 458,821,518 (the best known + 1), the
solution found by the search each time:
- **The run of record, `tai50b-261116`** (one Spot c7a.16xlarge, 64 slots, cognac 1e75fe3's recipe):
  finished 04:35 UTC Nov 17, 8,216 nodes (8,010 fathomed, 1 enumerated), 4.4 hours wall, 477,579 CPU s
  (133 c7a core-hours; the plan said about 140). The website's run page has the tree by depth.
- **The laptop** (`experiments/bound_lab/laptop/README.md`, the same settings and regions, Accelerate in
  place of OpenBLAS): 8,206 nodes, 11.0 hours on 10 cores. The two agree node for node through depth 5
  (1 / 50 / 490 / 576 / 282 / 782) and by a few per cent below, where the two BLAS libraries round apart.
- Still open as a check: a second route (another region family, as for tai35b and tai40b).

## For the launcher (Nov 16, 21:00 UTC)

Runs are launched from the laptop or desktop with `infra/phase1/start.sh PROBLEM` (`infra/phase1/README.md`,
Starting a run); the cloud sessions make no AWS calls. Where things stand:
- **tho40-b** was stopped by Nathan at 20:00 UTC Nov 16 (`qapctl stop`), after 51 h: 3,325,118 nodes,
  134.7 CPU-days, 61,541 open, incumbent still 240,518 (240,516 not found). Not to be resumed. Left to do:
  - confirm its instance terminated (`infra/phase1/collect.sh tho40-b` lists the instances; on a stop
    `node.sh` shuts the instance down within a minute or two);
  - collect it with its traces (`collect.sh tho40-b`, or the phase1 workflow's collect; the export works
    for a stopped run, 3c2516c) and commit `infra/phase1/runs/tho40-b/`;
  - rerun the part-way analyses on the full traces (`experiments/tho40b_analysis`: `giveups.py`,
    `livetree.py` levels, `bound_value.py`) against the Nov 15 export.
- **tai50b is solved on the laptop** (Nov 16, `experiments/bound_lab/laptop/README.md`): from 458,821,518
  the tree closed at 458,821,517 in 8,206 nodes, 11.0 hours on 10 cores, the solution found by the search
  and verified by the coordinator. A rehearsal on one machine, not yet a run of record.
- **tai60b is solved** (Nov 18, above). Left to do: collect it with its traces (`collect.sh tai60b-261117`)
  and commit `infra/phase1/runs/tai60b-261117/`.
- **The Spot quota is 256 vCPUs since Nov 18** (it was 128): four c7a.16xlarge at once. (300 since Dec 4: six
  c7a.12xlarge, above.)
- **Then tho40:** `infra/phase1/start.sh tho40` (`recipes/tho40c.par`), four Spot instances (256 slots)
  once tai50b-r9 has ended and decided its bottom block.
- **After tai60b, before or beside tho40 (Nov 17):** the rule 9 A/B on tai50b, one Spot c7a.16xlarge,
  about 4.5 hours: `infra/phase1/start.sh tai50b`, run name `tai50b-r9`, params
  `infra/phase1/recipes/tai50b_r9.par`, private status (`experiments/rule9_bottom/README.md`). It
  decides whether rule 2 leaves the bottom block of every recipe, tho40c's included, so it is worth
  having before tho40 starts. **Launched Nov 18, about 14:40 UTC**; when it ends, `collect.sh tai50b-r9`
  and commit `infra/phase1/runs/tai50b-r9/`.

## sko42 on the laptop (Nov 17), beside tho40 on AWS

Not open: Fujii et al. solved it in 2021 (15,812; 6.0e6 nodes, 5.12e5 s on 5,184 cores, about 740,000
core-hours). A benchmark against theirs, and a check of the grid estimate (`experiments/estimates/README.md`:
setting C, 8.0e4-1.2e5 nodes, 506-549 cloud-box core-hours, 370-710 at the 95% ends; about 30 hours on
the laptop's 10 slots).
- **Path check:** PASS (`experiments/tho40b_analysis/path_check/README.md`, sko42).
- **Run:** `caffeinate -i infra/laptop/solve.sh sko42` (`sko42t.dat`, its grid's symmetry, `sko42.par`,
  incumbent 15,814, 10 slots). Interrupted, the same command goes on from its store; it stops itself if
  the disk falls under 10 GB. Results in `infra/laptop/runs/sko42/` (`results.txt`, `run.log`,
  `export/` with the traces); commit them.

## tai60b: after tai50b (Nov 17)

The next solve after tai50b, before tho40: about a tenth of tho40's work by the estimates.
- **Open:** best known 608,215,054, best published lower bound 592,829,061 (2.5%). The bound lab's root,
  605,315,696 certified, closes 81% of that gap (`experiments/bound_lab/tai60b`, on
  `claude/cool-babbage-ilnogj`).
- **Size:** 284 Knuth dives from saved states: 29,357 nodes (21,502-38,340), 279 cloud-box core-hours
  (202-363; the author's range 150-600), about 400 on c7a or m7a (200-850). tai50b's dives said 60-250
  cloud-box core-hours, and the laptop's solve took about 125.
- **The recipe** (`infra/phase1/recipes/tai60b.{par,regions,sh}`): the bound lab's root (`rootL.par`:
  470 + 3,000 iterations, the stall rule off) and, below it, its estimate's children (`kidW.par`) as far as
  one file allows: phases stopped at 1,000 iterations (`cut.giveup = 1000:0`, `cut.giveup_depth = 1`), but
  without kidW's stall rule (one file cannot give it to the children and not to the root), so a little
  more than the estimate's CPU. The 86 regions of `tai60b.comb6.txt`, fp32 parent states, `dnn.retry = 1`.
- **Memory decides the instance** (measured on the cloud box, Nov 17): a solver process holds 2.3 GB at
  the root and 2.2 GB at a depth-1 node through its phase, flat; a coordinator unit also keeps its parents'
  states (the bound lab saw a dive process at 2.6 GB). So 3 GiB a process: 64 slots need more than a
  c7a.16xlarge's 128 GiB. `recipes/defaults.txt` gives tai60b `type=m7a.16xlarge mem=3` (256 GiB: 64 slots;
  about the same Spot price as c7a by a public listing, unconfirmed for eu-north-1); on a c7a.16xlarge
  start.sh offers 41 slots.
- **Time:** about 1.2-1.3 s an iteration at n = 60 on the cloud box (a cold depth-1 node: 470 + 1,000
  iterations in 1,873 s; the root was stopped at 59 minutes by a session restart): the root about 75 minutes there,
  1.5-2 hours on one c7a/m7a core inside `qapctl init`, before any unit runs; then about 400 core-hours on
  64 slots, 6-7 hours. A depth-1 parent's state is 65 MB in fp32: a few hundred parents open at once fit
  the default 100 GB disk.
- **Launch:** after tai50b's run of record has ended (it holds 64 of the 128 Spot vCPUs), `infra/phase1/
  start.sh tai60b` with 2 instances: two m7a.16xlarge, 128 slots (if eu-north-1 does not offer m7a, start.sh
  says so: type `c7a.16xlarge`, 41 slots each). The second instance waits up to 4 hours for the run to exist
  (`QAP_RUN_WAIT_MIN=240`, Nov 17): `qapctl init` creates it only after the root, 1.5-2 hours on one core,
  and `node.sh`'s 30 minutes would have shut it down first. 128 slots: about 3-4 hours after the root
  against 6-7 on 64, for the second instance idle through the root (about 2 hours of 64 cores, a dollar).

## tho40-b: let it end, then a new run

**What is left under the current settings.** At its 72-hour limit (Nov 17 16:46 UTC) tho40-b will have
done about 190 c7a CPU-days: 103.7 at 39.4 h, at 63 CPU-days a day. The Knuth estimates of the
whole tree under its settings are 1,308 (laptop, 3,322 dives, read as low) and 1,036 (se 463; the bound
lab's 48 dives). That leaves about 850-1,120 CPU-days: 14-18 more days on its one c7a.16xlarge.

**Under the cut phase** the whole tree is 226 CPU-days (se 39, 51 dives; bootstrap 179-273, too narrow
by the study's own account), and about 110-215 with the hand-over rule and the phase penalty. The part
tho40-b finished would cost those settings about a fifth of what it cost tho40-b: perhaps 35 CPU-days
of the 226.

**A switch of tho40-b's remaining frontier would take:**
- **New settings in a run in flight.** The coordinator fixes the params file at `qapctl init`. Changing
  it means rewriting the run's record in the store, which no command does today.
- **`--allow-settings-change` on every resume.** The policy hash covers every setting's value, so a
  unit's state file written under the old settings is refused without it. The no-patch block changes
  values only, so it needs no new binary but still changes the hash.
- **A new binary on every worker at once, for the full block.** The integration build has 80 settings
  where cognac has 71 (`integration/README.md`, finding 3).
- **Pools in the state files.** `pool.on` makes the state files carry cut pools. The units written
  before the switch carry none, so their nodes start pools from scratch. Pools pass through the
  coordinator intact: `giveup_ab/README.md`, the same 38-node tree as one process over 38 units.
- **A proof that rests on two settings regimes**, recorded per unit.

It saves about 35 CPU-days at most, about half a day on one instance, or $5-10 at Spot rates
($0.0077 a core-hour on a c7a.4xlarge, Nov 15). **Not worth the change in flight.**

**Recommendation.**
1. tho40-b ends at its limit, as decided. The Nov 17 collect exports its traces.
2. Settle the settings on the subtree: `giveup_ab`'s cut06, np10 and full12 against g200, g100 and
   g100z0 (the laptop).
3. A fresh run, tho40-c, with the chosen block, from the root. It needs the path check first
   (`experiments/tho40b_analysis/path_check/dive.py`, its params given with `--params`). With the
   full block, it also needs the integration build reviewed and merged (`integration/REVIEW_cognac.md`).
4. **Size:** 226 CPU-days is 3.6 days on one c7a.16xlarge, or 1.8 on two (`infra/phase1/start.sh
   tho40`, two Spot instances: the quota is 128 vCPUs; since Nov 18 it is 256, four instances, 0.9 days;
   tai60b's tree came in at 11 times its dives' estimate, above). The combined arm, if the
   subtree confirms it, would take 1.7-3.4 days on one. That is the "couple of days" target, on the
   quota there is.
5. **Read the dives as likely low.** The estimator that produced 1,308 read about half the size of a
   subtree whose size was known (`knuth_tho40/README.md`). (Corrected Nov 16 evening: the bound lab's
   dives did not. Every arm of `bound_lab/tho40_dives` ran with `QAP_EST_CHILD_QPB=1`, and the cut arms
   solved every subtree below a sampled depth-4 node exactly; only its reproduction of the laptop study
   used the old weighting. Its base figure under the new weighting is 1,036, se 463.)

**Settled on the subtree (Nov 16 evening).** The laptop ran the cut arms on the tho40ab subtree
`-F 26:10,8:0` through the coordinator (`bound_lab/laptop/runs_tho40ab`, on the bound-lab branch):

| arm | nodes | CPU s (M2 Pro) | CPU against tho40-b's settings |
|---|---|---|---|
| g200, tho40-b's settings (`giveup_ab`) | 22,895 | 31,594 | 1 |
| cut06, the cut phase at zone 0.06 | 1,312 | 9,796 | 3.2x less |
| comb, the full block | 877 | 3,894 | 8.1x less |

Less than the dives' 5.8x and about 12x, with the same ratio between the arms. The next run takes comb:
- **The solver:** the integration build's `latest/` and the pooled-solve retry, applied to cognac (52adc4d),
  the retry behind `dnn.retry` and recorded in the DNN trace (`integration/REVIEW_cognac.md`).
- **The settings:** `infra/phase1/recipes/tho40c.par` (b4a0765), tho40-b's with the block and `dnn.retry = 1`.
- **The path check** with those settings: PASS, warm and cold (`experiments/tho40b_analysis/path_check/`,
  Nov 16): every node on the path to 240,516 branched, no bound above 240,516.0000, the leaf the solution.
- **The size:** the bound lab's dives under these settings, with the corrected weighting already: 215
  c7a CPU-days (se 82) for the comb arm's own total, about 110 from zone 0.06's 226 times the
  same-path ratio 0.49 (`bound_lab/tho40_dives`). So 110-215: 0.9-1.7 days on two Spot c7a.16xlarge
  (64 cores each), 1.7-3.4 on one; a heavy tail is possible (single dives carried up to 31% of an arm's
  total). At Spot's $0.0077 a core-hour (above) that is $20-40 of CPU. More dives would narrow it but
  do not change the launch: two instances, a 72-hour limit, and `start.sh` resumes if it runs out.
- **The launch:** `infra/phase1/start.sh tho40` once tho40-b has ended, typing `infra/phase1/recipes/tho40c.par`
  at the params prompt; the run is named `tho40-YYMMDD`.

## tai50b: what a run of record needs

**Status (Nov 16 evening): tai50b is the next production run**, before tho40 (Nathan, Nov 16). Of the plan
below:
- **Done in cognac:** the build (the integration build's `latest/`, the retry keyed as `dnn.retry` and
  recorded in the trace: 52adc4d; the trigger tied to the gate is not needed at `cut.zone = 1`); the region
  file checked at startup and hashed into the record as `cut.regions.hash` (1e75fe3); the recipe,
  `infra/phase1/recipes/tai50b.{par,regions,sh}`, with one params file for the root and the rest as
  `bound_lab/laptop/tai50b.sh` has it (the root's phase at 6,000 iterations, phases below it stopped at
  2,400), so no seeding from a root state; `start.sh tai50b` defaults to it, incumbent 458,821,518.
- **The gate:** tai35b end to end through the coordinator's local mode with that recipe's settings
  (tai35b's regions and depths) on cognac's build (1e75fe3), 4 slots: **PASS**. From 283,315,446 it found
  283,315,445 by search and closed the tree: 981 nodes (the bound-lab session's own coordinator test of
  tai35b: 981), 111 units, 2,344 s wall, 6,942 CPU s. The retry fired on two of 932 DNN solves, both steps
  (`retry 3` in the trace): a depth-3 node whose pooled first solve certified -1.6e10 fathomed after its
  cold solve (283,317,226), and a depth-8 node went from 233M to 275.7M cold, 283.26M after its phase.
- **Not done:** the guided path dive (`dive.py` needs a no-symmetry mode, and with the long root it is
  hours: the root alone is 72 minutes). The rehearsal checks every node it bounds on the best known's path
  (0 violations through depth 4), and tai35b and tai40b were solved end to end by the same code.
- **The rehearsal so far** (`claude/cool-babbage-ilnogj-tai50b`, `tai50b_bfs`): depths 1-4 bounded, 1,401
  nodes and 38.6 core-hours on the cloud box, 1,058 nodes open at depth 5. So the frontier is wider than
  "a few dozen" below: 64 slots will be busy from depth 2 on.
- **The launch:** one Spot c7a.16xlarge, `infra/phase1/start.sh tai50b`, once tho40-b has ended; tho40 next.

The bound lab's evidence: 275 Knuth dives and a model put the tree at 5,000-13,000 nodes and 60-250
core-hours on the cloud box, about 1.4 times that on c7a. tai35b and tai40b were solved end to end in
922 and 733 nodes by two region families each. A level-by-level rehearsal runs on
`claude/cool-babbage-ilnogj-tai50b` (`experiments/bound_lab/tai50b_bfs`). It is not a proof of record:
three patch files, outside the coordinator.

**The build.** One commit, built on every worker from the run's source archive:
- cognac with b86352e's `latest/`: `cut.regions`, and the `-e -r` fix for estimates.
- `pool_retry.patch` with the review's changes:
  - a settings key, so the record shows it;
  - each retry recorded in the DNN trace;
  - the trigger tied to the cut-phase gate.
- The review's two small fixes before a run that depends on them: the `-e -r` root bound set before
  step 1, and `cut.regions` validated at startup.

**The regions file.**
- **On every worker:** commit it in the repository, next to the run's params file. `launch.sh` ships
  `git archive HEAD`, so every worker gets the same file at the same path. The path is relative to
  `latest/`.
- **In the settings record:** today only the path is hashed (finding 4). Read the file at startup, add
  its hash to the record (a `cut.regions.hash` entry beside `par.hash`), and fail at startup, not at the
  first phase, if it is missing or has out-of-range indices (finding 14). A resume with a different file
  then fails the `-r` check.
- **The run record:** the commit and the file's sha256.

**The root.** The bound lab's root is a long one (`cut.stall = 0`, `cut.cp_iters = 6000`; 6,470
iterations, 72 minutes on one core), separate from the settings below it. The coordinator takes one
params file per run. Either:
- seed the run from that root's state file, which `qapctl init` cannot do today; or
- give the root its own settings by depth in the params file.

The first is simpler and keeps the root measured in `tai50b_size` exact.

**Traces and storage.**
- `--trace`, both traces, exported at the end (the collect does it since 3c2516c).
- A tai50b parent's DNN state is about 123 MB in the rehearsal (n = 50), and the store keeps one copy per
  parent until its children are done. Size the disk for the open frontier, a few dozen nodes wide at
  depths 4-5 (`tai50b_size`, section 7): 100 GB per instance is ample.

**The incumbent and the checks.**
- **Incumbent:** the best known + 1 (458,821,518), as in the rehearsal: the next value above the best
  known, the rule for new runs (`infra/phase1/README.md`, Starting a run). tai50b's values are integers
  but not all even (its matrices are not symmetric), so its grid's step is 1. The run must find the best
  known itself and prove nothing better exists.
- **Path check first:** `path_check/dive.py` toward `QAPSOLN/tai50b.sln` with the run's settings.
  `dive.py` handles grid symmetries only, and tai50b has none: it needs a no-symmetry mode, a few lines.
- **A rehearsal under the coordinator:** tai35b and tai40b end to end (922 and 733 nodes, about 1.4
  CPU-hours each): the node counts must match the bound lab's.
- **A second route,** another region family, as for tai35b and tai40b: a cheap independent
  confirmation once the first run ends.

**The size of the run.** About 140 c7a core-hours (60-350): a few hours on one c7a.16xlarge, a few
dollars on Spot. The wall is set by the depth structure, not the cores: the root is one 72-minute solve,
and depths 4-5 hold only a few dozen open nodes, so 64 slots will not all be busy. A c7a.8xlarge would
do.
